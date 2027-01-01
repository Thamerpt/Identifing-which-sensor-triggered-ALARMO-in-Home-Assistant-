#!/bin/sh
# Helper for the person snapshots automations. Home Assistant calls it through
# the shell commands in packages/person_snapshots.yaml.
#
#   publish <camera> <file>  check the picture exists, then make it the latest one
#   cleanup <days>           delete pictures older than <days> (1-365)
#   usage                    print how full the disk is, in percent
#
# Exit codes: 0 done, 1 failed, 2 called with something it will not accept.
set -u

ROOT="${PERSON_SNAPSHOTS_DIR:-/media/person_snapshots}"
PLACEHOLDER="$(dirname "$0")/no_recent_picture.jpg"

reject() {
  echo "person_snapshots: $1" >&2
  exit 2
}

publish() {
  camera="$1"
  file="$2"
  case "$camera" in '' | latest | *[!a-z0-9_]*) reject "bad camera name '$camera'" ;; esac
  case "$file" in '' | .* | */*) reject "bad file name '$file'" ;; esac

  # camera.snapshot can report success without saving anything, so check the file.
  if [ ! -s "$ROOT/$camera/$file" ]; then
    echo "person_snapshots: no picture was saved at $ROOT/$camera/$file" >&2
    return 1
  fi

  # Copy, then rename, so the dashboard never reads a half-written picture.
  mkdir -p "$ROOT/latest" &&
    cp "$ROOT/$camera/$file" "$ROOT/latest/.$camera.tmp" &&
    mv -f "$ROOT/latest/.$camera.tmp" "$ROOT/latest/${camera}_last_person.jpg"
}

# Usage: expired <minutes> [extra find action]
expired() {
  minutes="$1"
  shift
  find "$ROOT" -mindepth 2 -maxdepth 2 -type f -name '*.jpg' \
    ! -path "$ROOT/latest/*" -mmin "+$minutes" "$@"
}

cleanup() {
  days="$1"
  case "$days" in '' | 0* | *[!0-9]* | ????*) reject "bad number of days '$days'" ;; esac
  [ "$days" -le 365 ] || reject "bad number of days '$days'"
  [ -d "$ROOT" ] || return 0
  minutes=$((days * 1440))
  status=0

  expired "$minutes" -delete || status=1
  [ -z "$(expired "$minutes")" ] || status=1

  for picture in "$ROOT"/latest/*_last_person.jpg; do
    [ -f "$picture" ] || continue
    [ -n "$(find "$picture" -mmin "+$minutes")" ] || continue
    # Without the placeholder, no picture is better than an expired one.
    cp "$PLACEHOLDER" "$picture" || rm -f "$picture" || status=1
  done
  return "$status"
}

usage() {
  dir="$ROOT"
  while [ ! -d "$dir" ]; do dir="$(dirname "$dir")"; done
  df -P "$dir" | awk 'NR == 2 { sub("%", "", $(NF - 1)); print $(NF - 1) }'
}

case "${1:-}" in
  publish) publish "${2:-}" "${3:-}" ;;
  cleanup) cleanup "${2:-}" ;;
  usage) usage ;;
  *) reject "unknown command '${1:-}'" ;;
esac
