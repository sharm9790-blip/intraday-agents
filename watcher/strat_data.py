"""Download 5-min candles for a replay check of strat_paper.py (GitHub Actions, strat-data.yml).

    python3 watcher/strat_data.py out.json NAME[,NAME…]:FROM:TO [more groups…]

Names are keys of state/nse_ids.json; FROM..TO is at most 7 days. Read-only market data."""
import json
import sys
import time

import watch


def main(path, groups):
    out, bad = {}, 0
    for g in groups:
        names, a, b = g.split(":")
        names = names.split(",")
        for i in range(0, len(names), 20):
            part = names[i:i + 20]
            for k in range(3):
                try:
                    got = watch.ind_window(part, a, b)
                    break
                except Exception as e:
                    print("retry", k, e)
                    got = {}
                    time.sleep(4 * (k + 1))
            for n in part:
                rows = got.get(n) or []
                bad += not rows
                out.setdefault(n, {}).update({int(r[0].timestamp()): list(r[1:]) for r in rows})
            print(a, b, {n: len(got.get(n) or []) for n in part})
            time.sleep(1)
    with open(path, "w") as f:
        json.dump({n: [[t, *r] for t, r in sorted(v.items())] for n, v in out.items()}, f)
    print("empty:", bad)
    try:       # does INDmoney serve these options at all? One live option chain, read-only.
        import ind
        c = ind._worker("chain=NIFTY&expiry=&strikes=3")
        print("NIFTY chain:", c.get("error") or c["chain"]["expiry"], json.dumps((c.get("chain") or {}).get("strikes"))[:1500])
    except Exception as e:
        print("chain failed", repr(e))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
