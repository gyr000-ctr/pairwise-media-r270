# -*- coding: utf-8 -*-
"""帧流语料：种子生成，帧形态、填充字数与切块边界都由种子决定。"""
import random

BENCH = dict(seed=5301, frames=9000, chunk=733, mix="mix")
PUBLIC = [
    dict(seed=31, frames=24, chunk=3, mix="var"),
    dict(seed=32, frames=180, chunk=37, mix="mix"),
    dict(seed=33, frames=420, chunk=512, mix="const"),
    dict(seed=34, frames=3, chunk=97, mix="long"),
]
HIDDEN = dict(seed=9531, frames=9000, chunk=733, mix="mix")

_WIDTHS = (1, 2, 4)


def frame(elem, count, ts, align, salt):
    span = (1 << (8 * elem)) - 1
    body = bytearray()
    body += elem.to_bytes(2, "little")
    body += count.to_bytes(2, "little")
    for j in range(count):
        body += ((salt * 31 + j * 7) & span).to_bytes(elem, "little")
    if ts is not None:
        body += (ts & 0xFFFFFFFF).to_bytes(4, "little")
    plen = len(body)
    total = 8 + plen + 4 * align
    head = bytearray()
    head += total.to_bytes(2, "little")
    head += plen.to_bytes(2, "little")
    head.append(1 if ts is not None else 0)
    head.append(align)
    head += (sum(body) & 0xFFFF).to_bytes(2, "little")
    return bytes(head) + bytes(body) + b"\x00" * (4 * align)


def split(data, seed, size):
    rnd = random.Random(seed ^ 0x37A1)
    chunks = [b""]
    i = 0
    ln = len(data)
    while i < ln:
        step = rnd.randrange(1, size + 1)
        chunks.append(data[i:i + step])
        i += step
    chunks.append(b"")
    return chunks


def build(seed, frames, chunk, mix):
    rnd = random.Random(seed)
    body = bytearray()
    for k in range(frames):
        if mix == "const":
            elem = 4
            count = rnd.randrange(1, 9)
        elif mix == "var":
            elem = rnd.choice((1, 2))
            count = rnd.randrange(1, 40)
        elif mix == "long":
            if k == 0:
                elem = 4
                count = 15000
            else:
                elem = rnd.choice(_WIDTHS)
                count = rnd.randrange(1, 60)
        else:
            elem = rnd.choice(_WIDTHS)
            count = rnd.randrange(0, 60)
        ts = None if rnd.random() < 0.35 else rnd.randrange(0, 1 << 20)
        align = rnd.randrange(0, 3)
        body += frame(elem, count, ts, align, seed + k)
    return split(bytes(body), seed, chunk), frames


def public_cases():
    out = []
    for spec in PUBLIC:
        chunks, n = build(spec["seed"], spec["frames"], spec["chunk"], spec["mix"])
        out.append(dict(chunks=chunks, frames=n))
    return out


def hidden_case():
    spec = HIDDEN
    return build(spec["seed"], spec["frames"], spec["chunk"], spec["mix"])


def _valid():
    return frame(2, 3, None, 1, 7)


def illegal_samples():
    good = _valid()
    short = bytearray(good)
    short[0:2] = (4).to_bytes(2, "little")
    clash = bytearray(good)
    clash[5] = clash[5] + 1
    varlen = bytearray(good)
    varlen[10] = varlen[10] + 1
    forged = bytearray(good)
    forged[6] = forged[6] ^ 0x5A
    return [
        dict(chunks=[bytes(short)], cap=4, buf=64),
        dict(chunks=[bytes(clash)], cap=4, buf=64),
        dict(chunks=[bytes(varlen)], cap=4, buf=64),
        dict(chunks=[bytes(forged)], cap=4, buf=64),
        dict(chunks=[good[:len(good) - 3]], cap=4, buf=64),
        dict(chunks=[good + good], cap=1, buf=64),
        dict(chunks=[good + good], cap=8, buf=3),
    ]
