# -*- coding: utf-8 -*-
"""行为验收：等价、顺序无关、精度、八线程、非法拒绝、内存与吞吐。"""
from array import array
import threading
import time
import tracemalloc

import cases
from core import merge_shard_align
from core.gold import merge_shard_align as gold_merge

MAX_PEAK = 32768
MAX_REL = 1e-12
MIN_SPEEDUP = 3.0


def compare(shards, dim):
    base = array('d', [0.0]) * dim
    n1 = gold_merge(shards, base)
    out = array('d', [0.0]) * dim
    n2 = merge_shard_align(shards, out)
    assert n1 == n2, "参与归并的层数 %d != %d" % (n2, n1)
    worst = 0.0
    for i in range(dim):
        scale = abs(base[i])
        if scale < 1.0:
            scale = 1.0
        err = abs(out[i] - base[i]) / scale
        if err > worst:
            worst = err
    assert worst <= MAX_REL, "相对偏差 %.3e 超过上限" % worst
    return worst


for spec in cases.public_cases():
    compare(spec["shards"], spec["dim"])

shards, dim = cases.hidden_case()
worst = compare(shards, dim)


def timed(fn, recs, size, reps=3):
    best = 1e9
    for _ in range(reps):
        out = array('d', [0.0]) * size
        t0 = time.perf_counter()
        fn(recs, out)
        dt = time.perf_counter() - t0
        if dt < best:
            best = dt
    return best


t_gold = timed(gold_merge, shards, dim)
t_cand = timed(merge_shard_align, shards, dim)
speedup = t_gold / t_cand

probe = array('d', [0.0]) * dim
tracemalloc.start()
merge_shard_align(shards, probe)
_, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
print("peak=%d speedup=%.2f rel=%.3e" % (peak, speedup, worst))

assert peak <= MAX_PEAK, "峰值额外常驻内存 %d B 超过上限 %d B" % (peak, MAX_PEAK)
assert speedup >= MIN_SPEEDUP, "吞吐仅参照的 %.2f 倍" % speedup

for bad in cases.illegal_cases(16):
    try:
        merge_shard_align(bad, array('d', [0.0]) * 16)
    except Exception:
        pass
    else:
        raise AssertionError("非法输入未被拒绝")

small, small_dim = cases.build(44, 8, 6, 2)
compare(small, small_dim)

specs = [cases.build(500 + k, 12, 6, 2) for k in range(8)]
expect = [compare(recs, d) for recs, d in specs]
fails = []


def work(slot):
    try:
        recs, d = specs[slot]
        base = array('d', [0.0]) * d
        want = gold_merge(recs, base)
        out = array('d', [0.0]) * d
        got = merge_shard_align(recs, out)
        if got != want:
            raise AssertionError("八线程并发归并结果与单线程不一致")
        for i in range(d):
            if out[i] != base[i]:
                raise AssertionError("八线程并发归并结果与单线程不一致")
    except Exception as exc:
        fails.append(exc)


threads = [threading.Thread(target=work, args=(k,)) for k in range(8)]
for th in threads:
    th.start()
for th in threads:
    th.join()
if fails:
    raise fails[0]
print("OK peak=%d speedup=%.2f" % (peak, speedup))
