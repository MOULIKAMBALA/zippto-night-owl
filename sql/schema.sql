-- SQLite input contract for Zippto Night Owl M3 v1.1. No private rows included.

-- Populate the six persistent tables with authorized Stage 2 data and cost inputs.

-- Load the two raw columns for Q11 in the same session, before running the solution.

CREATE TABLE IF NOT EXISTS orders_cleaned (
    source_file_row INTEGER,
    order_id TEXT,
    customer_id TEXT,
    store_id TEXT,
    rider_id TEXT,
    city TEXT,
    created_at TEXT,
    source_system TEXT,
    status TEXT,
    gmv REAL,
    discount REAL,
    delivery_fee REAL,
    promo_code TEXT,
    promised_minutes INTEGER,
    delivered_minutes REAL,
    is_test INTEGER,
    exact_duplicate_extra INTEGER,
    repeated_order_id INTEGER,
    conflicting_repeated_order_id INTEGER,
    created_at_utc TEXT,
    created_at_ist TEXT,
    timezone_status TEXT,
    source_timestamp_parse_valid INTEGER,
    refund_treatment TEXT
);

CREATE TABLE IF NOT EXISTS orders_exact_duplicate_extras_removed (
    source_file_row INTEGER,
    order_id TEXT,
    customer_id TEXT,
    store_id TEXT,
    rider_id TEXT,
    city TEXT,
    created_at TEXT,
    source_system TEXT,
    status TEXT,
    gmv REAL,
    discount REAL,
    delivery_fee REAL,
    promo_code TEXT,
    promised_minutes INTEGER,
    delivered_minutes REAL,
    is_test INTEGER,
    exact_duplicate_extra INTEGER,
    repeated_order_id INTEGER,
    conflicting_repeated_order_id INTEGER
);

CREATE TABLE IF NOT EXISTS experiment_assignment (
    source_file_row INTEGER,
    customer_id TEXT PRIMARY KEY,
    experiment_group TEXT,
    assigned_at TEXT
);

CREATE TABLE IF NOT EXISTS rider_cost_by_hour (
    source_file_row INTEGER,
    hour INTEGER PRIMARY KEY,
    rider_cost_per_order REAL
);

CREATE TABLE IF NOT EXISTS stores (
    source_file_row INTEGER,
    store_id TEXT PRIMARY KEY,
    city TEXT,
    night_enabled INTEGER
);

CREATE TABLE IF NOT EXISTS cost_constants (
    name TEXT PRIMARY KEY,
    value REAL,
    scope_or_limit TEXT
);

CREATE TEMP TABLE m3_v11_raw_orders (order_id TEXT, created_at TEXT);
