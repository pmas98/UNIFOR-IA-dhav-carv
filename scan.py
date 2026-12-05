import mmap
import time
from pathlib import Path
import struct
from schema import FrameHeader

SIGNATURE_HEADER = b"DHAV"

HEADER_STRUCT = struct.Struct("<4sBBBBIIIHBB")
HEADER_SIZE = HEADER_STRUCT.size  

def scan_signatures(image_path: Path) -> tuple[list[FrameHeader], float]:
    frames: list[FrameHeader] = []
    t0 = time.perf_counter()
    with image_path.open("rb") as fh:
        with mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            file_size = len(mm)
            pos = 0
            while (start := mm.find(SIGNATURE_HEADER, pos)) != -1:
                pos = start + 4

                if start + HEADER_SIZE > file_size:
                    break

                (_magic, ftype, subtype, channel, _subseq,
                 sequence, header_size, ts_raw,
                 _ms, ext_len, _checksum) = HEADER_STRUCT.unpack_from(mm, start)

                frames.append(FrameHeader(
                    start, ftype, subtype, channel, channel + 1,
                    sequence, header_size, ts_raw, ext_len,
                ))
    return frames, time.perf_counter() - t0
