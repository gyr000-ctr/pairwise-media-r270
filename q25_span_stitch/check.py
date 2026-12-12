# -*- coding: utf-8 -*-
"""行为验收：拼接等价、八线程一致、非法拒绝、内存与吞吐。"""
from array import array
import threading
import time
import tracemalloc

import cases
from core import stitch_spans
from core.gold import stitch_spans as gold_stitch

MAX_PEAK = 16384
MIN_SPEEDUP = 4.0


def run_once(fn, spec, cap=512):
    off = array('q', [0]) * cap
    ln = array('q', [0]) * cap
    buf = bytearray(spec["total"])
    n = fn(spec["chunks"], spec["total"], off, ln, buf)
    return (n, bytes(off[:n]), bytes(ln[:n]), bytes(buf))


def same(spec, cap=512):
    want = run_once(gold_stitch, spec, cap)
    got = run_once(stitch_spans, spec, cap)
    assert got[0] == want[0], "段数 %d != %d" % (got[0], want[0])
    assert got[1] == want[1], "段起始与参照不一致"
    assert got[2] == want[2], "段长度与参照不一致"
    assert got[3] == want[3], "覆盖字节与参照不一致"


def timed(fn, spec, reps=3):
    best = 1e9
    for _ in range(reps):
        off = array('q', [0]) * 512
        ln = array('q', [0]) * 512
        buf = bytearray(spec["total"])
        t0 = time.perf_counter()
        fn(spec["chunks"], spec["total"], off, ln, buf)
        dt = time.perf_counter() - t0
        if dt < best:
            best = dt
    return best


for spec in cases.public_cases():
    same(spec)

hidden = cases.hidden_case()
same(hidden)

t_gold = timed(gold_stitch, hidden)
t_cand = timed(stitch_spans, hidden)
speedup = t_gold / t_cand

off = array('q', [0]) * 512
ln = array('q', [0]) * 512
buf = bytearray(hidden["total"])
tracemalloc.start()
segs = stitch_spans(hidden["chunks"], hidden["total"], off, ln, buf)
_, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
print("peak=%d speedup=%.2f segments=%d" % (peak, speedup, segs))

assert peak <= MAX_PEAK, "峰值常驻内存 %d B 超过上限 %d B" % (peak, MAX_PEAK)
assert speedup >= MIN_SPEEDUP, "吞吐仅参照的 %.2f 倍" % speedup

for bad in cases.illegal_samples():
    try:
        stitch_spans(bad["chunks"], bad["total"], array('q', [0]) * bad["cap"],
                     array('q', [0]) * bad["cap"], bytearray(bad["buf"]))
    except Exception:
        pass
    else:
        raise AssertionError("非法输入未被拒绝")

again = cases.build(56, 4096, 6, 37, 0.0, 1)
assert run_once(stitch_spans, again)[0] > 0, "拒绝之后入口不可用"

specs = [cases.build(700 + k, 8192, 10, 5 + k, 0.1, 2) for k in range(8)]
expect = [run_once(stitch_spans, spec) for spec in specs]
fails = []


def work(slot):
    try:
        got = run_once(stitch_spans, specs[slot])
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
