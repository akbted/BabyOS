#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root_dir="$(cd -- "${script_dir}/.." && pwd)"
targets=("${root_dir}/logs" "${root_dir}/data")
assume_yes=false

for arg in "$@"; do
  case "$arg" in
    --yes|-y) assume_yes=true ;;
    -h|--help)
      printf 'Usage: %s [--yes]\n' "$0"
      exit 0
      ;;
    *)
      printf 'Unknown argument: %s\n' "$arg" >&2
      exit 2
      ;;
  esac
done

printf 'Targets:\n'
for dir in "${targets[@]}"; do
  if [[ -d "$dir" ]]; then
    printf '  %s (%s)\n' "$dir" "$(du -sh "$dir" | cut -f1)"
  else
    printf '  %s (missing; will be created)\n' "$dir"
  fi
done

if [[ "$assume_yes" != true ]]; then
  read -r -p "Delete all contents above? [y/N] " reply
  case "$reply" in
    y|Y|yes|YES|Yes) ;;
    *)
      printf 'Aborted.\n'
      exit 0
      ;;
  esac
fi

shopt -s nullglob dotglob
for dir in "${targets[@]}"; do
  mkdir -p -- "$dir"
  for entry in "$dir"/*; do
    rm -rf -- "$entry"
  done
done
shopt -u nullglob dotglob

printf 'Cleared logs/ and data/.\n'