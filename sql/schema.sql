PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS seed_names (
    seed_id         INTEGER PRIMARY KEY,
    raw_name        TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    name_key        TEXT NOT NULL,
    seed_class      TEXT NOT NULL CHECK (seed_class IN
        ('person', 'placeholder', 'organization', 'multi_author', 'empty')),
    hint_years      TEXT
);

CREATE TABLE IF NOT EXISTS authors (
    author_id         TEXT PRIMARY KEY,          -- 'wd:Q5878' | 'ol:OL28169A'
    qid               TEXT UNIQUE,
    source            TEXT NOT NULL,
    confirmed         INTEGER NOT NULL DEFAULT 0 CHECK (confirmed IN (0, 1)),
    entity_type       TEXT,
    name_es           TEXT,
    name_en           TEXT,
    description       TEXT,
    gender            TEXT,
    birth_date        TEXT,
    birth_precision   INTEGER,
    birth_year        INTEGER,
    birth_calendar    TEXT,
    death_date        TEXT,
    death_precision   INTEGER,
    death_year        INTEGER,
    death_calendar    TEXT,
    birth_conflict    INTEGER NOT NULL DEFAULT 0,
    death_conflict    INTEGER NOT NULL DEFAULT 0,
    wikipedia_es      TEXT,
    wikipedia_en      TEXT,
    sitelinks         INTEGER,
    viaf              TEXT,
    isni              TEXT,
    openlibrary_id    TEXT,
    bne_id            TEXT,
    source_revision   INTEGER,
    retrieved_at      TEXT
);

CREATE TABLE IF NOT EXISTS resolutions (
    seed_id          INTEGER NOT NULL REFERENCES seed_names (seed_id),
    part_no          INTEGER NOT NULL DEFAULT 0,
    status           TEXT NOT NULL CHECK (status IN
        ('matched', 'ambiguous', 'not_found', 'not_an_author')),
    author_id        TEXT REFERENCES authors (author_id),
    source           TEXT CHECK (source IN ('wikidata', 'openlibrary', 'viaf', 'override')),
    match_type       TEXT CHECK (match_type IN ('label', 'alias', 'fuzzy', 'override')),
    confidence       TEXT CHECK (confidence IN ('high', 'medium', 'low')),
    decided_by       TEXT NOT NULL CHECK (decided_by IN ('rules', 'override')),
    n_candidates     INTEGER NOT NULL DEFAULT 0,
    n_eligible_found INTEGER NOT NULL DEFAULT 0,
    pipeline_version TEXT NOT NULL,
    name             TEXT,
    reason           TEXT NOT NULL CHECK (reason IN ('unique_label', 'unique_alias',
        'unique_fuzzy', 'notability_margin', 'given_name_variant', 'multiple_eligible',
        'single_token_nonunique', 'fuzzy_subset', 'notable_ineligible_homonym',
        'year_hint_mismatch', 'no_candidates', 'override', 'seed_class_not_author')),
    reason_detail    TEXT,
    rules_status     TEXT,
    PRIMARY KEY (seed_id, part_no)
);

CREATE TABLE IF NOT EXISTS resolution_candidates (
    seed_id       INTEGER NOT NULL,
    part_no       INTEGER NOT NULL DEFAULT 0,
    source        TEXT NOT NULL,
    qid           TEXT,
    external_id   TEXT,
    rank          INTEGER NOT NULL,
    score         REAL,
    match_type    TEXT,
    sitelinks     INTEGER,
    eligible      INTEGER NOT NULL CHECK (eligible IN (0, 1)),
    reject_reason TEXT,
    label         TEXT,
    description   TEXT,
    is_selected   INTEGER NOT NULL DEFAULT 0 CHECK (is_selected IN (0, 1)),
    PRIMARY KEY (seed_id, part_no, source, rank),
    FOREIGN KEY (seed_id, part_no) REFERENCES resolutions (seed_id, part_no)
);

CREATE TABLE IF NOT EXISTS author_citizenships (
    author_id   TEXT NOT NULL REFERENCES authors (author_id),
    country_qid TEXT NOT NULL,
    label       TEXT,
    PRIMARY KEY (author_id, country_qid)
);

CREATE TABLE IF NOT EXISTS author_languages (       -- P1412
    author_id TEXT NOT NULL REFERENCES authors (author_id),
    lang_qid  TEXT NOT NULL,
    label     TEXT,
    PRIMARY KEY (author_id, lang_qid)
);

CREATE TABLE IF NOT EXISTS author_pseudonyms (      -- P742
    author_id TEXT NOT NULL REFERENCES authors (author_id),
    pseudonym TEXT NOT NULL,
    PRIMARY KEY (author_id, pseudonym)
);

CREATE TABLE IF NOT EXISTS author_notable_works (   -- P800, confirmed authors only, at most 5
    author_id TEXT NOT NULL REFERENCES authors (author_id),
    rank      INTEGER NOT NULL,
    work_qid  TEXT NOT NULL,
    title_es  TEXT,
    title_en  TEXT,
    PRIMARY KEY (author_id, work_qid)
);

CREATE TABLE IF NOT EXISTS author_facts (
    author_id    TEXT NOT NULL REFERENCES authors (author_id),
    property     TEXT NOT NULL,
    value        TEXT NOT NULL,
    precision    INTEGER,
    rank         TEXT,
    calendar     TEXT NOT NULL DEFAULT '',
    source       TEXT NOT NULL,
    retrieved_at TEXT,
    PRIMARY KEY (author_id, property, value, calendar)
);

CREATE TABLE IF NOT EXISTS runs (
    run_id           INTEGER PRIMARY KEY,
    started_at       TEXT NOT NULL,
    git_sha          TEXT,
    pipeline_version TEXT NOT NULL,
    metrics_json     TEXT
);

CREATE TABLE IF NOT EXISTS run_changes (          -- rows whose result changed in a run
    run_id        INTEGER NOT NULL REFERENCES runs (run_id),
    seed_id       INTEGER NOT NULL,
    part_no       INTEGER NOT NULL,
    raw_name      TEXT,
    old_status    TEXT,
    new_status    TEXT,
    old_author_id TEXT,
    new_author_id TEXT,
    PRIMARY KEY (run_id, seed_id, part_no)
);

CREATE INDEX IF NOT EXISTS idx_resolutions_author ON resolutions (author_id);
CREATE INDEX IF NOT EXISTS idx_candidates_qid ON resolution_candidates (qid);

DROP VIEW IF EXISTS v_seed_enriched;
CREATE VIEW v_seed_enriched AS
SELECT s.seed_id, r.part_no, s.raw_name, s.normalized_name, r.status,
       r.source AS resolution_source, r.match_type, r.confidence, a.*
FROM resolutions r
JOIN seed_names s ON s.seed_id = r.seed_id
JOIN authors a ON a.author_id = r.author_id
WHERE r.status = 'matched' AND a.confirmed = 1;

DROP VIEW IF EXISTS v_review_queue;
CREATE VIEW v_review_queue AS
SELECT s.seed_id, r.part_no, s.raw_name, c.rank, c.source AS candidate_source, c.qid,
       c.label, c.description, c.sitelinks, c.eligible, c.reject_reason,
       a.birth_year, a.death_year, a.name_es, a.name_en
FROM resolutions r
JOIN seed_names s ON s.seed_id = r.seed_id
JOIN resolution_candidates c ON c.seed_id = r.seed_id AND c.part_no = r.part_no
LEFT JOIN authors a ON a.qid = c.qid
WHERE r.status = 'ambiguous';
