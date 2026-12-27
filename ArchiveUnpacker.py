"""Unpacker for Touhou Danmakufu ph3 ``ArchiveFile`` resource packages."""
import io
import os
import struct
import zlib

HEADER = "ArchiveFile"
OUTPUT_DIR = "output"


def ArchiveReader(filepath):
    """Unpack every file in the archive at ``filepath`` into ``./output``.

    Each entry is written to ``output/<directory>/<name>``; entries whose
    compress type is 1 are inflated with zlib first.
    """
    infor_list = []
    if not os.path.exists(filepath):
        raise Exception('文件不存在')
    with open(filepath, mode='rb') as fp_raw:
        fp_header = fp_raw.read(11).decode(encoding='utf8', errors='replace')
        if fp_header != HEADER:
            raise Exception('文件头错误')
        file_count = struct.unpack('i', fp_raw.read(4))[0]
        is_compressed = struct.unpack('b', fp_raw.read(1))[0]
        entry_size = struct.unpack('i', fp_raw.read(4))[0]

        if is_compressed:
            data = decompress(fp_raw.read(entry_size))
        else:
            # 基本不会有这种情况
            data = fp_raw.read(entry_size)
        data_stream = io.BytesIO(data)

        for _ in range(file_count):
            entry_record_size = struct.unpack('i', data_stream.read(4))[0]
            dir_size = struct.unpack('i', data_stream.read(4))[0]
            if dir_size > 0:
                dir_name = data_stream.read(dir_size * 2).decode('utf-16le')
            else:
                dir_name = None
            name_size = struct.unpack('i', data_stream.read(4))[0]
            name = data_stream.read(name_size * 2).decode('utf-16le')
            compress_type, size_data, size_compressed, offset = struct.unpack('iiii', data_stream.read(16))
            infor_list.append((entry_record_size, dir_size, dir_name, name_size, name,
                               compress_type, size_data, size_compressed, offset))

        for info in infor_list:
            # os.path.join works on Windows and Linux (the old code used "output\\")
            path = os.path.join(OUTPUT_DIR, info[2]) if info[2] is not None else OUTPUT_DIR
            os.makedirs(path, exist_ok=True)
            fp_raw.seek(info[8])
            if info[5] == 1:
                file_data = decompress(fp_raw.read(info[7]))  # read the compressed size
            else:
                file_data = fp_raw.read(info[6])

            print(info)

            with open(os.path.join(path, info[4]), 'wb') as f:
                f.write(file_data)


def decompress(compressed_data):
    """Inflate zlib-compressed bytes."""
    zobj = zlib.decompressobj()
    return zobj.decompress(compressed_data)
