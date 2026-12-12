# -*- coding: utf-8 -*-
"""码率语料：种子生成，时间戳单调，样本覆盖量程两端与全同值。"""
import random

BENCH = dict(seed=6101, records=24000, limit=1 << 24, nb=512, nq=8, chunk=733, mix="mix")
PUBLIC = [
    dict(seed=61, records=1, limit=1 << 10, nb=8, nq=4, chunk=3, mix="edge"),
    dict(seed=62, records=0, limit=1 << 12, nb=16, nq=4, chunk=9, mix="empty"),
    dict(seed=63, records=400, limit=1 << 16, nb=64, nq=5, chunk=37, mix="same"),
    dict(seed=64, records=900, limit=1 << 20, nb=256, nq=8, chunk=512, mix="edge"),
    dict(seed=65, records=1200, limit=1 << 21, nb=256, nq=8, chunk=3, mix="mix"),
]
HIDDEN = dict(seed=9827, records=20000, limit=1 << 24, nb=512, nq=8, chunk=333, mix="mix")


def split(data, seed, size):
    rnd = random.Random(seed ^ 0x6B21)
    chunks = [b""]
    i = 0
    ln = len(data)
    while i < ln:
        step = rnd.randrange(1, size + 1)
        chunks.append(data[i:i + step])
        i += step
    chunks.append(b"")
    return chunks


def build(seed, records, limit, nb, nq, chunk, mix):
    rnd = random.Random(seed)
    body = bytearray()
    ts = 0
    for k in range(records):
        ts += rnd.randrange(0, 4)
        if mix == "same":
            v = limit // 2
        elif mix == "edge":
            v = 0 if (k & 1) == 0 else limit - 1
        else:
            v = rnd.randrange(0, limit)
        body += ts.to_bytes(4, "little")
        body += v.to_bytes(4, "little")
    return dict(chunks=split(bytes(body), seed, chunk), limit=limit, nb=nb, nq=nq)


def public_cases():
    return [build(spec["seed"], spec["records"], spec["limit"], spec["nb"], spec["nq"],
                  spec["chunk"], spec["mix"]) for spec in PUBLIC]


def hidden_case():
    spec = HIDDEN
    return build(spec["seed"], spec["records"], spec["limit"], spec["nb"], spec["nq"],
                 spec["chunk"], spec["mix"])


def illegal_samples():
    rec = (1).to_bytes(4, "little") + (7).to_bytes(4, "little")
    regress = (1).to_bytes(4, "little") + (7).to_bytes(4, "little") + \
              (0).to_bytes(4, "little") + (9).to_bytes(4, "little")
    over = (2).to_bytes(4, "little") + (4096).to_bytes(4, "little")
    return [
        dict(chunks=[rec[:5]], limit=4096, nb=8, nq=2),
        dict(chunks=[regress], limit=4096, nb=8, nq=2),
        dict(chunks=[over], limit=4096, nb=8, nq=2),
        dict(chunks=[rec], limit=0, nb=8, nq=2),
        dict(chunks=[rec], limit=4096, nb=0, nq=2),
        dict(chunks=[rec], limit=4096, nb=8, nq=0),
        dict(chunks=[rec], limit=4096, nb=8, nq=2, cap=2),
        dict(chunks=[rec], limit=4096, nb=8, nq=2, nbcap=4),
        dict(chunks=[rec], limit=4096, nb=8, nq=2, qcap=1),
    ]
