# -*- coding: utf-8 -*-
"""打印条吞吐、加速比与峰值内存。"""
from array import array
import time
import tracemalloc

import cases
from core import rate_hist_quantile
from core.gold import rate_hist_quantile as gold_hist


def measure(fn, spec, reps=3):
    best = 1e9
    n = 0
    for _ in range(reps):
        stat = array('q', [0]) * 4
        hist = array('q', [0]) * spec["nb"]
        quant = array('q', [0]) * spec["nq"]
        t0 = time.perf_counter()
        n = fn(spec["chunks"], spec["limit"], spec["nb"], spec["nq"], stat, hist, quant)
        dt = time.perf_counter() - t0
        if dt < best:
            best = dt
    return best, n


def main():
    spec = cases.HIDDEN
    try:
        t_cand, n = measure(rate_hist_quantile, spec)
    except NotImplementedError:
        print("stub: rate_hist_quantile 尚未实现")
        return
    t_gold, _ = measure(gold_hist, spec)
    stat = array('q', [0]) * 4
    hist = array('q', [0]) * spec["nb"]
    quant = array('q', [0]) * spec["nq"]
    tracemalloc.start()
    rate_hist_quantile(spec["chunks"], spec["limit"], spec["nb"], spec["nq"], stat, hist, quant)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print("records      : %d" % n)
    print("sum          : %d" % stat[1])
    print("min / max    : %d / %d" % (stat[2], stat[3]))
    print("quantiles    : %s" % list(quant[:spec["nq"]]))
    print("peak_scratch : %d B" % peak)
    print("candidate    : %.0f rec/s" % (n / t_cand))
    print("reference    : %.0f rec/s" % (n / t_gold))
    print("speedup      : %.2fx" % (t_gold / t_cand))


main()
