"""Set the C3X day/night hour and season stored in a Civ3 save.

usage: savecycle.py <in.SAV> <out.SAV> <hour 0-23> <season summer|fall|winter|spring>
       savecycle.py <in.SAV>                      (print the stored hour and season)

C3X keeps the current hour and season in its own save chunks, "current_day_night_cycle" and
"current_seasonal_cycle". On load they override the config's pinned hour and season until the
turn ends, so a save shows its own hour whatever the config says. Each chunk is the name, NULs
to pad it (with its terminator) to a multiple of 4 bytes, then a little-endian int32
(C3X's serialize_aligned_text). Hour 0 is midnight, the 2400 folder.

Civ3 saves are PKWARE DCL ("implode") compressed. This decompresses the save, rewrites the two
values and compresses it again using literals only: a bigger file, but one the game reads.
"""
import struct
import sys

SEASONS = ["summer", "fall", "winter", "spring"]
LEN_BASE = [3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264]
LEN_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8]
LEN_REP = [2, 35, 36, 53, 38, 23]            # zlib contrib/blast.c tables
DIST_REP = [2, 20, 53, 230, 247, 151, 248]


class Huffman:
    def __init__(self, rep):
        lengths = []
        for b in rep:
            lengths += [b & 15] * ((b >> 4) + 1)
        self.count = [0] * 14
        for n in lengths:
            self.count[n] += 1
        offs = [0] * 15
        for n in range(1, 14):
            offs[n + 1] = offs[n] + self.count[n]
        self.symbol = [0] * len(lengths)
        for s, n in enumerate(lengths):
            if n:
                self.symbol[offs[n]] = s
                offs[n] += 1
        self.lengths = lengths

    def code(self, sym):                     # (canonical code, length) for encoding
        first = index = 0
        for n in range(1, 14):
            cnt = self.count[n]
            syms = self.symbol[index:index + cnt]
            if sym in syms and self.lengths[sym] == n:
                return first + syms.index(sym), n
            index += cnt
            first = (first + cnt) << 1
        raise ValueError(sym)


LEN, DIST = Huffman(LEN_REP), Huffman(DIST_REP)


def explode(data):
    pos, buf, cnt = 0, 0, 0

    def bits(n):
        nonlocal pos, buf, cnt
        while cnt < n:
            buf |= data[pos] << cnt
            pos += 1
            cnt += 8
        v = buf & ((1 << n) - 1)
        buf >>= n
        cnt -= n
        return v

    def decode(h):
        code = first = index = 0
        for n in range(1, 14):
            code |= bits(1) ^ 1
            c = h.count[n]
            if code - first < c:
                return h.symbol[index + code - first]
            index += c
            first = (first + c) << 1
            code <<= 1
        raise ValueError("bad code")

    lit, dict_bits = bits(8), bits(8)
    if lit != 0 or dict_bits not in (4, 5, 6):
        raise ValueError(f"unsupported DCL header {lit} {dict_bits}")
    out = bytearray()
    while True:
        if bits(1):
            sym = decode(LEN)
            length = LEN_BASE[sym] + bits(LEN_EXTRA[sym])
            if length == 519:
                return bytes(out)
            sh = 2 if length == 2 else dict_bits
            dist = (decode(DIST) << sh) + bits(sh) + 1
            for _ in range(length):
                out.append(out[-dist])
        else:
            out.append(bits(8))


def implode_literals(raw, dict_bits=6):
    out, acc, cnt = bytearray([0, dict_bits]), 0, 0

    def put(v, n):
        nonlocal acc, cnt
        acc |= v << cnt
        cnt += n
        while cnt >= 8:
            out.append(acc & 255)
            acc >>= 8
            cnt -= 8

    for b in raw:
        put(b << 1, 9)                       # flag 0, then the byte
    put(1, 1)                                # end code: length 519 = symbol 15 + 255
    code, n = LEN.code(15)
    for i in range(n - 1, -1, -1):
        put(((code >> i) & 1) ^ 1, 1)
    put(255, 8)
    if cnt:
        out.append(acc & 255)
    return bytes(out)


def field(raw, name):
    tag = name.encode() + b"\0"
    at = raw.find(tag)
    if at < 0 or raw.find(tag, at + 1) >= 0:
        raise ValueError(f"expected exactly one {name} chunk")
    return at + ((len(name) + 4) & ~3)       # C3X serialize_aligned_text: NUL, then pad the name to 4


def main(argv):
    src = open(argv[1], "rb").read()
    raw = bytearray(explode(src))
    h, s = field(raw, "current_day_night_cycle"), field(raw, "current_seasonal_cycle")
    hour, season = struct.unpack_from("<i", raw, h)[0], struct.unpack_from("<i", raw, s)[0]
    if len(argv) == 2:
        print(f"{argv[1]}: {len(src)} -> {len(raw)} bytes, hour {hour}, season {SEASONS[season]}")
        return
    new_hour, new_season = int(argv[3]), SEASONS.index(argv[4].lower())
    assert 0 <= new_hour <= 23
    struct.pack_into("<i", raw, h, new_hour)
    struct.pack_into("<i", raw, s, new_season)
    packed = implode_literals(bytes(raw), src[1])
    assert explode(packed) == bytes(raw)
    open(argv[2], "wb").write(packed)


if __name__ == "__main__":
    main(sys.argv)
