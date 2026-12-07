"""Binary delta for the Vietnamese patch (no game data is shipped, only the changes).

Delta file (gzip):  b"VHDELTA1" | kind u8 (0 raw file, 1 UnityFS bundle) | target_size u64 |
                    target_sha256 32 bytes | [bundle header, kind 1] | ops... | op 0
  op 1 COPY   src_offset u64, length u64   (bytes of the source stream)
  op 2 INSERT length u32, bytes
For kind 1 the source/target streams are the *uncompressed* bundle data; the bundle header holds
version, player, engine strings and the target node table.

    python delta.py make  <source file> <target file> <out.vhd>
    python delta.py apply <source file> <out.vhd> <output file>   (reference applier, raw files only)
    python delta.py verify <source file> <out.vhd> <target file>  (stream check, both kinds)
"""
import gzip
import hashlib
import struct
import sys

import common  # noqa: F401  (sets sys.path for lz4)
import lz4.block

MAGIC = b"VHDELTA1"
BLOCK = 256        # match granularity
MIN_COPY = 64      # shorter matches are inserted literally


class Bundle:
    """Random-access reader for the uncompressed data of a UnityFS bundle."""

    def __init__(self, path):
        self.f = open(path, "rb")
        f = self.f
        self.signature = self._cstr()
        if self.signature != "UnityFS":
            raise ValueError(f"{path}: not a UnityFS bundle")
        (self.version,) = struct.unpack(">I", f.read(4))
        self.player, self.engine = self._cstr(), self._cstr()
        size, csize, usize, flags = struct.unpack(">qIII", f.read(20))
        header_end = f.tell()
        if self.version >= 7:
            header_end = (header_end + 15) & ~15
        f.seek(size - csize if flags & 0x80 else header_end)
        raw = f.read(csize)
        info = lz4.block.decompress(raw, uncompressed_size=usize) if flags & 0x3F else raw
        start = header_end if flags & 0x80 else header_end + csize
        if flags & 0x200:
            start = (start + 15) & ~15
        p = 16
        (count,) = struct.unpack_from(">i", info, p)
        p += 4
        self.blocks = []  # (uncompressed offset, usize, file offset, csize, flags)
        uoff, foff = 0, start
        for _ in range(count):
            u, c, fl = struct.unpack_from(">IIH", info, p)
            p += 10
            self.blocks.append((uoff, u, foff, c, fl))
            uoff += u
            foff += c
        self.size = uoff
        (count,) = struct.unpack_from(">i", info, p)
        p += 4
        self.nodes = []
        for _ in range(count):
            off, sz, fl = struct.unpack_from(">qqI", info, p)
            p += 20
            end = info.index(b"\0", p)
            self.nodes.append((info[p:end].decode("utf-8"), off, sz, fl))
            p = end + 1
        self._cache = (None, b"")

    def _cstr(self):
        out = bytearray()
        while (c := self.f.read(1)) != b"\0":
            out += c
        return out.decode("utf-8")

    def _block(self, i):
        if self._cache[0] == i:
            return self._cache[1]
        uoff, u, foff, c, fl = self.blocks[i]
        self.f.seek(foff)
        raw = self.f.read(c)
        data = raw if fl & 0x3F == 0 else lz4.block.decompress(raw, uncompressed_size=u)
        self._cache = (i, data)
        return data

    def read(self, offset, length):
        out = bytearray()
        lo, hi = 0, len(self.blocks) - 1
        while lo < hi:  # last block whose start <= offset
            mid = (lo + hi + 1) // 2
            if self.blocks[mid][0] <= offset:
                lo = mid
            else:
                hi = mid - 1
        i = lo
        while length > 0:
            uoff, u = self.blocks[i][0], self.blocks[i][1]
            data = self._block(i)
            a = offset - uoff
            take = min(length, u - a)
            out += data[a:a + take]
            offset += take
            length -= take
            i += 1
        return bytes(out)

    def chunks(self, offset, length, step=1 << 22):
        while length > 0:
            n = min(step, length)
            yield self.read(offset, n)
            offset += n
            length -= n


class Raw:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        self.size = len(self.data)

    def read(self, offset, length):
        return self.data[offset:offset + length]

    def chunks(self, offset, length, step=1 << 22):
        for a in range(offset, offset + length, step):
            yield self.data[a:min(a + step, offset + length)]


def is_bundle(path):
    with open(path, "rb") as f:
        return f.read(8) == b"UnityFS\0"


class Writer:
    def __init__(self, out):
        self.out = out
        self.pending = bytearray()
        self.copies = self.inserted = 0

    def copy(self, src, length):
        if length <= 0:
            return
        self._flush()
        self.out.write(struct.pack("<BQQ", 1, src, length))
        self.copies += length

    def insert(self, data):
        self.pending += data

    def _flush(self):
        for a in range(0, len(self.pending), 1 << 24):
            part = self.pending[a:a + (1 << 24)]
            self.out.write(struct.pack("<BI", 2, len(part)) + part)
            self.inserted += len(part)
        self.pending = bytearray()

    def end(self):
        self._flush()
        self.out.write(b"\0")


def diff(src, tgt, base, w):
    """Emit ops turning bytes src into bytes tgt; COPY offsets are src offset + base."""
    if src == tgt:
        w.copy(base, len(src))
        return
    index = {}
    for a in range(len(src) - BLOCK, -1, -BLOCK):  # earliest offset wins
        index[hash(src[a:a + BLOCK])] = a
    n, p, lit = len(tgt), 0, 0
    mv_s, mv_t = memoryview(src), memoryview(tgt)
    while p + BLOCK <= n:
        s = index.get(hash(tgt[p:p + BLOCK]))
        if s is None or mv_s[s:s + BLOCK] != mv_t[p:p + BLOCK]:
            p += 1
            continue
        e = BLOCK  # extend forward
        while p + e < n and s + e < len(src):
            step = min(4096, n - p - e, len(src) - s - e)
            if mv_t[p + e:p + e + step] == mv_s[s + e:s + e + step]:
                e += step
                continue
            while p + e < n and s + e < len(src) and tgt[p + e] == src[s + e]:
                e += 1
            break
        b = 0  # extend backward into the pending literal run
        while p - b > lit and s - b > 0 and tgt[p - b - 1] == src[s - b - 1]:
            b += 1
        if e + b < MIN_COPY:
            p += 1
            continue
        w.insert(tgt[lit:p - b])
        w.copy(base + s - b, e + b)
        p += e
        lit = p
    w.insert(tgt[lit:])


def make(source, target, out_path):
    bundle = is_bundle(target)
    S = Bundle(source) if bundle else Raw(source)
    T = Bundle(target) if bundle else Raw(target)
    h = hashlib.sha256()
    for c in T.chunks(0, T.size):
        h.update(c)
    with gzip.open(out_path, "wb", compresslevel=9) as out:
        out.write(MAGIC + struct.pack("<BQ", int(bundle), T.size) + h.digest())
        w = Writer(out)
        if not bundle:
            diff(S.data, T.data, 0, w)
        else:
            head = bytearray(struct.pack("<I", T.version))
            for s in (T.player, T.engine):
                b = s.encode()
                head += struct.pack("<H", len(b)) + b
            head += struct.pack("<I", len(T.nodes))
            for name, off, sz, fl in T.nodes:
                b = name.encode()
                head += struct.pack("<qqIH", off, sz, fl, len(b)) + b
            out.write(head)
            src_nodes = {name: (off, sz) for name, off, sz, _ in S.nodes}
            pos = 0
            for name, off, sz, _ in sorted(T.nodes, key=lambda n: n[1]):
                if off != pos:
                    raise ValueError("target nodes are not contiguous")
                so = src_nodes.get(name)
                if so and so[1] == sz and same(S, so[0], T, off, sz):
                    w.copy(so[0], sz)
                    print(f"  {name}: identical ({sz} bytes)")
                else:
                    src = S.read(so[0], so[1]) if so else b""
                    before = w.inserted + len(w.pending)
                    diff(src, T.read(off, sz), so[0] if so else 0, w)
                    print(f"  {name}: diff, {w.inserted + len(w.pending) - before} bytes inserted of {sz}")
                pos = off + sz
            if pos != T.size:
                raise ValueError("node table does not cover the data")
        w.end()
    print(f"delta {out_path}: copied {w.copies}, inserted {w.inserted}")


def same(S, so, T, to, size):
    for a, b in zip(S.chunks(so, size), T.chunks(to, size)):
        if a != b:
            return False
    return True


def read_ops(path):
    f = gzip.open(path, "rb")
    if f.read(8) != MAGIC:
        raise ValueError("not a VHDELTA1 file")
    kind, size = struct.unpack("<BQ", f.read(9))
    digest = f.read(32)
    if kind == 1:
        (_,) = struct.unpack("<I", f.read(4))
        for _ in range(2):
            (n,) = struct.unpack("<H", f.read(2))
            f.read(n)
        (count,) = struct.unpack("<I", f.read(4))
        for _ in range(count):
            *_, n = struct.unpack("<qqIH", f.read(22))
            f.read(n)
    return f, kind, size, digest


def stream(source, delta):
    f, kind, size, digest = read_ops(delta)
    S = Bundle(source) if kind == 1 else Raw(source)
    while (op := f.read(1)) != b"\0":
        if op == b"\1":
            src, n = struct.unpack("<QQ", f.read(16))
            yield from S.chunks(src, n)
        elif op == b"\2":
            (n,) = struct.unpack("<I", f.read(4))
            yield f.read(n)
        else:
            raise ValueError("bad op")


def verify(source, delta, target):
    _, kind, size, digest = read_ops(delta)
    h, total = hashlib.sha256(), 0
    for c in stream(source, delta):
        h.update(c)
        total += len(c)
    T = Bundle(target) if kind == 1 else Raw(target)
    t = hashlib.sha256()
    for c in T.chunks(0, T.size):
        t.update(c)
    ok = total == size and h.digest() == digest == t.digest()
    print(f"verify {delta}: {'OK' if ok else 'FAIL'} ({total} bytes)")
    return ok


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    if cmd == "make":
        make(*args)
    elif cmd == "verify":
        sys.exit(0 if verify(*args) else 1)
    elif cmd == "apply":
        with open(args[2], "wb") as out:
            for c in stream(args[0], args[1]):
                out.write(c)
    else:
        raise SystemExit(__doc__)
