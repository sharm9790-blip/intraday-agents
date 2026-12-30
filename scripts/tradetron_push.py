#!/usr/bin/env python3
"""Save Tradetron's own fills of the two option strategies to state/tradetron.json (branch
claude/intraday-state), where the watcher turns them into the daily 6-result card. READ ONLY
towards Tradetron: it only stores what was read. No account ids are saved (the repo is public).

Usage: python3 scripts/tradetron_push.py fills.json [--dry]
fills.json: {"straddle": [fill, …], "options": [fill, …]} (or one of them), each fill copied as it is from the
"fills" list of tt_get_my_deployed_strategy_detail:
  {"at": "2026-12-30T07:44:14Z", "instrument": "OPTIDX_NIFTY_05JAN2027_PE_25400", "quantity": 65, "price": 317.4}
The tool shows the last 7 days. A day is stored only when its positions add up to zero; a weekday
without fills is stored as "no trade". Days before START are ignored.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "watcher"))
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
START = "2026-12-30"
CLOSED = "15:12"           # both strategies are out at 15:10
BRANCH = "claude/intraday-state"
LOT = 65


def convert(raw, now, holidays):
    """→ ({day: {"straddle": [...], "options": [...]}}, [problems])"""
    days, bad = {}, []
    today = now.date()
    want = [(today - dt.timedelta(days=i)).isoformat() for i in range(6)]
    want = [d for d in want if d >= START and d not in holidays and dt.date.fromisoformat(d).weekday() < 5
            and (d < today.isoformat() or f"{now:%H:%M}" >= CLOSED)]
    for key in ("straddle", "options"):
        if not isinstance(raw.get(key), list):
            bad.append(f"{key}: fills not read")
            continue
        by = {d: [] for d in want}
        for f in raw[key]:
            t = dt.datetime.fromisoformat(f["at"].replace("Z", "+00:00")).astimezone(IST)
            m = re.fullmatch(r"OPTIDX_NIFTY_(\d{2}[A-Z]{3}\d{4})_(CE|PE)_(\d+)", f["instrument"])
            q, px = int(f["quantity"]), float(f["price"])
            if not m or not q or q % LOT or not 0 < px < 5000 or not "09:15" <= f"{t:%H:%M}" <= "15:40":
                raise SystemExit(f"❌ unexpected fill, nothing saved: {f}")
            if t.date().isoformat() in by:
                exp = dt.datetime.strptime(m[1].title(), "%d%b%Y").strftime("%Y%m%d")
                by[t.date().isoformat()].append({"m": t.hour * 60 + t.minute, "name": f"NO{exp}{m[2][0]}{m[3]}",
                                                 "qty": q, "price": round(px, 2)})
        for d, fs in by.items():
            net = {}
            for f in fs:
                net[f["name"]] = net.get(f["name"], 0) + f["qty"]
            if any(net.values()):
                bad.append(f"{key} {d}: positions don't add up to zero, not saved")
            else:
                days.setdefault(d, {})[key] = sorted(fs, key=lambda f: f["m"])
    return days, bad


def pnl(fills):
    return round(-sum(f["qty"] * f["price"] for f in fills), 2)


def git(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout


def push(days, now, repo):
    for _ in range(4):         # the watcher saves to the same branch: fetch again and retry
        git("fetch", "-q", "origin", BRANCH, cwd=repo)
        with tempfile.TemporaryDirectory() as tmp:
            wt = os.path.join(tmp, "s")
            git("worktree", "add", "-q", "--detach", wt, f"origin/{BRANCH}", cwd=repo)
            try:
                path = os.path.join(wt, "state", "tradetron.json")
                try:
                    with open(path) as f:
                        doc = json.load(f)
                except FileNotFoundError:
                    doc = {"days": {}}
                old = json.dumps(doc["days"], sort_keys=True)
                for d, r in days.items():
                    doc["days"].setdefault(d, {}).update(r)
                if json.dumps(doc["days"], sort_keys=True) == old:
                    return "already saved"
                doc["read_at"] = now.isoformat(timespec="minutes")
                with open(path, "w") as f:
                    json.dump(doc, f, indent=1)
                git("add", "state/tradetron.json", cwd=wt)
                git("commit", "-q", "-m", f"tradetron results {now:%d %b %H:%M}", cwd=wt)
                try:
                    git("push", "-q", "origin", f"HEAD:{BRANCH}", cwd=wt)
                    return "saved"
                except subprocess.CalledProcessError:
                    continue
            finally:
                git("worktree", "remove", "--force", wt, cwd=repo)
    raise SystemExit("❌ could not push, try again")


if __name__ == "__main__":
    import watch
    now = dt.datetime.now(IST)
    with open(sys.argv[1]) as f:
        days, bad = convert(json.load(f), now, watch.NSE_HOLIDAYS)
    for d in sorted(days):
        print(d, {k: pnl(v) for k, v in days[d].items()})
    for b in bad:
        print("⚠️", b)
    if days and "--dry" not in sys.argv:
        print(push(days, now, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
    sys.exit(1 if bad or not days else 0)
