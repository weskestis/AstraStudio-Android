"""Store a precompressed XZ stream as a single WAV entry in a method-95 ZIP."""
import binascii
import shutil
import struct
import sys
from pathlib import Path

wav, compressed, output = map(Path, sys.argv[1:])
name = wav.name.encode("ascii")
original_size = wav.stat().st_size
compressed_size = compressed.stat().st_size
if max(original_size, compressed_size) >= 0xFFFFFFFF:
    raise ValueError("ZIP64 would be required")
crc = 0
with wav.open("rb") as audio:
    while data := audio.read(4 * 1024 * 1024):
        crc = binascii.crc32(data, crc)
# ZIP method 95 uses an XZ stream. Use a valid, deterministic DOS timestamp.
method = 95
version = 63
flags, time, date = 0, 0, 33
fields = (version, flags, method, time, date, crc, compressed_size, original_size, len(name), 0)
with output.open("wb") as archive, compressed.open("rb") as stream:
    archive.write(struct.pack("<IHHHHHIIIHH", 0x04034B50, *fields))
    archive.write(name)
    shutil.copyfileobj(stream, archive, 4 * 1024 * 1024)
    central_offset = archive.tell()
    archive.write(struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, (3 << 8) | version, *fields, 0, 0, 0, 0o100644 << 16, 0))
    archive.write(name)
    central_size = archive.tell() - central_offset
    archive.write(struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, 1, 1, central_size, central_offset, 0))
