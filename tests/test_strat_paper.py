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
import mytrade  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import tradetron_push as tp  # noqa: E402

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


C, P = "NO20261222C25500", "NO20261222P25500"


def strad(ce, pe, **k):
    fills = sp.straddle(ce, pe, 65, 25500, (C, P), **k)
    return sp.result(fills, {C: ce, P: pe})


class TestStraddle(unittest.TestCase):
    def legs(self):
        ce, pe = flat(DAY, 61.1), flat(DAY, 52.3)
        return ce, pe

    def test_time_exit(self):
        ce, pe = self.legs()
        ramp(ce, "15:10", 40), ramp(pe, "15:10", 45)
        r = strad(ce, pe)
        f = r["fills"]
        self.assertEqual((f[0]["m"], f[-1]["m"], f[-1]["why"], f[-1]["qty"]), (560, 910, "15:10", 65))
        self.assertEqual(r["close"], round(65 * (113.4 - 85)))
        self.assertLess(r["net"], r["close"])

    def test_combined_stop_as_on_22_dec(self):
        ce, pe = self.legs()                      # sold 113.40, stop 141.75
        ramp(ce, "11:50", 6.8), ramp(pe, "11:50", 139.25)
        ramp(ce, "10:00", 40)
        ramp(ce, "11:50", 6.8)
        r = strad(ce, pe)
        f = r["fills"][-1]
        self.assertEqual((f["why"], f["m"], r["close"]), ("SL", 710, -2122))   # Tradetron: −2,122
        self.assertEqual((r["max"], r["max_at"], r["min"]), (round(65 * 21.1), "10:05", -2122))

    def test_new_rules_start_later_and_move_the_stop_to_cost(self):
        ce, pe = self.legs()
        ramp(ce, "10:00", 40)                       # 113.4 → 92.3 (−19%): stop at cost
        ramp(ce, "11:00", 61.5)                     # 113.8: over cost
        old, new = strad(ce, pe), strad(ce, pe, start=sp.START_NEW, to_cost=sp.TO_COST)
        self.assertEqual(old["fills"][-1]["why"], "15:10")
        self.assertEqual((new["fills"][0]["m"], new["fills"][-1]["m"], new["fills"][-1]["why"]), (585, 660, "cost"))

    def test_live_keeps_the_position_open(self):
        ce, pe = self.legs()
        ramp(ce, "10:00", 40)
        r = strad(ce[:idx("11:00")], pe[:idx("11:00")], live=True)
        self.assertTrue(r["open"])
        self.assertEqual((len(r["fills"]), r["close"]), (2, round(65 * 21.1)))

    def test_one_leg_doubling_is_not_a_stop(self):
        ce, pe = self.legs()
        ramp(ce, "11:00", 20), ramp(pe, "11:00", 110)      # 130 < 141.75
        self.assertEqual(strad(ce, pe)["fills"][-1]["why"], "15:10")

    def test_missing_candles_are_not_a_result(self):
        ce, pe = self.legs()
        with self.assertRaises(sp.NoData):
            strad(ce[idx("10:00"):], pe[idx("10:00"):])
        with self.assertRaises(sp.NoData):
            strad(ce[:idx("13:00")], pe[:idx("13:00")])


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
        t = sp._manage(b, idx("11:15"), "hybrid", 1, 24990, None)      # new rules: no EMA exit
        self.assertEqual(t["exits"][1][3], "15:10")

    def test_live_signal_waits_for_the_next_candle(self):
        b = self.day()
        setc(b, "10:00", 25000, 25001, 24958, 24960)
        ramp(b, "10:05", 24960)
        self.assertEqual(sp.fut_trades(history() + b[:idx("10:05")], DAY, live=True), [])
        t, = sp.fut_trades(history() + b[:idx("10:05") + 1], DAY, live=True)
        self.assertEqual((t["at"], t["exits"]), ("10:05", []))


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
        r = sp.result(sp.price_trade(t, tb, pe, 65, P), {P: pe})
        self.assertEqual((r["fills"][0]["qty"], r["close"], r["open"]), (260, 16289, False))
        self.assertLess(r["net"], r["close"])

    def test_day_limit_sells_everything_and_blocks_later_trades(self):
        a, b = flat(DAY, 100), flat(DAY, 50)
        ramp(a, "10:30", 40)                               # −60 × 260 = −15,600 at the 10:35 close
        fills = [sp.fill(600, C, 260, 100, "in", "hybrid"), sp.fill(910, C, -260, 40, "15:10", "hybrid"),
                 sp.fill(640, P, 260, 50, "in", "quiet"), sp.fill(910, P, -260, 50, "15:10", "quiet")]
        out, at = sp.cap_loss(fills, {C: a, P: b}, sp.DAY_LIMIT)
        self.assertEqual((at, len(out), out[-1]["m"], out[-1]["price"], out[-1]["qty"]), (635, 2, 635, 40, -260))
        self.assertEqual(sp.cap_loss(fills, {C: flat(DAY, 100), P: b}, 1e9), (fills, None))


class TestDay(unittest.TestCase):
    def run_day(self, names_seen=None, upto=None):
        b = flat(DAY, 25000)
        setc(b, "09:15", 25000, 25030, 24970, 25000)
        setc(b, "10:00", 25000, 25001, 24958, 24960)
        ramp(b, "10:05", 24960)

        def get(names):
            if names_seen is not None:
                names_seen.extend(names)
            return {n: flat(DAY, 100) for n in names}
        return sp.run_day(DAY, history() + b, flat(DAY, 24974), ["2026-12-22", "2026-12-29"], 65, get, upto)

    def test_contracts(self):
        seen = []
        r = self.run_day(seen)
        self.assertEqual(r["expiry"], "2026-12-22")         # the expiry day itself still trades
        self.assertIn("NO20261222P24950", seen)             # 24974 → ATM 24950
        self.assertIn("NO20261222P25150", seen)             # new rules: 200 points in the money
        self.assertEqual([len(r[k]["fills"]) for k in sp.OURS], [4, 4, 2, 2, 2])
        new, deep = (int(r[k]["fills"][0]["name"][11:]) for k in ("options_new", "options_deep"))
        self.assertEqual(abs(new - deep), 100)           # 200 and 300 points in the money
        self.assertEqual(r["straddle"]["fills"][0]["name"], "NO20261222C24950")

    def test_live_through_the_day_ends_like_the_full_replay(self):
        seen, msgs = [], []
        for t in range(560, 925, 5):
            msgs += [x for x in sp.live_lines(self.run_day(upto=t), seen) if "₹" not in x and "×" in x]
        full = self.run_day()
        self.assertEqual(len(msgs), sum(len(full[k]["fills"]) for k in sp.OURS))
        live = self.run_day(upto=925)
        self.assertEqual({k: live[k] for k in sp.OURS}, {k: full[k] for k in sp.OURS})
        self.assertEqual(sp.live_lines(live, seen), [])

    def test_live_reports_missing_prices_but_keeps_the_rest(self):
        b = flat(DAY, 25000)
        r = sp.run_day(DAY, history((25100, 24900)) + b, flat(DAY, 24974), ["2026-12-22"], 65,
                       lambda names: {}, upto=700)
        self.assertEqual(set(r["errors"]), {"straddle", "straddle_new"})
        self.assertEqual(r["options"]["fills"], [])

    def test_settle_waits_retries_and_gives_up(self):
        doc = {"pending": [DAY], "days": {}, "errors": {}}
        at = lambda d, h, m: dt.datetime(2026, 12, d, h, m, tzinfo=IST)
        self.assertEqual(sp.settle(doc, at(22, 15, 15), lambda d: 1 / 0), [])
        self.assertEqual(doc["errors"], {})

        def fail(d):
            raise sp.NoData("x")
        self.assertEqual(sp.settle(doc, at(22, 15, 45), fail), [])
        self.assertEqual(doc["pending"], [DAY])
        res = self.run_day()
        self.assertEqual(sp.settle(doc, at(23, 9, 0), lambda d: res), [DAY])
        self.assertEqual((doc["pending"], doc["errors"]), ([], {}))
        self.assertIn("24950 CE + PE sold", "\n".join(sp.lines(doc, DAY)))
        doc = {"pending": [DAY], "days": {}, "errors": {}}
        sp.settle(doc, at(29, 16, 0), fail)
        self.assertEqual(doc["pending"], [])

    def test_watch_step_live_then_one_card_with_six_results(self):
        sent, down = [], [False]
        env = {"WORKER_URL": "http://x", "WORKER_KEY": "k"}

        def fetch(state_dir, day, upto=None):
            if down[0]:
                raise sp.NoData("no candles")
            return self.run_day(upto=upto)
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, env), \
                mock.patch.object(watch, "telegram", sent.append), \
                mock.patch.object(watch, "ind_window", lambda names, a, b: {n: flat(DAY, 100) for n in names}), \
                mock.patch.object(watch, "strat_fetch", side_effect=fetch):
            step = lambda h, m, day=22: watch.strat_step(d, f"2026-12-{day}", dt.datetime(2026, 12, day, h, m, tzinfo=IST))
            step(9, 26), step(9, 31)
            self.assertEqual(len(sent), 1)
            self.assertIn("SELL 65 × 24950 CE", sent[0])
            down[0] = True
            step(10, 0), step(10, 5)
            self.assertIn("PRICES MISSING", sent[1])
            down[0] = False
            step(15, 21), step(15, 26)
            n = len(sent)
            step(15, 51), step(15, 54)                      # Tradetron not read yet
            self.assertEqual(len(sent), n + 1)
            self.assertIn("Waiting for Tradetron", sent[-1])
            f = lambda m, c, q, p: {"m": m, "name": c, "qty": q, "price": p}
            tt = {"straddle": [f(560, C, -65, 188), f(560, P, -65, 117.95), f(794, P, 65, 317.4), f(794, C, 65, 65.3)],
                  "options": []}
            watch.save(os.path.join(d, "tradetron.json"), {"days": {DAY: {"straddle": tt["straddle"]}}})
            step(15, 55)                                    # one account read, the other not yet
            self.assertEqual(len(sent), n + 1)
            watch.save(os.path.join(d, "tradetron.json"), {"days": {DAY: tt}})
            step(15, 56), step(16, 0), step(9, 26, 23)
            cards = [x for x in sent if "OPTIONS PAPER RESULT" in x]
            self.assertEqual(len(cards), 2)
            self.assertIn("-4,989", cards[1])               # Tradetron's 30 Dec straddle: −4,988.75
            self.assertIn("Total after costs</b> · 1 day", cards[1])
            self.assertNotIn("wait", cards[1])
            self.assertLess(len(cards[1]), 4000)

    def test_main_runs_only_the_options(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(watch, "telegram") as tg, \
                mock.patch.object(watch, "strat_step") as step, mock.patch.object(watch, "fire_debate") as fire, \
                mock.patch.object(watch.scan, "run") as scan, mock.patch.object(watch, "datetime") as clock:
            clock.now.return_value = dt.datetime(2026, 12, 22, 10, 0, tzinfo=IST)
            watch.save(os.path.join(d, "plan.json"), {"date": DAY, "verdict_id": "x", "plan": {"symbol": "SBIN"}})
            watch.main(d)
            self.assertEqual((step.call_count, fire.call_count, scan.call_count, tg.call_count), (1, 0, 0, 1))
            self.assertIn("Stock scans are switched off", tg.call_args[0][0])
            self.assertEqual(watch.load(os.path.join(d, "watch.json"), {})["last_run"], "10:00")
            clock.now.return_value = dt.datetime(2026, 12, 22, 10, 40, tzinfo=IST)
            watch.main(d)
            self.assertIn("Paper trade messages may be late", tg.call_args[0][0])


class TestMenu(unittest.TestCase):
    NOW = dt.datetime(2026, 12, 22, 11, 0, tzinfo=IST)

    def ask(self, doc, text, now=None):
        with tempfile.TemporaryDirectory() as d:
            watch.save(os.path.join(d, "strat_paper.json"), doc)
            return mytrade.options_reply(d, text, now or self.NOW)

    def test_every_command_answers(self):
        day = TestDay()
        res, live = day.run_day(), day.run_day(upto=660)
        tt = {"straddle": res["straddle"], "options": res["options"]}
        now = {"start": DAY, "pending": [DAY], "days": {}, "live": {"date": DAY, "at": "11:00", "seen": [],
               "errors": {}, "res": {k: live[k] for k in sp.OURS}}}
        done = {"start": DAY, "pending": [], "days": {DAY: {**res, "tradetron": tt}}, "live": now["live"]}
        empty = {"date": DAY, "at": "11:00", "seen": [], "res": {}, "errors": {"straddle": "x"}}
        for doc in ({}, now, done, {"start": DAY, "pending": [DAY], "days": {}, "live": empty}):
            for c, _ in mytrade.OPT_COMMANDS:
                r = self.ask(doc, "/" + c)
                self.assertTrue(20 < len(r) < 4000, (c, r))
                self.assertNotIn("didn't get", r)
        self.assertIn("Now", self.ask(now, "/today@sharmi_intraday_bot"))
        self.assertIn("11:00", self.ask(now, "/today"))
        self.assertIn("Close", self.ask(done, "/today"))
        self.assertIn("22/12", self.ask(done, "days"))
        self.assertIn("1 day", self.ask(done, "/total"))
        self.assertIn("could not be read", self.ask({"live": empty}, "/today"))
        self.assertIn(mytrade.SITE, self.ask({}, "/site"))
        self.assertIn("/site", self.ask({}, "/help"))
        self.assertIn("switched off", self.ask(done, "BOUGHT SBIN 100"))
        # next morning, before the first live result: yesterday's card
        self.assertIn(DAY, self.ask(done, "/today", dt.datetime(2026, 12, 23, 9, 0, tzinfo=IST)))

    def test_menu_is_sent_once_and_strangers_get_nothing(self):
        up = [{"update_id": 5, "message": {"chat": {"id": 1}, "text": "/help"}},
              {"update_id": 6, "message": {"chat": {"id": 99}, "text": "/today"}}]
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"TELEGRAM_CHAT_ID": "1", "DRY_RUN": ""}), \
                mock.patch.object(watch, "telegram") as send, mock.patch.object(mytrade, "tg", return_value=True) as tg, \
                mock.patch.object(mytrade, "get_updates", side_effect=[up, []]):
            mytrade.main(d), mytrade.main(d)
            self.assertEqual([c.kwargs["to"] for c in send.call_args_list], ["1"])
            self.assertEqual(tg.call_count, 1)
            self.assertEqual(watch.load(os.path.join(d, "mytrades.json"), {})["offset"], 7)


class TestDeep(unittest.TestCase):
    def test_days_before_it_started_stay_complete_and_totals_compare_the_same_days(self):
        res = TestDay().run_day()
        tt = {"straddle": res["straddle"], "options": res["options"]}
        new = {**res, "tradetron": tt}
        old = {k: v for k, v in new.items() if k != "options_deep"}
        self.assertTrue(sp.full(old) and sp.full(new))
        doc = {"days": {"2026-12-21": old, DAY: new}}
        self.assertNotIn("300 deep", "\n".join(sp.lines({"days": {DAY: old}}, DAY)))
        text = "\n".join(sp.lines(doc, DAY))
        self.assertIn("300 deep", text)
        self.assertIn("2 days", text)
        self.assertIn("same 1 day", text)
        self.assertIn("200 or 300 points deep", "\n".join(sp.day_lines(doc)))

    def test_gap(self):
        self.assertIsNone(sp.gap([{"price": 1}]))
        self.assertAlmostEqual(sp.gap([{"bid": 100, "ask": 102}, {"bid": 90, "ask": 91}, {}]), 1.5)


class TestTradetron(unittest.TestCase):
    def fill(self, at, name, q, p):
        return {"at": at, "instrument": "OPTIDX_NIFTY_" + name, "quantity": q, "price": p}

    def test_convert(self):
        raw = {"straddle": [self.fill("2026-12-30T07:44:14Z", "05JAN2027_PE_25400", 65, 317.39999),
                            self.fill("2026-12-30T03:50:00Z", "05JAN2027_PE_25400", -65, 117.95),
                            self.fill("2026-12-29T03:50:00Z", "29DEC2026_PE_25350", -65, 65)], "options": []}
        now = dt.datetime(2026, 12, 30, 15, 20, tzinfo=IST)
        days, bad = tp.convert(raw, now, set())
        self.assertEqual((list(days), bad, days["2026-12-30"]["options"]), (["2026-12-30"], [], []))
        self.assertEqual(days["2026-12-30"]["straddle"][0],
                         {"m": 560, "name": "NO20270105P25400", "qty": -65, "price": 117.95})
        self.assertEqual(tp.convert(raw, now.replace(hour=14), set())[0], {})      # not over yet
        raw["straddle"].pop(0)
        days, bad = tp.convert(raw, now, set())
        self.assertNotIn("straddle", days["2026-12-30"])
        self.assertEqual(len(bad), 1)
        with self.assertRaises(SystemExit):
            tp.convert({"straddle": [self.fill("2026-12-30T07:44:14Z", "05JAN2027_PE_25400", 64, 1)]}, now, set())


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
