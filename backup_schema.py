# SPDX-License-Identifier: GPL-3.0-only
# CoPanda v3.15.0, Copyright © 2026 Mario Hidalgo García (rgdevment) and contributors.
# Adapted 2026-12-22 for offline generation of a new, self-contained backup.
# Schema SQL from crates/cp-store/src/{schema,store_rehash,backup}.rs. See NOTICE.md.
"""CoPanda backup format 1. Never execute this DDL against an existing store."""

FORMAT = 1
SCHEMA = 10

DDL = f"""
PRAGMA user_version = {SCHEMA};
PRAGMA foreign_keys = ON;
PRAGMA temp_store = MEMORY;
PRAGMA journal_mode = DELETE;
PRAGMA synchronous = FULL;
BEGIN;

CREATE TABLE IF NOT EXISTS items (
    id                 INTEGER PRIMARY KEY,
    uuid               TEXT    NOT NULL UNIQUE,
    kind               TEXT,
    preview_text       TEXT    NOT NULL DEFAULT '',
    app_source         TEXT,
    group_key          TEXT    NOT NULL DEFAULT '',
    label              TEXT,
    card_color         INTEGER NOT NULL DEFAULT 0,
    thumb_path         TEXT,
    created_at         INTEGER NOT NULL,
    modified_at        INTEGER NOT NULL,
    last_used_at       INTEGER,
    source_modified_at INTEGER,
    broken_since       INTEGER,
    paste_count        INTEGER NOT NULL DEFAULT 0,
    pinned             INTEGER NOT NULL DEFAULT 0,
    content_hash       INTEGER NOT NULL,
    search_text        TEXT    NOT NULL DEFAULT '',
    search_label       TEXT    NOT NULL DEFAULT '',
    search_app         TEXT    NOT NULL DEFAULT '',
    search_ocr         TEXT    NOT NULL DEFAULT '',
    search_stems_en    TEXT    NOT NULL DEFAULT '',
    search_stems_es    TEXT    NOT NULL DEFAULT '',
    ocr_text           TEXT,
    updated_at         INTEGER NOT NULL,
    came_at            INTEGER,
    file_count         INTEGER,
    deleted_at         INTEGER
);

CREATE INDEX IF NOT EXISTS items_by_creation ON items(created_at);
CREATE INDEX IF NOT EXISTS items_by_hash ON items(content_hash);
CREATE INDEX IF NOT EXISTS items_by_color ON items(card_color);
CREATE INDEX IF NOT EXISTS items_pinned ON items(pinned) WHERE pinned = 1;
CREATE INDEX IF NOT EXISTS items_broken ON items(broken_since)
    WHERE broken_since IS NOT NULL;
CREATE INDEX IF NOT EXISTS items_by_version ON items(updated_at);
CREATE INDEX IF NOT EXISTS items_deleted ON items(deleted_at)
    WHERE deleted_at IS NOT NULL;
CREATE INDEX IF NOT EXISTS items_by_app ON items(search_app);
CREATE INDEX IF NOT EXISTS items_live_by_kind ON items(kind)
    WHERE deleted_at IS NULL AND broken_since IS NULL;
CREATE INDEX IF NOT EXISTS items_live_by_app ON items(search_app, app_source)
    WHERE deleted_at IS NULL AND app_source IS NOT NULL;
CREATE INDEX IF NOT EXISTS items_by_pastes ON items(paste_count DESC, id DESC);
CREATE INDEX IF NOT EXISTS items_by_use
    ON items(COALESCE(last_used_at, -1) DESC, id DESC);

CREATE TABLE IF NOT EXISTS item_formats (
    item_id     INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    format      TEXT    NOT NULL,
    size_bytes  INTEGER,
    inline_data BLOB,
    digest      TEXT    CHECK (digest IS NULL
        OR (length(digest) = 64 AND digest NOT GLOB '*[^0-9a-f]*')),
    PRIMARY KEY (item_id, format)
);

-- What is derived from an item and is not its content: dimensions,
-- duration, size, artist. A table rather than a JSON column so it
-- can be filtered and indexed by key without pulling in the JSON module.

CREATE TABLE IF NOT EXISTS item_meta (
    item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    key     TEXT    NOT NULL,
    value   TEXT    NOT NULL,
    PRIMARY KEY (item_id, key)
);

CREATE INDEX IF NOT EXISTS meta_by_key ON item_meta(key, value);

-- Enrichment goes in a queue: recognising text, generating a
-- thumbnail or reading a video's duration costs too much for the
-- capture path. With its state, so what always fails is not retried in a loop.
CREATE TABLE IF NOT EXISTS pending_work (
    item_id     INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    job         TEXT    NOT NULL,
    attempts    INTEGER NOT NULL DEFAULT 0,
    last_error  TEXT,
    not_before  INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (item_id, job)
);

CREATE INDEX IF NOT EXISTS work_ready ON pending_work(job, not_before);

CREATE INDEX IF NOT EXISTS formats_by_digest ON item_formats(digest)
    WHERE digest IS NOT NULL;
CREATE INDEX IF NOT EXISTS formats_inline_size ON item_formats(size_bytes)
    WHERE inline_data IS NOT NULL;

CREATE INDEX IF NOT EXISTS items_by_recency ON items(modified_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS items_by_touch
    ON items(MAX(modified_at, COALESCE(last_used_at, 0)) DESC, id DESC);
CREATE INDEX IF NOT EXISTS items_by_kind ON items(kind, modified_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS items_by_group ON items(group_key DESC, id DESC);
CREATE INDEX IF NOT EXISTS items_came_from_the_2x ON items(came_at)
    WHERE came_at IS NOT NULL;

CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
    search_text,
    search_label,
    search_app,
    search_ocr,
    search_stems_en,
    search_stems_es,
    content = 'items',
    content_rowid = 'id',
    tokenize = 'unicode61 remove_diacritics 2'
);

INSERT INTO items_fts(items_fts, rank) VALUES ('secure-delete', 1);

CREATE TRIGGER IF NOT EXISTS items_ai AFTER INSERT ON items BEGIN
    INSERT INTO items_fts(rowid, search_text, search_label, search_app, search_ocr,
                          search_stems_en, search_stems_es)
        VALUES (new.id, new.search_text, new.search_label, new.search_app,
                new.search_ocr, new.search_stems_en, new.search_stems_es);
END;
CREATE TRIGGER IF NOT EXISTS items_ad AFTER DELETE ON items BEGIN
    INSERT INTO items_fts(items_fts, rowid, search_text, search_label, search_app,
                          search_ocr, search_stems_en, search_stems_es)
        VALUES ('delete', old.id, old.search_text, old.search_label, old.search_app,
                old.search_ocr, old.search_stems_en, old.search_stems_es);
END;

CREATE TRIGGER items_au
AFTER UPDATE OF search_text, search_label, search_app, search_ocr,
                search_stems_en, search_stems_es ON items BEGIN
    INSERT INTO items_fts(items_fts, rowid, search_text, search_label, search_app,
                          search_ocr, search_stems_en, search_stems_es)
        VALUES ('delete', old.id, old.search_text, old.search_label, old.search_app,
                old.search_ocr, old.search_stems_en, old.search_stems_es);
    INSERT INTO items_fts(rowid, search_text, search_label, search_app, search_ocr,
                          search_stems_en, search_stems_es)
        VALUES (new.id, new.search_text, new.search_label, new.search_app,
                new.search_ocr, new.search_stems_en, new.search_stems_es);
END;

CREATE TABLE store_passes (name TEXT PRIMARY KEY, done_at INTEGER NOT NULL);
CREATE TABLE backup_blobs (digest TEXT PRIMARY KEY, bytes BLOB NOT NULL);
CREATE TABLE backup_note (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
