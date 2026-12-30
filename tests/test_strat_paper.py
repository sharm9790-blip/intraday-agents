"""Offline tests for the Tradetron option strategies in our paper account."""
import datetime as dt
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "watcher"))
import nse_ids  # noqa: E402
import strat_paper as sp  # noqa: E402
import watch  # noqa: E402

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
DAY = "2026-12-22"


def flat(day, px, hi=None, lo=None, v=1000):
    """A full session of 75 candles at px; the first candle spans lo..hi."""
    t0 = dt.datetime.fromisoformat(day + "T09:15:00").replace(tzinfo=IST)
    out = [[t0 + dt.timedelta(minutes=5 * i), px, px + 1, px - 1, px, v] for i in range(75)]
    out[0][2], out[0][3] = hi or px + 1, lo or px - 1
    return out


def idx(hm):
    h, m = map(int, hm.split(":"))
    return (h * 60 + m - 555) // 5


def setc(bars, hm, o, h, l, c):
    bars[idx(hm)][1:5] = [o, h, l, c]


def ramp(bars, frm, px):
    for b in bars[idx(frm):]:
        b[1:5] = [px, px + 1, px - 1, px]


class TestStraddle(unittest.TestCase):
    def legs(self):
        ce, pe = flat(DAY, 61.1), flat(DAY, 52.3)
        return ce, pe

    def test_time_exit(self):
        ce, pe = self.legs()
        ramp(ce, "15:10", 40), ramp(pe, "15:10", 45)
        r = sp.straddle(ce, pe, 65, 25500)
        self.assertEqual((r["at"], r["out"], r["why"], r["qty"]), ("09:20", "15:10", "15:10", 65))
        self.assertEqual(r["gross"], round(65 * (113.4 - 85)))
        self.assertLess(r["pnl"], r["gross"])

    def test_combined_stop_as_on_22_dec(self):
        ce, pe = self.legs()                      # sold 113.40, stop 141.75
        ramp(ce, "11:50", 6.8), ramp(pe, "11:50", 139.25)
        r = sp.straddle(ce, pe, 65, 25500)
        self.assertEqual((r["why"], r["out"], r["gross"]), ("SL", "11:50", -2122))   # Tradetron: −2,122

    def test_one_leg_doubling_is_not_a_stop(self):
        ce, pe = self.legs()
        ramp(ce, "11:00", 20), ramp(pe, "11:00", 110)      # 130 < 141.75
        self.assertEqual(sp.straddle(ce, pe, 65, 25500)["why"], "15:10")

    def test_missing_candles_are_not_a_result(self):
        ce, pe = self.legs()
        with self.assertRaises(sp.NoData):
            sp.straddle(ce[idx("10:00"):], pe[idx("10:00"):], 65, 25500)
        with self.assertRaises(sp.NoData):
            sp.straddle(ce[:idx("13:00")], pe[:idx("13:00")], 65, 25500)


def history(last=(25010, 24990)):
    """8 earlier sessions around 25000, 100 points wide, the last one `last` (high, low)."""
    out, days = [], ["2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15", "2026-12-16",
                     "2026-12-17", "2026-12-18", "2026-12-21"]
    for d in days:
        h, l = last if d == days[-1] else (25050, 24950)
        out += flat(d, 25000, h, l)
    return out


class TestFuture(unittest.TestCase):
    def day(self):
        b = flat(DAY, 25000)
        setc(b, "09:15", 25000, 25030, 24970, 25000)      # opening range 24970–25030
        return b

    def test_quiet_short_hits_target(self):
        b = self.day()
        setc(b, "10:00", 25000, 25001, 24958, 24960)      # closes below the range at 10:05
        ramp(b, "10:05", 24960)                           # entry 24960, SL 25030 → 2R = 24820
        setc(b, "11:00", 24950, 24955, 24800, 24810)
        t, = [x for x in sp.fut_trades(history() + b, DAY) if x["kind"] == "quiet"]
        self.assertEqual((t["side"], t["at"], t["entry"], t["stop"], t["setup"]), (-1, "10:05", 24960, 25030, "NR7"))
        self.assertEqual(t["exits"], [(idx("11:00"), 1.0, 24820, "T2")])

    def test_no_quiet_trade_after_a_wide_day(self):
        b = self.day()
        setc(b, "10:00", 25000, 25001, 24958, 24960)
        self.assertEqual([x for x in sp.fut_trades(history((25100, 24900)) + b, DAY) if x["kind"] == "quiet"], [])

    def test_needs_seven_days_and_a_full_day(self):
        with self.assertRaises(sp.NoData):
            sp.fut_trades(history()[75 * 3:] + self.day(), DAY)
        with self.assertRaises(sp.NoData):
            sp.fut_trades(history() + self.day()[:40], DAY)

    def test_hybrid_half_then_cost_and_stop_first(self):
        e21 = [25100] * 75                                 # EMA far above: no EMA exit for a short
        b = flat(DAY, 25000)
        setc(b, "11:20", 25000, 25001, 24980, 24985)       # 1.5R of 10 = 24985 touched
        ramp(b, "11:25", 24990)
        setc(b, "12:00", 24990, 25002, 24989, 25001)       # back to the entry level
        t = sp._manage(b, idx("11:15"), "hybrid", -1, 25010, e21)
        self.assertEqual([(x[1], x[2], x[3]) for x in t["exits"]], [(0.5, 24985, "T1"), (0.5, 25000, "cost")])
        setc(b, "11:20", 25000, 25012, 24980, 24985)       # stop and target in one candle → stop
        t = sp._manage(b, idx("11:15"), "hybrid", -1, 25010, e21)
        self.assertEqual(t["exits"], [(idx("11:20"), 1.0, 25010, "SL")])

    def test_hybrid_ema_exit_at_next_open(self):
        b = flat(DAY, 25000)
        setc(b, "11:20", 25000, 25016, 24999, 25015)
        ramp(b, "11:25", 25014)
        e21 = [24900] * 75
        e21[idx("11:30")] = 25020
        t = sp._manage(b, idx("11:15"), "hybrid", 1, 24990, e21)
        self.assertEqual(t["exits"][1], (idx("11:35"), 0.5, None, "EMA21"))


class TestPricing(unittest.TestCase):
    def test_price_inside_the_candle(self):
        f = [None, 25000, 25010, 24960, 24965]
        o = [None, 100, 125, 95, 122]                      # PE: delta 30/50 = 0.6
        self.assertEqual(sp.option_price(f, o, 24970, "PE"), 118.0)
        self.assertEqual(sp.option_price(f, o, None, "PE"), 100)
        self.assertLessEqual(sp.option_price(f, o, 24900, "PE"), 125)

    def test_tradetron_numbers_of_22_dec(self):
        """Tradetron: 260 PE at 39.75, 130 out at 122.60, 130 at 82.20 → +16,289 before costs."""
        tb, pe = flat(DAY, 25400), flat(DAY, 39.75)
        setc(pe, "12:35", 122.6, 122.6, 122.6, 122.6), setc(pe, "13:30", 82.2, 82.2, 82.2, 82.2)
        t = {"kind": "hybrid", "side": -1, "i": idx("11:20"), "at": "11:20", "entry": 25400, "stop": 25440,
             "exits": [(idx("12:35"), 0.5, None, "T1"), (idx("13:30"), 0.5, None, "EMA21")]}
        r = sp.price_trade(t, tb, pe, 65, 25400)
        self.assertEqual((r["qty"], r["gross"]), (260, 16289))
        self.assertLess(r["pnl"], r["gross"])


class TestDay(unittest.TestCase):
    def run_day(self, names_seen=None):
        b = flat(DAY, 25000)
        setc(b, "09:15", 25000, 25030, 24970, 25000)
        setc(b, "10:00", 25000, 25001, 24958, 24960)
        ramp(b, "10:05", 24960)

        def get(names):
            if names_seen is not None:
                names_seen.extend(names)
            return {n: flat(DAY, 100) for n in names}
        return sp.run_day(DAY, history() + b, flat(DAY, 24974), ["2026-12-22", "2026-12-29"], 65, get)

    def test_contracts(self):
        seen = []
        r = self.run_day(seen)
        self.assertEqual(r["expiry"], "2026-12-22")         # the expiry day itself still trades
        self.assertIn("NO20261222P24950", seen)             # 24974 → ATM 24950
        self.assertEqual(r["straddle"][0]["strike"], 24950)
        self.assertEqual(len(r["options"]), 1)

    def test_settle_waits_retries_and_gives_up(self):
        doc = {"pending": [DAY], "days": {}, "errors": {}}
        at = lambda d, h, m: dt.datetime(2026, 12, d, h, m, tzinfo=IST)
        self.assertEqual(sp.settle(doc, at(22, 15, 30), lambda d: 1 / 0), [])
        self.assertEqual(doc["errors"], {})

        def fail(d):
            raise sp.NoData("x")
        self.assertEqual(sp.settle(doc, at(22, 15, 45), fail), [])
        self.assertEqual(doc["pending"], [DAY])
        res = self.run_day()
        self.assertEqual(sp.settle(doc, at(23, 9, 0), lambda d: res), [DAY])
        self.assertEqual((doc["pending"], doc["errors"]), ([], {}))
        self.assertIn("Straddle 24950", "\n".join(sp.lines(doc, DAY)))
        doc = {"pending": [DAY], "days": {}, "errors": {}}
        sp.settle(doc, at(29, 16, 0), fail)
        self.assertEqual(doc["pending"], [])
        self.assertIn("not counted", "\n".join(sp.lines({**doc, "days": {"2026-12-23": res}}, "2026-12-23")))

    def test_watch_step_once_a_day_and_isolated(self):
        res, sent = self.run_day(), []
        env = {"WORKER_URL": "http://x", "WORKER_KEY": "k"}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, env), \
                mock.patch.object(watch, "telegram", sent.append), \
                mock.patch.object(watch, "strat_fetch", side_effect=[RuntimeError("down"), res]) as f:
            step = lambda h, m: watch.strat_step(d, DAY, dt.datetime(2026, 12, 22, h, m, tzinfo=IST))
            step(10, 0)
            self.assertEqual(f.call_count, 0)
            step(15, 45), step(15, 50)                      # fails, then waits for the next half hour
            self.assertEqual((f.call_count, sent), (1, []))
            step(16, 0), step(16, 5), step(16, 30)
            self.assertEqual((f.call_count, len(sent)), (2, 1))
            self.assertLess(len(sent[0]), 4000)


class TestIds(unittest.TestCase):
    def test_build_and_keep_last_week(self):
        eq = [f"NSE,E,{10000 + i},EQUITY,0,S{i},,,,,,,,,EQ" for i in range(1000)]
        eq += ["NSE,E,2885,EQUITY,0,RELIANCE,,,,,,,,,EQ", "NSE,E,3045,EQUITY,0,SBIN,,,,,,,,,EQ"]
        o = [f"NSE,D,{i},OPTIDX,0,{u}-X-25400-{cp},65.0,n,{e} 14:30:00,25400.00000,{cp},5,W,OP,,"
             for i, (u, e, cp) in enumerate([("NIFTY", "2027-01-05", "CE"), ("NIFTY", "2027-01-05", "PE"),
                                             ("BANKNIFTY", "2027-01-05", "CE"), ("NIFTY", "2027-01-12", "CE"),
                                             ("NIFTY", "2027-01-19", "CE"), ("NIFTY", "2027-01-25", "CE")], 1)]
        body = mock.MagicMock()
        body.__enter__.return_value.read.return_value = "\n".join(eq + o).encode()
        store = {os.path.join("s", "nse_ids.json"): {"built": "2026-12-20T00:00:00+00:00", "ids": {
            "NO20261229C25300": "NFO_9"}, "opt_expiries": ["2026-12-29"], "fut_expiry": "2026-12-29"}}
        with mock.patch.object(nse_ids.urllib.request, "urlopen", return_value=body):
            nse_ids.refresh("s", store.__setitem__, lambda p, d: store.get(p, d),
                            dt.datetime(2026, 12, 30, 4, tzinfo=dt.timezone.utc))
        doc = store[os.path.join("s", "nse_ids.json")]
        self.assertEqual(doc["ids"]["NO20270105P25400"], "NFO_2")
        self.assertEqual(doc["ids"]["NO20270105C25400"], "NFO_1")      # not BANKNIFTY's
        self.assertEqual(doc["ids"]["NO20261229C25300"], "NFO_9")
        self.assertEqual(doc["opt_expiries"], ["2026-12-29", "2027-01-05", "2027-01-12", "2027-01-19"])
        self.assertEqual(doc["opt_lot"], 65)
        self.assertTrue(all(len(k) <= 20 for k in doc["ids"]))


if __name__ == "__main__":
    unittest.main()
