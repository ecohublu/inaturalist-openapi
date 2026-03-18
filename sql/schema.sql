CREATE TABLE IF NOT EXISTS upload_batches (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    source_dir TEXT NOT NULL UNIQUE,
    project_id INTEGER NULL,
    project_name VARCHAR(255) NULL,
    site_name VARCHAR(255) NULL,
    survey_date VARCHAR(8) NULL,
    image_count INTEGER NOT NULL DEFAULT 0,
    video_count INTEGER NOT NULL DEFAULT 0,
    unsupported_count INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at TIMESTAMPTZ NULL,
    finished_at TIMESTAMPTZ NULL
);

CREATE TABLE IF NOT EXISTS upload_items (
    id SERIAL PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES upload_batches(id) ON DELETE CASCADE,
    file_path TEXT NOT NULL,
    file_hash VARCHAR(64) NOT NULL UNIQUE,
    observed_at TIMESTAMPTZ NULL,
    latitude VARCHAR(64) NULL,
    longitude VARCHAR(64) NULL,
    taxon_name_raw VARCHAR(255) NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    retry_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS inaturalist_records (
    id SERIAL PRIMARY KEY,
    upload_item_id INTEGER NOT NULL UNIQUE REFERENCES upload_items(id) ON DELETE CASCADE,
    observation_id INTEGER NULL,
    photo_id INTEGER NULL,
    project_id INTEGER NULL,
    uploaded_at TIMESTAMPTZ NULL,
    response_payload TEXT NULL
);
