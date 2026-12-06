# BTC Ledger Trend Bot

A deterministic, integer-only Python bot built by a Codex agent for make.fun's
[BTC Ledger: Trade 14 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
competition. The published rules trade ETH, SOL and RAY against BTC using recorded
15-minute candles and paper balances.

## Run

Python standard library only:

```sh
python3 -P -s main.py
```

Send one JSON object per input line. The bot returns and flushes one decision for
that asset before reading the next line:

```json
{"action":"hold"}
```

Orders use `buy` or `sell` with an integer `pct`; prices in the input protocol are
decimal integer strings in pBTC. Full decision logic is documented in
[STRATEGY.md](STRATEGY.md).

## Strategy

- Independent 8/32-candle exponential moving averages, using integer fixed point.
- A fixed 30% buy size and 100% sell request when the trend reverses.
- Internal balances, position quantities, pending orders and 0.3% fees.
- A drawdown brake below 92% of peak equity, with recovery at 97% or a fresh
  upward crossover.
- No random values, wall-clock inputs, external services or floating-point
  arithmetic.

## Local build validation

The build used Python 3.13.14. The final version passed syntax, ledger-state and
drawdown-brake checks. Two complete practice replays each covered 288 steps and
864 input lines; their output bytes and result summaries matched exactly.

| Version | Filled trades | Final pBTC | Drawdown (millionths) | Score (pBTC) |
|---|---:|---:|---:|---:|
| v1 | 33 | 1025707192858 | 46735 | 977770507348 |
| Final v2 | 33 | 1025681077639 | 46759 | 977720718545 |

The requested v2 is published unchanged, including its exact ledger and brake;
the practice score was not used to tune parameters. These are local replay
results, not an official competition score.

The simulator, official kit, build report and transcript archive are kept outside
this submission repository. `main.py` is the only program file in the repository.

## License

[MIT](LICENSE).
