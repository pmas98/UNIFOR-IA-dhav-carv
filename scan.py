import mmap
import time
from pathlib import Path

SIGNATURE_HEADER = b"DHAV"

def scan_signatures(image_path: Path) -> tuple[list[int], float]:
    offsets: list[int] = []
    t0 = time.perf_counter()
    with image_path.open("rb") as fh:
        with mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            pos = 0
            while (start := mm.find(SIGNATURE_HEADER, pos)) != -1:
                offsets.append(start)
                pos = start + 4
    return offsets, time.perf_counter() - t0