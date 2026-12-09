# Integer EMA trend following

Each asset has independent EMA(20) and EMA(80) state. The first close seeds
both averages. A close is scaled by 1,000,000; subsequent updates are
`(19 * fast + 2 * close_scaled) // 21` and
`(79 * slow + 2 * close_scaled) // 81`. The bot answers hold until the asset
has at least 80 candle observations. Missing candles are not synthesized.

With no quantity held and the brake released, the bot requests buy with
pct 20 (20% of total equity) only on a fresh crossover: fast was below or
equal to slow before this candle's update and is now above slow, and the
current close is above slow. With a positive quantity and fast below slow,
it requests sell with pct 100. Otherwise it answers hold. This version's
EMA periods and entry size were chosen by comparison on the practice
window; performance there does not predict the final window's result.

The internal BTC ledger starts at 1,000,000,000,000 pBTC. It reserves pending
buy spends, sizes orders from total equity at the decision, applies each
integer floor and the 0.3% fee, and updates positions only after a real fill.
An order needs a candle exactly 900,000 ms after its decision. A missing
next-step candle cancels it; a later candle cannot fill it. A zero-quantity
fill consumes no BTC. Sell sizing clips to the available position. Orders
at end of input are discarded and remaining quantities are liquidated at
their latest closes, with fees, without producing an extra output line.

The protocol reveals opens one asset at a time, although the official ledger
fills all preceding orders before the first input line of a step. The bot
therefore reconciles fills in their original order as opens arrive. Until
all preceding orders are resolved or known to have missed their candle, it
answers hold rather than sizing a new order from incomplete equity. Once
resolved, its balances and decision-time equity match the scoring ledger.

At each fully reconciled input line, the bot updates its equity peak. Equity
strictly below 92% of that peak pauses new buys. Equity at or above 97% of
the peak, or a fresh fast-from-below-or-equal to fast-above-slow crossover
on any asset, releases the brake. The brake permits sells. An unresolved
fill can still require hold until the ledger is known. These strategy risk
observations are per input line; official scoring observes equity at each
step's completed closes and again after final liquidation.

The program uses only Python's standard library, integer arithmetic and
input-derived state. It uses no random source, clock, network or external
data. Every input line receives exactly one flushed JSON decision. Invalid
input is answered with hold and reading continues.

This is a paper-trading entry. Practice results do not predict the final
window's result.
