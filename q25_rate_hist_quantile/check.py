# -*- coding: utf-8 -*-
"""行为验收：切块等价、八线程一致、非法拒绝、内存与吞吐。"""
from array import array
import threading
import time
import tracemalloc

import cases
from core import rate_hist_quantile
from core.gold import rate_hist_quantile as gold_hist

MAX_PEAK = 16384
MIN_SPEEDUP = 2.5


def run_once(fn, spec):
    stat = array('q', [0]) * 4
    hist = array('q', [0]) * spec["nb"]
    quant = array('q', [0]) * spec["nq"]
    n = fn(spec["chunks"], spec["limit"], spec["nb"], spec["nq"], stat, hist, quant)
    return (n, bytes(stat), bytes(hist), bytes(quant))


def same(spec):
    want = run_once(gold_hist, spec)
    got = run_once(rate_hist_quantile, spec)
    assert got[0] == want[0], "样本条数 %d != %d" % (got[0], want[0])
    assert got[1] == want[1], "统计量与参照不一致"
    assert got[2] == want[2], "直方图与参照不一致"
    assert got[3] == want[3], "分位与参照不一致"


def timed(fn, spec, reps=3):
    best = 1e9
    for _ in range(reps):
        stat = array('q', [0]) * 4
        hist = array('q', [0]) * spec["nb"]
        quant = array('q', [0]) * spec["nq"]
        t0 = time.perf_counter()
        fn(spec["chunks"], spec["limit"], spec["nb"], spec["nq"], stat, hist, quant)
        dt = time.perf_counter() - t0
        if dt < best:
            best = dt
    return best


for spec in cases.public_cases():
    same(spec)

hidden = cases.hidden_case()
same(hidden)

t_gold = timed(gold_hist, hidden)
t_cand = timed(rate_hist_quantile, hidden)
speedup = t_gold / t_cand

stat = array('q', [0]) * 4
hist = array('q', [0]) * hidden["nb"]
quant = array('q', [0]) * hidden["nq"]
tracemalloc.start()
rate_hist_quantile(hidden["chunks"], hidden["limit"], hidden["nb"], hidden["nq"], stat, hist, quant)
_, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
print("peak=%d speedup=%.2f records=%d" % (peak, speedup, stat[0]))

assert peak <= MAX_PEAK, "峰值常驻内存 %d B 超过上限 %d B" % (peak, MAX_PEAK)
assert speedup >= MIN_SPEEDUP, "吞吐仅参照的 %.2f 倍" % speedup

for bad in cases.illegal_samples():
    nb = bad["nb"] if bad["nb"] > 0 else 1
    nq = bad["nq"] if bad["nq"] > 0 else 1
    try:
        rate_hist_quantile(bad["chunks"], bad["limit"], bad["nb"], bad["nq"],
                           array('q', [0]) * bad.get("cap", 4),
                           array('q', [0]) * bad.get("nbcap", nb),
                           array('q', [0]) * bad.get("qcap", nq))
    except Exception:
        pass
    else:
        raise AssertionError("非法输入未被拒绝")

again = cases.build(66, 60, 1 << 12, 32, 4, 11, "mix")
assert run_once(rate_hist_quantile, again)[0] == 60, "拒绝之后入口不可用"

specs = [cases.build(600 + k, 300, 1 << 16, 64, 4, 5 + k, "mix") for k in range(8)]
expect = [run_once(rate_hist_quantile, spec) for spec in specs]
fails = []


def work(slot):
    try:
        got = run_once(rate_hist_quantile, specs[slot])
    except Exception as exc:
        fails.append(exc)
        return
    if got != expect[slot]:
        fails.append(AssertionError("八线程并发结果与单线程不一致"))


threads = [threading.Thread(target=work, args=(k,)) for k in range(8)]
for th in threads:
    th.start()
for th in threads:
    th.join()
if fails:
    raise fails[0]
print("OK peak=%d speedup=%.2f" % (peak, speedup))
