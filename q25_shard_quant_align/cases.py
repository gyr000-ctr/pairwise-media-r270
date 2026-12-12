# -*- coding: utf-8 -*-
"""分片语料：种子生成，含迟到版本、重放、冲突前兆与跨量级分量。"""
import random
import struct

BENCH = dict(seed=4707, dim=192, layers=96, dup=26)
PUBLIC = [
    dict(seed=41, dim=8, layers=8, dup=3),
    dict(seed=42, dim=32, layers=24, dup=6),
    dict(seed=43, dim=64, layers=40, dup=9),
]
HIDDEN = dict(seed=9741, dim=192, layers=96, dup=26)

BIG = 3.0e30


def pack(dim, layer, big, salt=0):
    body = bytearray()
    if big:
        up = (layer & 1) == 0
        scale = 1.0e26
        bias = 0.0
        quants = [32767 if up else -32767] * dim
    else:
        scale = 1.0e-3
        bias = 0.25
        quants = [((j * 7 + layer * 3 + salt * 11) % 401) - 200 for j in range(dim)]
    raw = bytearray()
    for q in quants:
        raw += struct.pack("<h", q)
    body += struct.pack("<f", scale)
    body += struct.pack("<f", bias)
    body += dim.to_bytes(2, "little")
    body += (sum(raw) & 0xFFFF).to_bytes(2, "little")
    body += raw
    return bytes(body)


def build(seed, dim, layers, dup):
    rnd = random.Random(seed)
    half = (layers // 2) & ~1
    recs = []
    accepted = {}
    for layer in range(layers):
        ver = rnd.randrange(1, 6)
        payload = pack(dim, layer, layer < half, 0)
        recs.append((layer, ver, payload))
        accepted[layer] = (ver, payload)
    for t in range(dup):
        layer = rnd.randrange(layers)
        mode = t % 3
        ver, payload = accepted[layer]
        if mode == 0:
            if ver > 0:
                recs.append((layer, ver - 1, pack(dim, layer, layer < half, t + 1)))
        elif mode == 1:
            recs.append((layer, ver, payload))
        else:
            nv = ver + rnd.randrange(1, 4)
            fresh = pack(dim, layer, layer < half, t + 1)
            recs.append((layer, nv, fresh))
            accepted[layer] = (nv, fresh)
    rnd.shuffle(recs)
    return recs, dim


def public_cases():
    out = []
    for spec in PUBLIC:
        recs, dim = build(spec["seed"], spec["dim"], spec["layers"], spec["dup"])
        out.append(dict(shards=recs, dim=dim))
    return out


def hidden_case():
    spec = HIDDEN
    return build(spec["seed"], spec["dim"], spec["layers"], spec["dup"])


def illegal_cases(dim):
    good = pack(dim, 3, False, 0)
    other = pack(dim, 3, False, 99)
    bad_dim = bytearray(good)
    bad_dim[8:10] = ((dim + 1) & 0xFFFF).to_bytes(2, "little")
    forged = bytearray(good)
    forged[10] = forged[10] ^ 0x33
    return [
        [(-1, 1, good)],
        [(0, -1, good)],
        [(0, 1, good), (0, 1, other)],
        [(0, 1, bytes(bad_dim))],
        [(0, 1, good[:-2])],
        [(0, 1, bytes(forged))],
        [(0, 0, good)[:2]],
        [],
    ]
