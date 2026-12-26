CREATE TABLE categories (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    position INTEGER NOT NULL,
    payload TEXT NOT NULL
);

CREATE TABLE category_orders (
    category_id TEXT PRIMARY KEY REFERENCES categories(id) ON DELETE CASCADE,
    order_json TEXT NOT NULL
);

CREATE TABLE library_journal (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    op TEXT NOT NULL,
    prompt_id TEXT,
    category_id TEXT,
    before TEXT,
    after TEXT
);

CREATE TABLE library_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE prompts (
    id TEXT PRIMARY KEY,
    category_id TEXT NOT NULL REFERENCES categories(id),
    payload TEXT NOT NULL
);

CREATE INDEX journal_by_prompt ON library_journal(prompt_id, seq);

CREATE INDEX journal_by_time ON library_journal(at);

CREATE INDEX prompts_by_category ON prompts(category_id);
