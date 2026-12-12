# -*- coding: utf-8 -*-
"""打印段吞吐、加速比与峰值内存。"""
from array import array
import time
import tracemalloc

import cases
from core import stitch_spans
from core.gold import stitch_spans as gold_stitch


def measure(fn, spec, reps=3):
    best = 1e9
    n = 0
    for _ in range(reps):
        off = array('q', [0]) * 512
        ln = array('q', [0]) * 512
        buf = bytearray(spec["total"])
        t0 = time.perf_counter()
        n = fn(spec["chunks"], spec["total"], off, ln, buf)
        dt = time.perf_counter() - t0
        if dt < best:
            best = dt
    return best, n


def main():
    spec = cases.hidden_case()
    try:
        t_cand, n = measure(stitch_spans, spec)
    except NotImplementedError:
        print("stub: stitch_spans 尚未实现")
        return
    t_gold, _ = measure(gold_stitch, spec)
    off = array('q', [0]) * 512
    ln = array('q', [0]) * 512
    buf = bytearray(spec["total"])
    tracemalloc.start()
    stitch_spans(spec["chunks"], spec["total"], off, ln, buf)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print("segments     : %d" % n)
    print("covered      : %d / %d" % (sum(ln[:n]), spec["total"]))
    print("peak_scratch : %d B" % peak)
    print("candidate    : %.0f span/s" % (n / t_cand))
    print("reference    : %.0f span/s" % (n / t_gold))
    print("speedup      : %.2fx" % (t_gold / t_cand))


main()
