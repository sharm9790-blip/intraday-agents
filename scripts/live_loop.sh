#!/bin/bash
# One watcher job (watch.yml). In market hours it keeps checking every 5 minutes. Next to it
# live.py watches real-time prices every few seconds; it writes outside the checkout ($LIVE),
# which is copied into the state before each save. Outside market hours: one check.
#
# GitHub stops a job after 6 hours, so after ROUND minutes it asks for a second job and keeps
# watching until that one is ready (handover, a few seconds):
#   new job: loads everything, pushes state/ready.json for the old job's id
#   old job: stops, saves its open trades, writes "to": <new id> in state/runner.json
#   new job: reads the open trades and goes on
# state/runner.json also says which job is active, so another start never trades beside it.
#
# Arg 1: the state branch checkout. TAKEOVER: id of the job to take over from (set by it),
# or "now" to start at once after a job was stopped by hand.
set -u
ST=$1
ROUND=${ROUND:-320}
BRANCH=${STATE_BRANCH:-claude/intraday-state}
REF=${CODE_REF:-main}
ID=${GITHUB_RUN_ID:-local}
TAKEOVER=${TAKEOVER:-}
FROM=${HOURS_FROM:-0855} TO=${HOURS_TO:-1555} LIVE_TO=${LIVE_TO:-1515}
STALE=420          # seconds without a sign of life from the active job
export TZ=Asia/Kolkata
began=$(date +%s)
hm() { echo $((10#$(date +%H%M))); }

in_hours() {
  [ "$(date +%u)" -le 5 ] && [ "$(hm)" -ge $((10#$FROM)) ] && [ "$(hm)" -lt $((10#$TO)) ] \
    && ! grep -q '"holiday": true' "$ST/state/watch.json"
}

field() {     # field <file> <key> from the newest state on GitHub
  git -C "$ST" show "origin/$BRANCH:state/$1" 2>/dev/null |
    python3 -c 'import json,sys; print(json.load(sys.stdin).get(sys.argv[1], ""))' "$2" 2>/dev/null
}
fetch() { git -C "$ST" fetch -q origin "$BRANCH" 2>/dev/null; }

runner() {    # runner <time of the last sign of life, 0 = no job active> [job that takes over]
  printf '{"id": "%s", "at": %s, "to": "%s"}\n' "$ID" "$1" "${2:-}" > "$ST/state/runner.json"
}

save() {
  cd "$ST" || return 1
  if [ -n "$(git status --porcelain state/)" ]; then
    git add state/ && git commit -q -m "watch $(date +%H:%M)"
  fi
  for i in 1 2 3 4 5; do
    git pull -q --rebase origin "$BRANCH" && git push -q origin "HEAD:$BRANCH" && return 0
    git rebase --abort 2>/dev/null
    sleep 2
  done
  echo "::error::could not save watcher state"; return 1
}

LIVE=${RUNNER_TEMP:-/tmp}/live.json
FLAG=${RUNNER_TEMP:-/tmp}/traded
GO=${RUNNER_TEMP:-/tmp}/go
PID=""
rm -f "$FLAG" "$GO" "$GO.up"
trap '[ -n "$PID" ] && kill "$PID" 2>/dev/null' EXIT

live() {      # start it (again) while there is something to watch
  in_hours && [ "$(hm)" -lt $((10#$LIVE_TO)) ] || return 0
  [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null && return 0
  grep -q '"done": true' "$LIVE" 2>/dev/null && grep -q "\"date\": \"$(date +%F)\"" "$LIVE" && return 0
  python3 -u watcher/live.py "$LIVE" "$ST/state/nse_ids.json" "$FLAG" "$@" &
  PID=$!
}

stop_live() {
  [ -n "$PID" ] && kill "$PID" 2>/dev/null && wait "$PID" 2>/dev/null
  PID=""
  [ -f "$LIVE" ] && cp "$LIVE" "$ST/state/live.json"
}

fetch
if [ -n "$TAKEOVER" ] && [ "$TAKEOVER" != now ]; then
  live "$GO"                                    # warm: everything loaded, not trading yet
  for i in $(seq 1 60); do [ -f "$GO.up" ] || ! kill -0 "$PID" 2>/dev/null && break; sleep 1; done
  printf '{"for": "%s", "id": "%s"}\n' "$TAKEOVER" "$ID" > "$ST/state/ready.json"
  (save) || exit 1
  echo "ready $(date +%H:%M:%S), waiting for job $TAKEOVER"
  while :; do
    fetch
    [ "$(field runner.json id)" = "$TAKEOVER" ] && [ "$(field runner.json to)" = "$ID" ] && break
    at=$(field runner.json at)
    age=$(( $(date +%s) - ${at:-0} ))
    if [ "$age" -gt "$STALE" ]; then echo "job $TAKEOVER is gone"; break; fi
    if [ "$(field runner.json id)" != "$TAKEOVER" ] || ! in_hours; then echo "not needed"; exit 0; fi
    sleep 1
  done
  git -C "$ST" merge -q --ff-only "origin/$BRANCH" || (save) || exit 1
  cp "$ST/state/live.json" "$LIVE" 2>/dev/null
  touch "$GO"
  echo "took over $(date +%H:%M:%S)"
else
  at=$(field runner.json at)
  if in_hours && [ "$TAKEOVER" != now ] && [ "$(field runner.json id)" != "$ID" ] && [ $(( $(date +%s) - ${at:-0} )) -lt "$STALE" ]; then
    echo "job $(field runner.json id) is watching already"; exit 0
  fi
  cp "$ST/state/live.json" "$LIVE" 2>/dev/null
fi

fails=0
asked=0
while :; do
  live
  [ -f "$LIVE" ] && cp "$LIVE" "$ST/state/live.json"
  echo "── $(date +%H:%M:%S)"
  if in_hours && [ -z "${in_charge:-}" ]; then      # say so at once, before the slower part
    runner "$(date +%s)"; (save) && in_charge=1
  fi
  python3 watcher/watch.py "$ST/state" || echo "watch.py failed"
  if in_hours; then runner "$(date +%s)"; else runner 0; fi
  if (save); then fails=0; else fails=$((fails + 1)); fi
  [ "$fails" -ge 3 ] && exit 1
  in_hours || break
  # 40 s after the next 5-min candle closes, or at once after a live trade (to save it)
  next=$(( $(date +%s) + 300 - ($(date +%s) - 40) % 300 ))
  while [ "$(date +%s)" -lt "$next" ] && [ ! -f "$FLAG" ]; do
    if [ $(( $(date +%s) - began )) -ge $((ROUND * 60)) ]; then
      if [ $(( $(date +%s) - asked )) -ge 600 ]; then
        [ "$asked" -gt 0 ] && [ -z "${warned:-}" ] && warned=1 && (cd watcher && python3 -c 'import watch
watch.telegram("⚠️ <b>HANDOVER DELAYED</b>\nThe second job has not started yet. Prices are still checked by the first one; asking again.")')
        gh workflow run watch.yml --ref "$REF" -f takeover="$ID" && echo "next job requested $(date +%H:%M:%S)"
        asked=$(date +%s)
      fi
      fetch
      if [ "$(field ready.json for)" = "$ID" ]; then
        stop_live
        runner "$(date +%s)" "$(field ready.json id)"
        (save) && { echo "handed over $(date +%H:%M:%S)"; exit 0; }
        live                                    # could not save: keep watching
      fi
    fi
    sleep 2
  done
  rm -f "$FLAG"
done
[ "$fails" -eq 0 ]
