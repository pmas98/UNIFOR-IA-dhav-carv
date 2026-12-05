import argparse
import hashlib
from pathlib import Path
import sys
from scan import scan_signatures, save_frames
from schema import FRAME_TYPE_NAMES
from decode import decode_dhav_timestamp

CHUNK_SIZE = 1024 * 1024
IMAGE_PATH = Path("./img.dd")
OUTPUT_DIR = Path("output")

def compute_sha256(image_path: Path, chunk_size: int = CHUNK_SIZE) -> str:
    digest = hashlib.sha256()
    try:
        with image_path.open("rb") as fh:
            while chunk := fh.read(chunk_size):
                digest.update(chunk)
        return digest.hexdigest()
    except FileNotFoundError:
        print("Arquivo img.dd tem que estar na raiz do projeto")

sha256 = compute_sha256(IMAGE_PATH)
frames, tempo = scan_signatures(IMAGE_PATH)
save_frames(frames, IMAGE_PATH, OUTPUT_DIR)

print(f"SHA-256: {sha256}")
print(f"Frames encontrados com DHAV: {len(frames)}")
for f in frames[:10]:
    tipo = FRAME_TYPE_NAMES.get(f.ftype, f"Desconhecido (0x{f.ftype:02X})")
    print(f"0x{f.offset:08X} cam={f.camera} seq={f.sequence} {tipo} "
          f"sub={f.subtype} size={f.header_size} ext={f.ext_len} ts=0x{f.ts_raw:08X}")
    print(f"Timestamp: {decode_dhav_timestamp(f.ts_raw)}")