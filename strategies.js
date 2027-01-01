/* The strategies on the site, in the order they are shown.
   `key` is the name used in state/strat_paper.json. `key` + "_new" is its "New rules" version, `key` + "_deep" its "300 deep" version.
   A strategy found in the log but missing here still appears, under these, with its key as name:
   add an entry to give it a proper name and rules. */
const STRATEGIES = [
  {
    key: "straddle",
    name: "Nifty Short Straddle 09:20",
    size: "1 lot",
    about: "Sells the at-the-money weekly CE and PE together. It earns if Nifty stays near the strike and loses if Nifty moves far either way.",
    noTrade: "No entry yet. The copy enters at 09:20 and the new rules at 09:45.",
    stopAt: 1.25,            // exit when both premiums together reach 1.25 × what was collected
    rules: {
      base: ["Sell 1 CE and 1 PE nearest to the Nifty price at 09:20.", "Buy both back when the two together cost 25% more than collected.", "Otherwise exit at 15:10."],
      new: ["Same trade, but it starts at 09:45.", "Once the premium has fallen 15%, the stop moves to cost."],
    },
  },
  {
    key: "options",
    name: "Options merged: Hybrid + Quiet-Day",
    size: "4 lots",
    starts: { deep: "2027-01-04" },      // shown until the version has its first result
    about: "Buys a weekly CE or PE only when the Nifty future gives a trend-pullback or quiet-day breakout signal.",
    noTrade: "No signal, so no order.",
    rules: {
      base: ["Hybrid: EMA 9/21 and VWAP pullback with the 15-minute trend, 09:45 to 14:00.", "Quiet-Day: opening-range breakout after a narrow or inside day, 09:35 to 12:00.", "At most one trade of each a day, everything out at 15:10."],
      new: ["Same signals, with a strike 200 points in the money.", "No EMA 21 exit on the second half of Hybrid.", "Everything is sold once the day is down ₹15,000."],
      deep: ["The new rules, with a strike 300 points in the money instead of 200.", "A deeper option loses less to time, but may have a wider buy-sell gap. This test measures both."],
    },
  },
];
const SOURCE = "https://raw.githubusercontent.com/sharm9790-blip/intraday-agents/claude/intraday-state/state/";
