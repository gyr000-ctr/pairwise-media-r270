# -*- coding: utf-8 -*-
"""打印归并偏差、耗时与峰值额外内存。"""
from array import array
import time
import tracemalloc

import cases
from core import merge_shard_align
from core.gold import merge_shard_align as gold_merge


def main():
    shards, dim = cases.hidden_case()
    try:
        out = array('d', [0.0]) * dim
        t0 = time.perf_counter()
        used = merge_shard_align(shards, out)
        dt = time.perf_counter() - t0
    except NotImplementedError:
        print("stub: merge_shard_align 尚未实现")
        return
    base = array('d', [0.0]) * dim
    gold_merge(shards, base)
    worst = 0.0
    for i in range(dim):
        scale = abs(base[i])
        if scale < 1.0:
            scale = 1.0
        err = abs(out[i] - base[i]) / scale
        if err > worst:
            worst = err
    probe = array('d', [0.0]) * dim
    tracemalloc.start()
    merge_shard_align(shards, probe)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print("merged_layers: %d" % used)
    print("dim          : %d" % dim)
    print("seconds      : %.4f" % dt)
    print("peak_scratch : %d B" % peak)
    print("rel_error    : %.3e" % worst)


main()
