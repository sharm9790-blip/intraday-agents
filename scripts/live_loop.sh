#!/bin/bash
# One watcher job (watch.yml). In market hours it keeps checking every 5 minutes for up to
# ROUND minutes and then asks for one more run, so a single start in the morning is enough
# for the whole day. Outside market hours: one check. Arg 1: the state branch checkout.
set -u
ST=$1
ROUND=${ROUND:-100}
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

fails=0
while :; do
  echo "── $(date +%H:%M:%S)"
  python3 watcher/watch.py "$ST/state" || echo "watch.py failed"
  if (save); then fails=0; else fails=$((fails + 1)); fi
  [ "$fails" -ge 3 ] && exit 1
  in_hours || break
  if [ $(( $(date +%s) - began )) -ge $((ROUND * 60)) ]; then
    gh workflow run watch.yml --ref main && echo "next round requested"
    break
  fi
  # 40 s after the next 5-min candle closes
  sleep $(( 300 - ($(date +%s) - 40) % 300 ))
done
[ "$fails" -eq 0 ]
