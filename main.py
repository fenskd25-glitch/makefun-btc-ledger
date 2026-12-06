"""Integer EMA trend follower with a causal BTC ledger and drawdown brake."""

import json
import sys
from collections import deque


ASSETS = ("ETH", "SOL", "RAY")
STEP_MS = 900000
EMA_SCALE = 1000000
UNIT = 10 ** 12
FIELDS = {"asset", "t", "open", "high", "low", "close", "volume"}
HOLD = {"action": "hold"}


def reject_number(text):
    raise ValueError("non-integer JSON number")


def parse_candle(raw):
    row = json.loads(raw, parse_float=reject_number, parse_constant=reject_number)
    if not isinstance(row, dict) or set(row) != FIELDS:
        raise ValueError("candle fields")
    if not isinstance(row["asset"], str) or row["asset"] not in ASSETS:
        raise ValueError("asset")
    if type(row["t"]) is not int or not 0 <= row["t"] <= 9007199254740991:
        raise ValueError("timestamp")
    if row["volume"] != "0":
        raise ValueError("volume")
    result = {"asset": row["asset"], "t": row["t"]}
    for key in ("open", "high", "low", "close"):
        text = row[key]
        if (not isinstance(text, str) or not 1 <= len(text) <= 20
                or any(ch < "0" or ch > "9" for ch in text)
                or (len(text) > 1 and text[0] == "0")):
            raise ValueError("integer price")
        price = int(text)
        if price <= 0:
            raise ValueError("positive market price")
        result[key] = price
    return result


class Trend:
    def __init__(self):
        self.closes = deque(maxlen=32)
        self.fast = None
        self.slow = None

    def update(self, close):
        scaled = close * EMA_SCALE
        was_below = self.fast is not None and self.fast <= self.slow
        self.closes.append(close)
        if self.fast is None:
            self.fast = self.slow = scaled
        else:
            self.fast = (7 * self.fast + 2 * scaled) // 9
            self.slow = (31 * self.slow + 2 * scaled) // 33
        return was_below and self.fast > self.slow


class Portfolio:
    """Resolve prior-step fills as their opens become observable, in asset order.

    Until every such fill is known, equity is incomplete and no new order is
    sized. This is required by the one-candle-in, one-answer-out protocol.
    """

    def __init__(self):
        self.btc = UNIT
        self.qty = {asset: 0 for asset in ASSETS}
        self.latest = {}
        self.pending = []
        self.due = []
        self.t = None
        self.peak = UNIT
        self.paused = False
        self.trades = 0
        self.curve = [UNIT]

    def equity(self):
        return self.btc + sum(quantity * self.latest[asset] // UNIT
                              for asset, quantity in self.qty.items() if quantity)

    def close_step(self):
        # Any prior-step order still due had no candle at this step.
        self.due = []
        if self.t is not None:
            self.curve.append(self.equity())

    def observe(self, row):
        t, asset = row["t"], row["asset"]
        if t != self.t:
            self.close_step()
            self.due = [order for order in self.pending if order[3] + STEP_MS == t]
            self.pending = []
            self.t = t
        rank = ASSETS.index(asset)
        unresolved = []
        for order_asset, action, amount, decided in self.due:
            order_rank = ASSETS.index(order_asset)
            if order_rank > rank:
                unresolved.append((order_asset, action, amount, decided))
            elif order_asset == asset:
                if action == "buy":
                    quantity = (amount * 9970 // 10000) * UNIT // row["open"]
                    if quantity == 0:
                        continue
                    self.btc -= amount
                    self.qty[asset] += quantity
                else:
                    self.btc += (amount * row["open"] // UNIT) * 9970 // 10000
                    self.qty[asset] -= amount
                self.trades += 1
            # A lower-ranked asset was skipped: its order is rejected.
        self.due = unresolved
        self.latest[asset] = row["close"]

    def update_brake(self, crossed):
        equity = self.equity()
        self.peak = max(self.peak, equity)
        if equity * 100 < self.peak * 92:
            self.paused = True
        if self.paused and (equity * 100 >= self.peak * 97 or crossed):
            self.paused = False

    def submit(self, row, action, pct):
        asset = row["asset"]
        want = self.equity() * pct // 100
        if action == "buy":
            reserved = sum(order[2] for order in self.pending if order[1] == "buy")
            if want > self.btc - reserved:
                return False
            amount = want
        else:
            selling = sum(order[2] for order in self.pending
                          if order[0] == asset and order[1] == "sell")
            left = self.qty[asset] - selling
            if left <= 0:
                return False
            amount = min(left, want * UNIT // self.latest[asset])
            if amount == 0:
                return False
        self.pending.append((asset, action, amount, row["t"]))
        return True

    def finish(self):
        self.close_step()
        # Orders from the final step do not fill; liquidation is not a trade.
        self.pending = []
        for asset, quantity in self.qty.items():
            if quantity:
                self.btc += (quantity * self.latest[asset] // UNIT) * 9970 // 10000
                self.qty[asset] = 0
        self.curve.append(self.btc)
        return self.btc


class Bot:
    def __init__(self):
        self.trends = {asset: Trend() for asset in ASSETS}
        self.book = Portfolio()

    def decide(self, row):
        self.book.observe(row)
        trend = self.trends[row["asset"]]
        crossed = trend.update(row["close"])
        if self.book.due:
            if crossed:
                self.book.paused = False
            return HOLD
        self.book.update_brake(crossed)
        if len(trend.closes) < 32:
            return HOLD
        held = self.book.qty[row["asset"]] > 0
        if (not held and not self.book.paused and trend.fast > trend.slow
                and row["close"] * EMA_SCALE > trend.slow):
            action, pct = "buy", 30
        elif held and trend.fast < trend.slow:
            action, pct = "sell", 100
        else:
            return HOLD
        if self.book.submit(row, action, pct):
            return {"action": action, "pct": pct}
        return HOLD


def main():
    bot = Bot()
    for raw in sys.stdin.buffer:
        try:
            decision = bot.decide(parse_candle(raw))
        except Exception:
            decision = HOLD
        print(json.dumps(decision, separators=(",", ":")), flush=True)
    bot.book.finish()


if __name__ == "__main__":
    main()
