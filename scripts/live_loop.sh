#!/bin/bash
# One watcher job (watch.yml). In market hours it keeps checking every 5 minutes for up to
# ROUND minutes and then asks for one more run, so a single start in the morning is enough
# for the whole day. Next to it live.py watches real-time prices every few seconds; it writes
# outside the checkout ($LIVE), which is copied into the state before each save. Outside market hours: one check. Arg 1: the state branch checkout.
set -u
ST=$1
ROUND=${ROUND:-335}
export TZ=Asia/Kolkata
began=$(date +%s)

in_hours() {
  [ "$(date +%u)" -le 5 ] && [ "$(date +%H%M)" -ge 0855 ] && [ "$(date +%H%M)" -lt 1555 ] \
    && ! grep -q '"holiday": true' "$ST/state/watch.json"
}

save() {
  cd "$ST" || return 1
  if [ -n "$(git status --porcelain state/)" ]; then
    git add state/ && git commit -q -m "watch $(date +%H:%M)"
  fi
  for i in 1 2 3; do
    git pull -q --rebase origin claude/intraday-state && git push -q origin HEAD:claude/intraday-state && return 0
    sleep 3
  done
  echo "::error::could not save watcher state"; return 1
}

LIVE=${RUNNER_TEMP:-/tmp}/live.json
FLAG=${RUNNER_TEMP:-/tmp}/traded
PID=""
cp "$ST/state/live.json" "$LIVE" 2>/dev/null

live() {      # start it (again) while there is something to watch
  in_hours && [ "$(date +%H%M)" -lt 1515 ] || return 0
  [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null && return 0
  grep -q '"done": true' "$LIVE" 2>/dev/null && grep -q "\"date\": \"$(date +%F)\"" "$LIVE" && return 0
  python3 -u watcher/live.py "$LIVE" "$ST/state/nse_ids.json" "$FLAG" &
  PID=$!
}
trap '[ -n "$PID" ] && kill "$PID" 2>/dev/null' EXIT

fails=0
while :; do
  live
  [ -f "$LIVE" ] && cp "$LIVE" "$ST/state/live.json"
  echo "── $(date +%H:%M:%S)"
  python3 watcher/watch.py "$ST/state" || echo "watch.py failed"
  if (save); then fails=0; else fails=$((fails + 1)); fi
  [ "$fails" -ge 3 ] && exit 1
  in_hours || break
  if [ $(( $(date +%s) - began )) -ge $((ROUND * 60)) ]; then
    [ -n "$PID" ] && kill "$PID" 2>/dev/null && wait "$PID" 2>/dev/null
    [ -f "$LIVE" ] && cp "$LIVE" "$ST/state/live.json" && (save)      # the next job goes on from here
    gh workflow run watch.yml --ref main && echo "next round requested"
    break
  fi
  # 40 s after the next 5-min candle closes, or at once after a live trade (to save it)
  next=$(( $(date +%s) + 300 - ($(date +%s) - 40) % 300 ))
  while [ "$(date +%s)" -lt "$next" ] && [ ! -f "$FLAG" ]; do sleep 2; done
  rm -f "$FLAG"
done
[ "$fails" -eq 0 ]
