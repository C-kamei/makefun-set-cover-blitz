#!/usr/bin/env python3
"""Exact minimum set cover solver.

Reads a batch of set cover instances and writes, for each one, the
fewest subsets whose union is the whole universe (or -1 when no cover
exists).

Grading mode (default): reads the single .in file in MAKEFUN_INPUT_DIR
(default /input) and writes the same id as .out in MAKEFUN_OUTPUT_DIR
(default /output).  CLI mode: python3 main.py <input> <output>.

Method (all deterministic; no randomness, no dict/set iteration order
dependence in the output):
  * bitmask preprocessing: drop empty subsets, dedupe, drop subsets
    contained in another, then repeatedly take forced subsets (an
    element covered by exactly one subset).
  * lower bounds: ceil(remaining / largest subset), the counting bound
    (fewest largest subsets whose sizes sum to the remaining elements)
    and a greedy packing bound.
  * upper bound: best of 21 greedy covers (plain greedy plus 20 with
    deterministic rotated tie-breaking).
  * iterative-deepening depth-first search from the lower bound up,
    branching on the uncovered element with the fewest covering
    subsets, candidates tried in decreasing coverage order, with a
    restricted counting bound at each node and memoisation of failed
    states (a state that failed with d subsets left also fails with
    fewer).
"""

import bisect
import heapq
import os
import random
import sys
from itertools import repeat
from operator import and_, neg

sys.setrecursionlimit(10000)


def _greedy_cover(masks, rem, order, cap=None):
    """Greedy cover size; `order` breaks ties deterministically.
    With `cap` set, stops as soon as the count reaches it (the caller
    only cares whether the cover beats the current best)."""
    r = rem
    n = 0
    while r:
        best = 0
        best_gain = -1
        for m in order:
            g = (m & r).bit_count()
            if g > best_gain:
                best_gain = g
                best = m
        r &= ~best
        n += 1
        if cap is not None and n >= cap:
            return n
    return n


def _packing_bound(masks, rem, covers):
    """Size of a greedy maximal set of elements no two of which share
    a subset.  Such elements each need a distinct subset, so this is a
    lower bound on the cover size."""
    elems = []
    m = rem
    while m:
        b = m & -m
        elems.append(b)
        m ^= b
    if not elems:
        return 0
    conflict = {}
    for e in elems:
        c = 0
        for s in covers[e.bit_length() - 1]:
            c |= s
        conflict[e] = c & rem
    order = sorted(elems, key=lambda e: (conflict[e].bit_count(), e))
    chosen = 0
    blocked = 0
    for e in order:
        if not (blocked & e):
            chosen |= e
            blocked |= conflict[e]
    return chosen.bit_count()


def _solve_one(U, subsets):
    full = (1 << U) - 1
    masks = []
    union = 0
    for s in subsets:
        m = 0
        for e in s:
            m |= 1 << e
        if m:
            masks.append(m)
            union |= m
    if union != full:
        return -1
    if len(masks) == 1:
        return 1

    # Dedupe and dominance removal (deterministic order).
    masks = sorted(set(masks))
    masks.sort(key=lambda m: (-m.bit_count(), m))
    kept = []
    for m in masks:
        dominated = False
        for k in kept:
            if m | k == k:
                dominated = True
                break
        if not dominated:
            kept.append(m)
    masks = kept

    # Forced-subset reduction loop.
    taken = 0
    rem = full
    while True:
        cur = []
        seen = set()
        for m in masks:
            r = m & rem
            if r and r not in seen:
                seen.add(r)
                cur.append(r)
        if not cur:
            return -1 if rem else taken
        cur.sort(key=lambda m: (-m.bit_count(), m))
        masks = cur
        if not masks:
            return -1 if rem else taken
        cnt = {}
        for m in masks:
            mm = m
            while mm:
                b = mm & -mm
                cnt[b] = cnt.get(b, 0) + 1
                mm ^= b
        forced = None
        for e, c in cnt.items():
            if c == 1:
                forced = e
                break
        if forced is None:
            break
        for m in masks:
            if m & forced:
                taken += 1
                rem &= ~m
                break
        if rem == 0:
            return taken

    # Per-element covering lists.
    covers = [[] for _ in range(U)]
    for m in masks:
        mm = m
        while mm:
            b = mm & -mm
            covers[b.bit_length() - 1].append(m)
            mm ^= b
    maxsize = 0
    for m in masks:
        c = m.bit_count()
        if c > maxsize:
            maxsize = c

    # Lower bounds.
    rem_n = rem.bit_count()
    lb = -(-rem_n // maxsize)
    sizes_desc = sorted((mm.bit_count() for mm in masks), reverse=True)
    prefix = [0]
    for s in sizes_desc:
        prefix.append(prefix[-1] + s)
    cb = bisect.bisect_left(prefix, rem_n)
    if cb > lb:
        lb = cb
    pb = _packing_bound(masks, rem, covers)
    if pb > lb:
        lb = pb

    # Upper bound: plain greedy plus 20 deterministic shuffled reruns.
    ub = _greedy_cover(masks, rem, masks)
    rng = random.Random(0x5EED ^ (U * 1000003) ^ (sum(masks) & 0xFFFFFFFF))
    for _ in range(20):
        order = list(masks)
        rng.shuffle(order)
        n = _greedy_cover(masks, rem, order, cap=ub)
        if n < ub:
            ub = n
            if ub <= lb:
                break
    if lb >= ub:
        return taken + ub

    # Candidate lists per element, largest first.
    cand = []
    for e in range(U):
        lst = covers[e]
        lst.sort(key=lambda m: (-m.bit_count(), m))
        cand.append(lst)
    cand_count = [len(c) for c in cand]
    # Static element order by candidate count (branching: first uncovered).
    elem_bits = sorted(((cand_count[e], e) for e in range(U) if cand_count[e]))
    elem_bits = [1 << e for _, e in elem_bits]
    masks_t = tuple(masks)
    memo = {}
    bisect_left = bisect.bisect_left
    bit_count = int.bit_count

    def bound_value(mask, d):
        """Smallest n such that the n largest restricted gains cover
        the mask, or d + 1 when even the top-d gains fall short.
        Only the top d gains matter, so when d is small relative to
        the number of subsets, take them with nlargest instead of a
        full sort (same result, less work)."""
        rn = bit_count(mask)
        gains = list(map(bit_count, map(and_, masks_t, repeat(mask))))
        if d * 2 < len(gains):
            gains = heapq.nlargest(d, gains)
        else:
            gains.sort(reverse=True)
        tot = 0
        for i, g in enumerate(gains):
            if g == 0:
                break
            tot += g
            if tot >= rn:
                return i + 1
        return d + 1

    def dfs(mask, d):
        if mask == 0:
            return True
        if d == 0:
            return False
        rn = bit_count(mask)
        gb = bisect_left(prefix, rn)
        if gb > d:
            return False
        prev = memo.get(mask)
        if prev is not None and prev >= d:
            return False
        if gb >= d - 1 and bound_value(mask, d) > d:
            if prev is None or d > prev:
                memo[mask] = d
            return False
        best_e = -1
        for bit in elem_bits:
            if mask & bit:
                best_e = bit.bit_length() - 1
                break
        cands = cand[best_e]
        if len(cands) > 1:
            # Coverage order: largest gain first, mask ascending on ties.
            pairs = sorted(zip(map(neg, map(bit_count,
                                            map(and_, cands, repeat(mask)))),
                               cands))
            cands = [s for _, s in pairs]
        for s in cands:
            if dfs(mask & ~s, d - 1):
                return True
        if prev is None or d > prev:
            memo[mask] = d
        return False

    for k in range(lb, ub):
        if dfs(rem, k):
            return taken + k
    return taken + ub


def solve_data(data):
    nums = list(map(int, data.split()))
    if not nums:
        return b""
    t = nums[0]
    idx = 1
    out = []
    for _ in range(t):
        U = nums[idx]
        M = nums[idx + 1]
        idx += 2
        subsets = []
        for _ in range(M):
            k = nums[idx]
            idx += 1
            subsets.append(nums[idx:idx + k])
            idx += k
        out.append(str(_solve_one(U, subsets)))
    return ("\n".join(out) + "\n").encode()


def main(argv):
    if len(argv) >= 3:
        in_path = argv[1]
        out_path = argv[2]
    else:
        in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
        out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
        names = [n for n in os.listdir(in_dir) if n.endswith(".in")]
        names.sort()
        in_path = os.path.join(in_dir, names[0])
        base = names[0][:-3]
        out_path = os.path.join(out_dir, base + ".out")
    with open(in_path, "rb") as f:
        data = f.read()
    result = solve_data(data)
    with open(out_path, "wb") as f:
        f.write(result)


if __name__ == "__main__":
    main(sys.argv)
