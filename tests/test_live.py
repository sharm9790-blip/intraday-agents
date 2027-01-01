"""Offline tests for the live paper engine (watcher/live.py)."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(__file__)
sys.path[:0] = [HERE, os.path.join(HERE, "..", "watcher")]
import live  # noqa: E402
import strat_paper as sp  # noqa: E402
import watch  # noqa: E402
import mytrade  # noqa: E402
from test_strat_paper import DAY, IST, flat, history, idx, ramp, setc  # noqa: E402

FUT = live.FUT


def at(s, day=22):
    h, m, sec = (int(x) for x in (s + ":0").split(":")[:3])
    return dt.datetime(2026, 12, day, h, m, sec, tzinfo=IST)


class Sim:
    """A market whose prices are set by the test."""

    def __init__(self, bars=None):
        self.spot, self.fut, self.opt, self.default = 24974, 25000, {}, 100
        self.bars = bars or flat(DAY, 25000)
        self.e = live.Engine(live.Engine.new(DAY, "2026-12-29", 65), self.chain, self.candles)

    def price(self, n):
        return self.opt.get(n, self.default)

    def chain(self):
        ks = range(24000, 26000, 50)
        return self.spot, {k: tuple(self.price(sp.opt_name("2026-12-29", k, c)) for c in ("CE", "PE")) for k in ks}

    def candles(self, minute):
        return history() + [b for b in self.bars if sp._m(b) + 5 <= minute]

    def go(self, a, b, step=20):
        t = at(a)
        while t <= at(b):
            self.e.tick(t, {n: self.fut if n == FUT else self.price(n) for n in self.e.names()})
            t += dt.timedelta(seconds=step)
        return live.results(self.e.st)


CE, PE = "NO20261229C24950", "NO20261229P24950"


class TestStraddle(unittest.TestCase):
    def test_stop_acts_on_the_live_price(self):
        s = Sim()
        r = s.go("09:15", "09:20:20")
        self.assertEqual([(f["name"], f["qty"], f["t"]) for f in r["straddle"]["fills"]],
                         [(CE, -65, "09:20:00"), (PE, -65, "09:20:00")])
        s.opt[PE] = 80
        s.go("09:20:40", "10:00")
        s.opt[PE] = 149
        s.go("10:00:20", "10:13:40")
        s.opt[PE] = 151                                  # 251 ≥ 250: out at the next look
        r = s.go("10:14", "10:20")["straddle"]
        self.assertEqual((r["fills"][-1]["t"], r["fills"][-1]["why"], r["close"]), ("10:14:00", "SL", -51 * 65))
        self.assertEqual((r["max"], r["min"], r["open"]), (20 * 65, -51 * 65, False))

    def test_new_rules_go_to_cost(self):
        s = Sim()
        s.go("09:15", "09:50")
        s.opt[PE] = 69                                   # −15.5%
        s.go("09:50:20", "09:51")
        s.opt[PE] = 100.5
        r = s.go("09:51:20", "09:52")
        self.assertEqual((r["straddle_new"]["fills"][-1]["why"], r["straddle"]["open"]), ("cost", True))
        r = s.go("09:52:20", "15:11")
        self.assertEqual(r["straddle"]["fills"][-1]["t"], "15:10:00")
        self.assertTrue(s.e.st["done"])
        self.assertEqual(set(live.results(s.e.st, final=True)), set(sp.OURS))

    def test_late_start_and_price_gap_are_not_trusted(self):
        s = Sim()
        s.go("09:30", "09:46")
        self.assertEqual(set(s.e.st["bad"]), {"straddle"})
        s.go("09:50", "09:51")                           # 4 minutes without a look
        self.assertIn("straddle_new", s.e.st["bad"])
        self.assertEqual(live.results(s.e.st, final=True), {})


class TestOptions(unittest.TestCase):
    def quiet(self):
        b = flat(DAY, 25000)
        setc(b, "09:15", 25000, 25030, 24970, 25000)
        setc(b, "10:00", 25000, 25001, 24958, 24960)     # breakout down, closes 10:05
        return Sim(b)

    def test_signal_is_bought_seconds_after_the_candle(self):
        s = self.quiet()
        s.go("09:15", "10:04:40", 5)
        s.fut = 24960
        r = s.go("10:04:45", "10:06", 5)
        f = r["options"]["fills"][0]
        self.assertEqual((f["name"], f["qty"], f["t"]), (PE, 260, "10:05:05"))
        self.assertEqual(r["options_new"]["fills"][0]["name"], "NO20261229P25150")
        s.fut, s.opt[PE] = 24819, 190                    # 2R = 24820
        r = s.go("10:06:05", "10:07", 5)
        self.assertEqual((r["options"]["fills"][-1]["why"], r["options"]["close"]), ("T2", 90 * 260))
        self.assertEqual(len(r["options"]["fills"]), 2)

    def test_300_deep_and_its_real_gap(self):
        s, n = self.quiet(), "NO20261229P25250"
        s.go("09:15", "10:04:40", 5)
        s.fut = 24960
        r = s.go("10:04:45", "10:05:05", 5)
        self.assertEqual((r["options_deep"]["fills"][0]["name"], r["options_deep"]["fills"][0]["qty"]), (n, 260))
        s.e.spreads(at("10:05:05"), {})                          # not quoted yet
        s.e.spreads(at("10:05:08"), {n: {"ltp": 100, "bid": 98.5, "ask": 101}})
        s.e.spreads(at("10:05:11"), {n: {"ltp": 100, "bid": 90, "ask": 110}})      # kept as first seen
        f = live.results(s.e.st)["options_deep"]["fills"][0]
        self.assertEqual((f["price"], f["bid"], f["ask"]), (100, 98.5, 101))
        self.assertEqual(sp.gap([f]), 2.5)
        s.opt[n] = 42
        r = s.go("10:05:15", "10:07", 5)["options_deep"]
        self.assertEqual(r["fills"][-1]["why"], "day limit")
        s.e.spreads(at("11:00"), {n: {"bid": 1, "ask": 2}})      # far too late: not noted
        self.assertNotIn("bid", r["fills"][-1])

    def test_day_limit_at_once(self):
        s = self.quiet()
        s.go("09:15", "10:04:40", 5)
        s.fut = 24960
        s.go("10:04:45", "10:06", 5)
        s.opt["NO20261229P25150"] = 42                   # −58 × 260 = −15,080
        r = s.go("10:06:05", "10:07", 5)
        self.assertEqual((r["options_new"]["fills"][-1]["why"], r["options_new"]["fills"][-1]["t"]), ("day limit", "10:06:05"))
        self.assertEqual(r["options_new"]["limit_at"], "10:06")
        self.assertTrue(r["options"]["open"])

    def test_hybrid_half_then_ema_exit_only_in_the_copy(self):
        s = Sim()
        s.go("09:15", "10:58", 20)
        for k, n in (("options", PE), ("options_new", "NO20261229P25150")):
            s.e.st["pos"][k] = {"open": [{"kind": "hybrid", "side": -1, "name": n, "left": 260, "m": 655, "entry": 25000,
                                          "stop": 25010, "r": 10, "half": False, "tgt": 24985}]}
            s.e.trade(k, at("10:58:10"), n, 260, 100, "in", "hybrid")
        s.fut = 24984
        r = s.go("10:58:20", "10:59", 20)
        self.assertEqual([(f["qty"], f["why"]) for f in r["options"]["fills"]], [(260, "in"), (-130, "T1")])
        ramp(s.bars, "10:55", 25000.5)                   # closes above EMA 21
        r = s.go("10:59:20", "11:01", 20)
        self.assertEqual(r["options"]["fills"][-1]["why"], "EMA21")
        self.assertTrue(r["options_new"]["open"])
        s.fut = 25000
        self.assertEqual(s.go("11:01:20", "11:02")["options_new"]["fills"][-1]["why"], "cost")

    def test_same_trades_as_the_candle_replay(self):
        s = self.quiet()
        ramp(s.bars, "10:05", 24960)
        s.go("09:15", "10:04:40", 5)
        s.fut = 24960
        r = s.go("10:04:45", "15:11", 5)
        rep = sp.run_day(DAY, history() + s.bars, flat(DAY, 24974), ["2026-12-29"], 65,
                         lambda names: {n: flat(DAY, 100) for n in names})
        for k in sp.OURS:
            self.assertEqual([(f["name"], f["qty"], f["m"], f["why"]) for f in r[k]["fills"]],
                             [(f["name"], f["qty"], f["m"], f["why"]) for f in rep[k]["fills"]], k)

    def test_missed_signal_time(self):
        s = self.quiet()
        s.go("09:15", "09:50")
        s.go("10:01", "10:02")
        self.assertIn("options", s.e.st["bad"])
        s = self.quiet()
        s.go("14:45", "14:46")                           # started after all signal times
        self.assertEqual(set(s.e.st["bad"]), set(sp.OURS))
        s = Sim()        # a day without a signal
        s.go("09:15", "14:01")
        s.go("14:20", "14:21")                           # nothing left to miss
        self.assertNotIn("options_new", s.e.st["bad"])


class TestJoin(unittest.TestCase):
    def test_live_result_wins_and_gaps_use_the_replay(self):
        s = Sim()
        s.go("09:30", "15:11")                           # straddle started late, the rest is fine
        with tempfile.TemporaryDirectory() as d:
            watch.save(os.path.join(d, "live.json"), s.e.st)
            rep = {k: {"close": 1, "fills": []} for k in sp.OURS}
            with mock.patch.object(watch, "strat_fetch", return_value={**rep, "errors": {}}):
                r = watch.strat_day(d, DAY)
            self.assertEqual(r["straddle"]["close"], 1)
            self.assertTrue(r["straddle_new"]["live"] and r["options"]["close"] == 0)
            self.assertEqual(watch.live_results(d, "2026-12-23"), ({}, False))
            s.e.st["done"] = False
            watch.save(os.path.join(d, "live.json"), s.e.st)
            self.assertEqual(watch.live_results(d, DAY, at("15:30")), ({}, False))     # stopped looking
            self.assertEqual(live.results(s.e.st, final=True), {})

    def test_today_uses_the_price_of_this_moment(self):
        s = Sim()
        s.go("09:15", "11:00")
        json.dumps(s.e.st)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(
                live.ind, "quotes", lambda names: {n: {"ltp": 90} for n in names}):
            watch.save(os.path.join(d, "live.json"), s.e.st)
            watch.save(os.path.join(d, "strat_paper.json"), {"days": {}, "live": {"date": DAY, "at": "10:55", "res": {}}})
            r = mytrade.options_reply(d, "/today", at("11:00:30"))
        self.assertIn("11:00:30", r)
        self.assertIn("+1,300", r)

    def test_job_sends_once_and_finishes(self):
        s, sent, clock = Sim(), [], [at("15:09:50")]

        class Clock(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]
        s.go("09:15", "15:09:40")
        n = len(s.e.st["seen"])
        sp.live_lines(live.results(s.e.st), s.e.st["seen"])
        self.assertGreater(len(s.e.st["seen"]), n)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(live, "datetime", Clock), \
                mock.patch.object(live.time, "sleep", lambda x: clock.__setitem__(0, clock[0] + dt.timedelta(seconds=3))), \
                mock.patch.object(live.ind, "quotes", lambda names: {n: {"ltp": 25000 if n == FUT else 99} for n in names}), \
                mock.patch.object(live.w, "ind_window", return_value={}), mock.patch.object(live.w, "telegram", sent.append):
            p = os.path.join(d, "live.json")
            live.write(p, s.e.st)
            watch.save(os.path.join(d, "ids.json"), {"opt_expiries": ["2026-12-29"]})
            live.main(p, os.path.join(d, "ids.json"), os.path.join(d, "flag"))
            self.assertTrue(os.path.exists(os.path.join(d, "flag")))
            self.assertTrue(watch.load(p, {})["done"])
        self.assertEqual(len(sent), 1)
        self.assertIn("15:10:0", sent[0])

    def test_handover_message(self):
        s = Sim()
        s.go("09:15", "14:28")
        before, sent, clock = s.e.st["look_s"], [], [at("14:28:02")]

        class Clock(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0]
        text = live.handover_card(s.e.st, before, clock[0])
        self.assertIn("2 seconds", text)
        self.assertIn("24950 CE + 24950 PE", text)
        self.assertIn("longer than planned", live.handover_card(s.e.st, before - 60, clock[0]))
        self.assertIn("No open paper trades", live.handover_card(Sim().e.st, None, clock[0]))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(live, "datetime", Clock), \
                mock.patch.object(live.time, "sleep", lambda x: clock.__setitem__(0, clock[0] + dt.timedelta(seconds=3))), \
                mock.patch.object(live.ind, "quotes", lambda names: {n: {"ltp": 25000 if n == FUT else 100} for n in names}), \
                mock.patch.object(live.w, "ind_window", return_value={}), mock.patch.object(live.w, "telegram", sent.append):
            p, go = os.path.join(d, "live.json"), os.path.join(d, "go")
            live.write(p, s.e.st)
            watch.save(os.path.join(d, "ids.json"), {"opt_expiries": ["2026-12-29"]})
            open(go, "w").close()
            live.main(p, os.path.join(d, "ids.json"), os.path.join(d, "flag"), go)
        self.assertEqual(sum("HANDOVER DONE" in x for x in sent), 1)
        self.assertIn("HANDOVER DONE · 14:28:02", sent[0])


if __name__ == "__main__":
    unittest.main()
