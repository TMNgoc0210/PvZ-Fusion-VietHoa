"""Low-memory UnityFS writer (LZ4 blocks, block info at the end), streamed to disk.

Produces the same layout as UnityPy's BundleFile.save(packer="lz4") (data_flag 194, block flag 2)
without holding the whole uncompressed bundle and its compressed copy in RAM.
"""
import gc
import struct

from UnityPy.helpers import CompressionHelper
from UnityPy.streams import EndianBinaryReader, EndianBinaryWriter

DATA_FLAG = 194  # 0x80 block info at end | 0x40 directory info | 2 lz4
BLOCK_FLAG = 2


def _node_bytes(node):
    if isinstance(node, (EndianBinaryReader, EndianBinaryWriter)):
        return node.bytes
    return node.save()


def save_streaming(bundle, path):
    if bundle.signature != "UnityFS":
        raise ValueError("Only UnityFS bundles are supported")
    compress = CompressionHelper.COMPRESSION_MAP[BLOCK_FLAG]
    chunk = CompressionHelper.COMPRESSION_CHUNK_SIZE_MAP[BLOCK_FLAG]
    blocks, directory = [], []
    with open(path, "wb") as out:
        head = EndianBinaryWriter()
        head.write_string_to_null(bundle.signature)
        head.write_u_int(bundle.version)
        head.write_string_to_null(bundle.version_player)
        head.write_string_to_null(bundle.version_engine)
        size_pos = len(head.bytes)
        head.write_long(0)
        head.write_u_int(0)
        head.write_u_int(0)
        head.write_u_int(DATA_FLAG)
        if bundle._uses_block_alignment:
            head.align_stream(16)
        header = bytearray(head.bytes)
        out.write(header)
        pending = bytearray()
        offset = 0
        for name, node in list(bundle.files.items()):
            data = _node_bytes(node)
            directory.append((offset, len(data), node.flags, name))
            offset += len(data)
            view = memoryview(data)
            pos = 0
            if pending:
                need = chunk - len(pending)
                pending += view[:need]
                pos = need
                if len(pending) == chunk:
                    packed = compress(bytes(pending))
                    out.write(packed)
                    blocks.append((chunk, len(packed)))
                    pending = bytearray()
            while len(view) - pos >= chunk:
                piece = bytes(view[pos:pos + chunk])
                packed = compress(piece)
                out.write(packed)
                blocks.append((chunk, len(packed)))
                pos += chunk
            pending += view[pos:]
            del view, data
            gc.collect()
        if pending:
            packed = compress(bytes(pending))
            out.write(packed)
            blocks.append((len(pending), len(packed)))
        info = EndianBinaryWriter(b"\x00" * 0x10)
        info.write_int(len(blocks))
        for raw, packed in blocks:
            info.write_u_int(raw)
            info.write_u_int(packed)
            info.write_u_short(BLOCK_FLAG)
        info.write_int(len(directory))
        for start, length, flags, name in directory:
            info.write_long(start)
            info.write_long(length)
            info.write_u_int(flags)
            info.write_string_to_null(name)
        raw_info = info.bytes
        packed_info = CompressionHelper.COMPRESSION_MAP[DATA_FLAG & 0x3F](raw_info)
        out.write(packed_info)
        total = out.tell()
        struct.pack_into(">qII", header, size_pos, total, len(packed_info), len(raw_info))
        out.seek(0)
        out.write(header)
    return path
