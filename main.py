import argparse
import hashlib
from pathlib import Path
import sys
from scan import scan_signatures 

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

print(f"SHA-256: {sha256}")
print(f"Frames encontrados com DHAV: {len(frames)}")