#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

usage() {
  cat <<'EOF'
Usage:
  ./run_uploader.sh [--build] init
  ./run_uploader.sh [--build] single <relative-photo-dir> <batch-name> [project-id]
  ./run_uploader.sh [--build] tree <relative-root-dir> [project-id]
  ./run_uploader.sh [--build] upload-open [limit-per-batch]
  ./run_uploader.sh [--build] test

Examples:
  ./run_uploader.sh init
  ./run_uploader.sh single sample-photos test-one-photo 281532
  ./run_uploader.sh tree sample-photos 281532
  ./run_uploader.sh upload-open
  ./run_uploader.sh --build test

Notes:
  - Paths are relative to this repository root and mapped into the container as /app/<path>.
  - 'single' scans one folder into one batch, then uploads all open batches.
  - 'tree' expects project/site/YYYYMMDD folders, then uploads all open batches.
  - Images are not rebuilt unless you pass --build.
EOF
}

require_arg() {
  local value="${1:-}"
  local message="$2"
  if [[ -z "$value" ]]; then
    echo "$message" >&2
    usage
    exit 1
  fi
}

to_container_path() {
  local input="$1"
  local normalized="${input//\\//}"
  normalized="${normalized#./}"
  echo "/app/${normalized}"
}

ensure_services() {
  docker compose up -d db dashboard swagger
}

RUN_WITH_BUILD=0

run_uploader_compose() {
  if [[ "$RUN_WITH_BUILD" -eq 1 ]]; then
    docker compose run --rm --build uploader "$@"
  else
    docker compose run --rm uploader "$@"
  fi
}

ensure_db() {
  run_uploader_compose inat-uploader init-db
}

scan_single() {
  local relative_dir="$1"
  local batch_name="$2"
  local project_id="${3:-}"
  local container_dir
  container_dir="$(to_container_path "$relative_dir")"

  if [[ -n "$project_id" ]]; then
    run_uploader_compose \
      inat-uploader scan "$container_dir" --batch-name "$batch_name" --project-id "$project_id"
  else
    run_uploader_compose \
      inat-uploader scan "$container_dir" --batch-name "$batch_name"
  fi
}

scan_tree() {
  local relative_dir="$1"
  local project_id="${2:-}"
  local container_dir
  container_dir="$(to_container_path "$relative_dir")"

  if [[ -n "$project_id" ]]; then
    run_uploader_compose \
      inat-uploader scan-tree "$container_dir" --project-id "$project_id"
  else
    run_uploader_compose \
      inat-uploader scan-tree "$container_dir"
  fi
}

upload_open() {
  local limit_per_batch="${1:-}"
  if [[ -n "$limit_per_batch" ]]; then
    run_uploader_compose \
      inat-uploader upload-open-batches --limit-per-batch "$limit_per_batch"
  else
    run_uploader_compose \
      inat-uploader upload-open-batches
  fi
}

if [[ "${1:-}" == "--build" ]]; then
  RUN_WITH_BUILD=1
  shift
fi

command="${1:-}"

case "$command" in
  init)
    ensure_services
    ensure_db
    echo "Services are ready."
    echo "Swagger UI: http://localhost:8088"
    echo "Dashboard:  http://localhost:8090"
    ;;
  single)
    relative_dir="${2:-}"
    batch_name="${3:-}"
    project_id="${4:-}"
    require_arg "$relative_dir" "Missing <relative-photo-dir>."
    require_arg "$batch_name" "Missing <batch-name>."
    ensure_services
    ensure_db
    scan_single "$relative_dir" "$batch_name" "$project_id"
    upload_open
    ;;
  tree)
    relative_dir="${2:-}"
    project_id="${3:-}"
    require_arg "$relative_dir" "Missing <relative-root-dir>."
    ensure_services
    ensure_db
    scan_tree "$relative_dir" "$project_id"
    upload_open
    ;;
  upload-open)
    ensure_services
    upload_open "${2:-}"
    ;;
  test)
    run_uploader_compose python -m pytest
    ;;
  *)
    usage
    exit 1
    ;;
esac
