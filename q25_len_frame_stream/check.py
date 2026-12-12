# -*- coding: utf-8 -*-
"""行为验收：切块等价、八线程一致、非法拒绝、内存与吞吐。"""
from array import array
import threading
import time
import tracemalloc

import cases
from core import scan_frames
from core.gold import scan_frames as gold_scan

MAX_PEAK = 16384
MIN_SPEEDUP = 3.0


def run_once(fn, chunks, cap, bufcap):
    off = array('q', [0]) * cap
    ln = array('q', [0]) * cap
    el = array('q', [0]) * cap
    buf = bytearray(bufcap)
    n = fn(chunks, off, ln, el, buf)
    return (n, bytes(off[:n]), bytes(ln[:n]), bytes(el[:n]), bytes(buf))


def same(chunks, cap, bufcap):
    want = run_once(gold_scan, chunks, cap, bufcap)
    got = run_once(scan_frames, chunks, cap, bufcap)
    assert got[0] == want[0], "帧数 %d != %d" % (got[0], want[0])
    assert got[1] == want[1], "帧样本起始与参照不一致"
    assert got[2] == want[2], "帧样本长度与参照不一致"
    assert got[3] == want[3], "帧样本宽度与参照不一致"
    assert got[4] == want[4], "样本内容与参照不一致"


def timed(fn, chunks, cap, bufcap, reps=3):
    best = 1e9
    for _ in range(reps):
        off = array('q', [0]) * cap
        ln = array('q', [0]) * cap
        el = array('q', [0]) * cap
        buf = bytearray(bufcap)
        t0 = time.perf_counter()
        fn(chunks, off, ln, el, buf)
        dt = time.perf_counter() - t0
        if dt < best:
            best = dt
    return best


for spec in cases.public_cases():
    same(spec["chunks"], spec["frames"] + 4, sum(len(c) for c in spec["chunks"]) + 8)

chunks, frames = cases.hidden_case()
cap = frames + 4
bufcap = sum(len(c) for c in chunks) + 8
same(chunks, cap, bufcap)

t_gold = timed(gold_scan, chunks, cap, bufcap)
t_cand = timed(scan_frames, chunks, cap, bufcap)
speedup = t_gold / t_cand

off = array('q', [0]) * cap
ln = array('q', [0]) * cap
el = array('q', [0]) * cap
buf = bytearray(bufcap)
tracemalloc.start()
scan_frames(chunks, off, ln, el, buf)
_, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
print("peak=%d speedup=%.2f frames=%d" % (peak, speedup, frames))

assert peak <= MAX_PEAK, "峰值常驻内存 %d B 超过上限 %d B" % (peak, MAX_PEAK)
assert speedup >= MIN_SPEEDUP, "吞吐仅参照的 %.2f 倍" % speedup

for bad in cases.illegal_samples():
    try:
        scan_frames(bad["chunks"], array('q', [0]) * bad["cap"], array('q', [0]) * bad["cap"],
                    array('q', [0]) * bad["cap"], bytearray(bad["buf"]))
    except Exception:
        pass
    else:
        raise AssertionError("非法输入未被拒绝")

small, small_n = cases.build(35, 20, 9, "mix")
assert run_once(scan_frames, small, small_n + 4, sum(len(c) for c in small) + 8)[0] == small_n, \
    "拒绝之后入口不可用"

specs = []
for k in range(8):
    part, part_n = cases.build(400 + k, 90, 5 + k, "mix")
    specs.append((part, part_n + 4, sum(len(c) for c in part) + 8))
expect = [run_once(scan_frames, *spec) for spec in specs]
fails = []


def work(slot):
    try:
        got = run_once(scan_frames, *specs[slot])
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
