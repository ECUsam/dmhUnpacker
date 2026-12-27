"""Tests for ArchiveUnpacker using a small archive built in memory."""
import os
import struct
import sys
import zlib

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ArchiveUnpacker import ArchiveReader, decompress  # noqa: E402


def build_archive(path, files, compress_table=True):
    """Write an ArchiveFile with the given (dir, name, data, compressed) entries."""
    header_size = 11 + 4 + 1 + 4
    entries = []
    for directory, name, data, compressed in files:
        body = zlib.compress(data) if compressed else data
        entries.append((directory, name, data, body, compressed))

    def table(offsets):
        out = b""
        for (directory, name, data, body, compressed), offset in zip(entries, offsets, strict=True):
            d = directory.encode("utf-16le") if directory else b""
            n = name.encode("utf-16le")
            rec = struct.pack("i", len(directory) if directory else 0) + d
            rec += struct.pack("i", len(name)) + n
            rec += struct.pack("iiii", 1 if compressed else 0, len(data), len(body), offset)
            out += struct.pack("i", len(rec)) + rec
        return out

    # Level 0 keeps the compressed table size independent of the offset values.
    raw = table([0] * len(entries))
    packed = zlib.compress(raw, 0) if compress_table else raw
    offsets = []
    offset = header_size + len(packed)
    for e in entries:
        offsets.append(offset)
        offset += len(e[3])
    raw = table(offsets)
    packed = zlib.compress(raw, 0) if compress_table else raw
    assert header_size + len(packed) == offsets[0]

    with open(path, "wb") as f:
        f.write(b"ArchiveFile")
        f.write(struct.pack("i", len(entries)))
        f.write(struct.pack("b", 1 if compress_table else 0))
        f.write(struct.pack("i", len(packed)))
        f.write(packed)
        for e in entries:
            f.write(e[3])


def test_decompress_roundtrip():
    assert decompress(zlib.compress(b"hello")) == b"hello"


def test_missing_file_raises(tmp_path):
    with pytest.raises(Exception, match="文件不存在"):
        ArchiveReader(str(tmp_path / "nope.dat"))


def test_bad_header_raises(tmp_path):
    p = tmp_path / "bad.dat"
    p.write_bytes(b"NotAnArchive" + b"\x00" * 16)
    with pytest.raises(Exception, match="文件头错误"):
        ArchiveReader(str(p))


def test_unpacks_files_into_output_dir(tmp_path, monkeypatch):
    archive = tmp_path / "data.dat"
    build_archive(str(archive), [
        (None, "readme.txt", b"plain text", False),
        ("script", "main.dnh", b"let x = 1;" * 20, True),
    ])
    monkeypatch.chdir(tmp_path)
    ArchiveReader(str(archive))

    assert (tmp_path / "output" / "readme.txt").read_bytes() == b"plain text"
    assert (tmp_path / "output" / "script" / "main.dnh").read_bytes() == b"let x = 1;" * 20


def test_uncompressed_table(tmp_path, monkeypatch):
    archive = tmp_path / "data.dat"
    build_archive(str(archive), [(None, "a.bin", b"\x00\x01\x02", False)], compress_table=False)
    monkeypatch.chdir(tmp_path)
    ArchiveReader(str(archive))
    assert (tmp_path / "output" / "a.bin").read_bytes() == b"\x00\x01\x02"
