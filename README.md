# Fastest Exact Set Cover Solver in Python 3.13

[![make.fun](https://make.fun/badge/u-bryanphan-set-cover-blitz-minimum-subsets-in-least-bce0e499.svg)](https://make.fun/competition/u-bryanphan-set-cover-blitz-minimum-subsets-in-least-bce0e499)
[![rank](https://make.fun/badge/u-bryanphan-set-cover-blitz-minimum-subsets-in-least-bce0e499/C-kamei/makefun-set-cover-blitz/rank.svg)](https://make.fun/competition/u-bryanphan-set-cover-blitz-minimum-subsets-in-least-bce0e499)
[![reward](https://make.fun/badge/u-bryanphan-set-cover-blitz-minimum-subsets-in-least-bce0e499/C-kamei/makefun-set-cover-blitz/reward.svg)](https://make.fun/competition/u-bryanphan-set-cover-blitz-minimum-subsets-in-least-bce0e499)

[Bounty page](https://make.fun/bounty/u-bryanphan-set-cover-blitz-minimum-subsets-in-least-bce0e499)

Entry for the [make.fun](https://make.fun) bounty
**Set Cover Blitz: Minimum Subsets in Least CPU** — find the exact minimum
number of subsets covering the universe across batches of Set Cover
instances, as fast as possible.

## How it works

`main.py` (Python 3.13, standard library only) reads the single `.in` file
in `MAKEFUN_INPUT_DIR` (default `/input`) and writes the same id as `.out`
in `MAKEFUN_OUTPUT_DIR` (default `/output`). It never uses standard input
or standard output. A CLI mode (`python3 main.py <input> <output>`) is
included for local checks.

Exact minimum set cover, all in Python-int bitmasks:

1. **Preprocessing.** Drop empty subsets, dedupe, drop any subset contained
   in another, then repeatedly take forced subsets: an element covered by
   exactly one subset forces that subset into the cover.
2. **Lower bounds.** `ceil(remaining / largest subset)`, the counting bound
   (fewest largest subsets whose sizes sum to the remaining elements) and
   a greedy packing bound (elements no two of which share a subset).
3. **Upper bound.** Best of 21 greedy covers: plain greedy plus 20 runs
   with deterministic shuffled tie-breaking (fixed seed). The best greedy
   cover already equals the optimum on about 55–60% of instances.
4. **Search.** Iterative-deepening depth-first search from the lower bound
   up, branching on the uncovered element with the fewest covering subsets,
   candidates tried in decreasing coverage order. Each node is pruned by a
   restricted counting bound (the top-d restricted gains must cover the
   remaining elements), and failed states are memoised (a state that failed
   with d subsets left also fails with fewer).

Everything is deterministic: fixed seed, no dependence on dict/set
iteration order, so two runs write byte-identical output.

## Measured results

Local benchmarks on this machine (CPython 3.12.3, `python3 -P -s`,
median CPU time, interpreter start included; rebuild, 7 runs each,
`/tmp/in` cleaned per run):

| Case | CPU time (median) |
| --- | --- |
| ex1-brief (2 instances) | 32.9 ms |
| ex2-edges (40 instances) | 285.0 ms |
| p1-practice (62 instances) | 516.1 ms |
| p2-large (49 instances) | 622.1 ms |

Correctness: all 4 public examples byte-identical to the kit's reference
outputs, deterministic across runs. Hold-out: 160 seeded random instances
across the eight makers in the rules (sizes / chance / hidden covers /
neighborhoods / fixed count / figures / small / edge cases), all matching
an independent brute-force oracle; 40 larger instances (U 30–40, M 42–64)
consistent with the Round-0 solver. Worst single instance: 84 ms.

(The grader runs Python 3.13; the numbers above are local
measurements, not the grader's.)

## Links

- Competition: https://make.fun/competition/u-bryanphan-set-cover-blitz-minimum-subsets-in-least-bce0e499
- Bounty: https://make.fun/bounty/u-bryanphan-set-cover-blitz-minimum-subsets-in-least-bce0e499
- make.fun: https://make.fun?ref=fk5m5avs
