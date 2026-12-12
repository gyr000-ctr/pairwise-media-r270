# -*- coding: utf-8 -*-
"""分片语料：种子生成，区间随机切分，含乱序、重复与洞。"""
import random

BENCH = dict(seed=3201, total=65536, frags=120, chunk=733, holes=0.08)
PUBLIC = [
    dict(seed=51, total=1024, frags=3, chunk=11, holes=0.0, dup=1),
    dict(seed=52, total=4096, frags=1, chunk=4096, holes=0.0, dup=0),
    dict(seed=53, total=8192, frags=24, chunk=97, holes=0.0, dup=4),
    dict(seed=54, total=32768, frags=64, chunk=4096, holes=0.12, dup=8),
    dict(seed=55, total=4096, frags=12, chunk=3, holes=0.2, dup=3),
]
HIDDEN = dict(seed=9821, total=65536, frags=120, chunk=333, holes=0.08, dup=16)


def record(seq, off, payload):
    head = bytearray()
    head += (seq & 0xFFFFFFFF).to_bytes(4, "little")
    head += off.to_bytes(4, "little")
    head += len(payload).to_bytes(4, "little")
    head += (sum(payload) & 0xFFFF).to_bytes(2, "little")
    head += (0).to_bytes(2, "little")
    return bytes(head) + payload


def split(data, seed, size):
    rnd = random.Random(seed ^ 0x1D33)
    chunks = [b""]
    i = 0
    ln = len(data)
    while i < ln:
        step = rnd.randrange(1, size + 1)
        chunks.append(data[i:i + step])
        i += step
    chunks.append(b"")
    return chunks


def build(seed, total, frags, chunk, holes, dup):
    rnd = random.Random(seed)
    spans = []
    pos = 0
    for k in range(frags):
        if pos >= total:
            break
        if holes > 0 and rnd.random() < holes:
            pos += rnd.randrange(1, max(2, (total - pos) // 6 + 1))
            if pos >= total:
                break
        room = total - pos
        flen = rnd.randrange(1, max(2, room // max(1, frags - k) + 1))
        if pos + flen > total:
            flen = total - pos
        spans.append((pos, bytes(rnd.randrange(256) for _ in range(flen))))
        pos += flen
    order = list(range(len(spans)))
    rnd.shuffle(order)
    recs = []
    seq = 0
    for idx in order:
        off, payload = spans[idx]
        recs.append(record(seq, off, payload))
        seq += 1
    for _ in range(dup):
        if not spans:
            break
        off, payload = spans[rnd.randrange(len(spans))]
        recs.append(record(seq, off, payload))
        seq += 1
    return dict(chunks=split(b"".join(recs), seed, chunk), total=total)


def public_cases():
    return [build(s["seed"], s["total"], s["frags"], s["chunk"], s["holes"], s["dup"])
            for s in PUBLIC]


def hidden_case():
    spec = HIDDEN
    return build(spec["seed"], spec["total"], spec["frags"], spec["chunk"],
                 spec["holes"], spec["dup"])


def illegal_samples():
    total = 4096
    good = record(0, 0, b"abcdefgh")
    reserved = bytearray(good)
    reserved[14] = 1
    forged = bytearray(good)
    forged[12] = forged[12] ^ 0x5A
    out_of_range = record(1, total - 4, b"abcdefgh")
    inside = record(2, 4, b"ZZZZ")
    clash = record(3, 0, b"ABCDEFGH")
    two = record(0, 0, b"ab") + record(1, 8, b"cd")
    return [
        dict(chunks=[good[:10]], total=total, cap=8, buf=total),
        dict(chunks=[good[:-2]], total=total, cap=8, buf=total),
        dict(chunks=[bytes(reserved)], total=total, cap=8, buf=total),
        dict(chunks=[bytes(forged)], total=total, cap=8, buf=total),
        dict(chunks=[out_of_range], total=total, cap=8, buf=total),
        dict(chunks=[good + inside], total=total, cap=8, buf=total),
        dict(chunks=[good + clash], total=total, cap=8, buf=total),
        dict(chunks=[two], total=total, cap=1, buf=total),
        dict(chunks=[good], total=total, cap=8, buf=4),
    ]
