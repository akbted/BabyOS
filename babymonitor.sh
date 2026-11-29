#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$ROOT/logs/babymonitor.pid"
LOG_FILE="$ROOT/logs/babymonitor.log"

running() {
  [[ -f "$PID_FILE" ]] && kill -0 "$(<"$PID_FILE")" 2>/dev/null
}

start() {
  if running; then
    echo "already running (pid $(<"$PID_FILE"))"
    return 0
  fi
  mkdir -p "$ROOT/logs"
  cd "$ROOT"
  nohup uv run babymonitor "$@" >> "$LOG_FILE" 2>&1 &
  echo $! > "$PID_FILE"
  echo "started pid $(<"$PID_FILE"); log: $LOG_FILE"
}

stop() {
  if ! running; then
    echo "not running"
    rm -f "$PID_FILE"
    return 0
  fi
  pid="$(<"$PID_FILE")"
  kill "$pid"
  for _ in 1 2 3 4 5; do
    kill -0 "$pid" 2>/dev/null || break
    sleep 1
  done
  if kill -0 "$pid" 2>/dev/null; then
    echo "still running; use: kill -9 $pid"
    return 1
  fi
  rm -f "$PID_FILE"
  echo "stopped"
}

case "${1:-}" in
  start) shift; start "$@" ;;
  stop) stop ;;
  *) echo "usage: $0 {start [--no-alerts ...]|stop}"; exit 1 ;;
esac