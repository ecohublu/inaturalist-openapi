# iNaturalist OpenAPI and Uploader

This repository contains two related parts:

- an OpenAPI / Swagger description for documented iNaturalist v1 endpoints
- a PostgreSQL-backed uploader for tracking local photos and uploading them to iNaturalist

## What This Project Does

The uploader is designed for a local folder workflow where you want to:

- scan photo folders into batches
- track upload state in PostgreSQL
- skip folders that were already registered
- upload observations and photos to iNaturalist
- monitor progress from a local dashboard

Current folder layout support:

```text
root/
  project-name/
    site-name/
      YYYYMMDD/
        image-001.jpg
        image-002.jpg
        clip-001.mp4
```

Behavior:

- each `project/site/YYYYMMDD` folder becomes one batch
- images are registered for upload
- videos are counted only and are not uploaded
- unsupported files are counted only
- folders already registered in the local DB are skipped

## Features

- PostgreSQL-backed upload tracking
- file hash dedupe
- batch-level progress dashboard
- collection project aware logic
- retry support for failed items
- Swagger UI for documented iNaturalist endpoints
- test coverage with `pytest`

## Project Structure

```text
.
├─ docker-compose.yml
├─ Dockerfile
├─ openapi.yaml
├─ run_uploader.sh
├─ uploader.env.example
├─ sql/
│  └─ schema.sql
├─ src/
│  └─ inaturalist_uploader/
│     ├─ cli.py
│     ├─ client.py
│     ├─ config.py
│     ├─ constants.py
│     ├─ dashboard.py
│     ├─ db.py
│     ├─ enums.py
│     ├─ models.py
│     ├─ reporting.py
│     ├─ scanner.py
│     ├─ service.py
│     └─ templates/
│        └─ dashboard.html
└─ tests/
```

## Services

Docker Compose starts these services:

- `db`: PostgreSQL for uploader state
- `uploader`: Python CLI container
- `dashboard`: FastAPI dashboard at `http://localhost:8090`
- `swagger`: Swagger UI at `http://localhost:8088`

Default host ports:

- PostgreSQL: `5433`
- Dashboard: `8090`
- Swagger UI: `8088`

## Environment

Copy the example file first:

### PowerShell

```powershell
cd D:\inaturalist-openapi
Copy-Item uploader.env.example .env
```

### Bash / WSL

```bash
cd /mnt/d/inaturalist-openapi
cp uploader.env.example .env
```

Fill `.env` with at least:

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@db:5432/inat_uploader
INATURALIST_BASE_URL=https://api.inaturalist.org/v1
INATURALIST_ACCESS_TOKEN=your_token_here
DEFAULT_PROJECT_ID=281532
REQUEST_TIMEOUT_SECONDS=30
```

Notes:

- `INATURALIST_ACCESS_TOKEN` is required for upload commands
- `DEFAULT_PROJECT_ID` is optional
- for Docker Compose, keep `DATABASE_URL` pointing to `db:5432`

## Getting an iNaturalist Token

iNaturalist currently provides a JWT token page here:

- `https://www.inaturalist.org/users/api_token`

This token expires, so plan to refresh it when needed.

## Getting a Numeric Project ID

If you only know the project slug or title, query:

```text
https://api.inaturalist.org/v1/projects?q=<project-name-or-slug>
```

Use `results[0].id` as the numeric `project_id`.

Example:

- slug: `test_upload-b8667dab-0f23-4059-859b-309a4279c5aa`
- numeric project id: `281532`

## Quick Start With Docker Compose

### PowerShell

```powershell
cd D:\inaturalist-openapi
docker compose up -d db dashboard swagger
docker compose run --rm uploader inat-uploader init-db
```

### Bash / WSL

```bash
cd /mnt/d/inaturalist-openapi
docker compose up -d db dashboard swagger
docker compose run --rm uploader inat-uploader init-db
```

Open:

- Dashboard: `http://localhost:8090`
- Swagger UI: `http://localhost:8088`

## One-Shot Shell Script

For Bash / WSL, the recommended wrapper is:

```bash
./run_uploader.sh init
./run_uploader.sh single sample-photos test-one-photo 281532
./run_uploader.sh tree sample-photos 281532
./run_uploader.sh upload-open
./run_uploader.sh test
./run_uploader.sh --build test
```

### Script Syntax

```bash
./run_uploader.sh [--build] init
./run_uploader.sh [--build] single <relative-photo-dir> <batch-name> [project-id]
./run_uploader.sh [--build] tree <relative-root-dir> [project-id]
./run_uploader.sh [--build] upload-open [limit-per-batch]
./run_uploader.sh [--build] test
```

Examples:

```bash
./run_uploader.sh init
./run_uploader.sh single sample-photos test-one-photo 281532
./run_uploader.sh tree sample-photos 281532
./run_uploader.sh upload-open
```

Notes:

- paths are relative to the repository root
- inside the container they are mapped to `/app/<path>`
- `single` scans one folder into one batch, then uploads all open batches
- `tree` scans `project/site/YYYYMMDD`, then uploads all open batches
- images are not rebuilt unless `--build` is passed

## CLI Commands

You can also call the CLI directly through Docker Compose.

### Initialize DB

```powershell
docker compose run --rm uploader inat-uploader init-db
```

### Scan One Folder

```powershell
docker compose run --rm uploader inat-uploader scan /app/sample-photos --batch-name test-one-photo --project-id 281532
```

### Scan a Tree

```powershell
docker compose run --rm uploader inat-uploader scan-tree /app/sample-photos --project-id 281532
```

### Upload One Batch

```powershell
docker compose run --rm uploader inat-uploader upload-batch 1
```

With limit:

```powershell
docker compose run --rm uploader inat-uploader upload-batch 1 --limit 1
```

### Retry Failed Items in One Batch

```powershell
docker compose run --rm uploader inat-uploader retry-failed 1
```

### Upload All Open Batches

```powershell
docker compose run --rm uploader inat-uploader upload-open-batches
```

With batch limit:

```powershell
docker compose run --rm uploader inat-uploader upload-open-batches --limit-per-batch 5
```

### List All Batches

```powershell
docker compose run --rm uploader inat-uploader list-batches
```

This prints one line per batch, including:

- batch id
- project
- site
- survey date
- batch status
- total items
- completed / uploading / pending / failed counts

### Show One Batch

```powershell
docker compose run --rm uploader inat-uploader show-batch 1
```

This prints detailed information for a single batch, including:

- source directory
- project id
- media counts
- item status counts
- created / started / finished timestamps

## Upload Workflow

The uploader works in two stages:

1. `scan` or `scan-tree`
   - scans local folders
   - creates `upload_batches`
   - creates `upload_items`
   - records media counts
2. `upload-batch` or `upload-open-batches`
   - creates observations
   - uploads photos
   - records upload state and errors

Use `list-batches` and `show-batch` if you want to inspect the current queue without opening PostgreSQL directly.

This is intentional. It lets you:

- review batches before upload
- retry failed items later
- avoid re-scanning folders already registered

## Database Tables

The local PostgreSQL database stores:

- `upload_batches`
- `upload_items`
- `inaturalist_records`

High-level meaning:

- `upload_batches`: one folder-level batch
- `upload_items`: one local image file
- `inaturalist_records`: mapping to remote iNaturalist records

## Dashboard

Dashboard URL:

- `http://localhost:8090`

The dashboard currently focuses on:

- which project/site batches are `待上傳`
- which are `上傳中`
- which are `已完成`
- recent failed items

Refresh behavior:

- auto refresh every 15 minutes

## Frontend / API Endpoints

The dashboard now also exposes JSON endpoints so a separate frontend can reuse the same data without creating extra tables.

Available endpoints:

- `GET /api/dashboard`
  - summary counts
  - batch list
  - recent failed items
- `GET /api/batches`
  - batch list only
  - supports optional query param: `status`
- `GET /api/batches/{id}`
  - single batch detail

Examples:

```text
http://localhost:8090/api/dashboard
http://localhost:8090/api/batches
http://localhost:8090/api/batches?status=已完成
http://localhost:8090/api/batches/1
```

Recommended usage:

- use `/api/dashboard` for the main overview page
- use `/api/batches` for list pages or filters
- use `/api/batches/{id}` for a detail panel or detail page

## Swagger UI

Swagger UI URL:

- `http://localhost:8088`

You can also load `openapi.yaml` into:

- `https://editor.swagger.io/`

## Collection vs Traditional Projects

If your iNaturalist project is a `collection` project:

- the uploader does not manually add observations to the project
- it relies on iNaturalist project rules

If your project is `traditional`:

- the uploader can call the manual add step

## Current Upload Metadata Support

The current uploader flow already supports these observation payload fields:

- `observed_at`
- `latitude`
- `longitude`
- `species_guess`

However, the current scanner only auto-extracts:

- file hash
- observed time from file timestamp

It does **not** yet automatically parse and populate:

- species name from an external metadata source
- latitude / longitude from EXIF or CSV
- altitude / elevation

If you want those fields uploaded, the next step is to add a metadata import path such as CSV or EXIF parsing.

## Media Support and Limits

Current local scanner behavior:

- supported images: `.jpg`, `.jpeg`, `.png`, `.webp`
- counted videos: `.mp4`, `.mov`, `.avi`, `.m4v`, `.mts`, `.mkv`, `.wmv`
- other files are counted as unsupported

Current uploader behavior:

- uploads images only
- does not upload videos

iNaturalist platform notes:

- observations do not require media, but no-media observations are marked `Casual`
- iNaturalist accepts common image formats such as JPG and PNG
- public documentation for total account storage quota is not clearly published
- in practice, it is safer to pre-check file size and format before upload

## Resetting the Local Uploader Database

If you want to wipe the uploader database completely:

### PowerShell

```powershell
cd D:\inaturalist-openapi
docker compose down
docker volume rm inaturalist-openapi_postgres_data
docker compose up -d db dashboard swagger
docker compose run --rm uploader inat-uploader init-db
```

### Bash / WSL

```bash
cd /mnt/d/inaturalist-openapi
docker compose down
docker volume rm inaturalist-openapi_postgres_data
docker compose up -d db dashboard swagger
docker compose run --rm uploader inat-uploader init-db
```

Important:

- this only clears the local uploader database
- it does not delete observations already uploaded to iNaturalist

## Tests

Run tests with Docker Compose:

```powershell
docker compose run --rm uploader python -m pytest
```

Current test coverage includes:

- CLI command wiring
- DB initialization
- directory scan
- tree scan
- duplicate hash skipping
- already-registered folder skipping
- collection project behavior
- upload state transitions
- dashboard aggregation and rendering

## Design Notes

- the uploader is PostgreSQL-backed in normal use
- tests use SQLite for speed
- `run_uploader.sh` is intended for Bash / WSL
- PowerShell users can call `docker compose run --rm uploader inat-uploader ...` directly
- this repository currently focuses on image uploads and batch tracking

## OpenAPI Scope

`openapi.yaml` is an expanded practical subset of documented iNaturalist v1 endpoints.

Included endpoint groups:

- Observations
- Observation Photos
- Observation Sounds
- Projects
- Taxa
- Users
- Places
- Search
- Identifications
- Comments
- Posts
- Messages
- Controlled Terms
- Observation Fields
- Annotations

Useful references:

- Official API docs: https://api.inaturalist.org/docs
- Official API repo: https://github.com/inaturalist/iNaturalistAPI
- API reference pages: https://www.inaturalist.org/pages/api+reference
