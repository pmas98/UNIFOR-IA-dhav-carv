import argparse
import hashlib
from pathlib import Path
import sys

CHUNK_SIZE = 1024 * 1024
IMAGE_PATH = Path("./img.dd")
OUTPUT_DIR = Path("output")

def compute_sha256(image_path: Path, chunk_size: int = CHUNK_SIZE) -> str:
    digest = hashlib.sha256()
    with image_path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Carver forense de frames DHAV.")
    parser.add_argument("image", type=Path, help="Caminho para a imagem .dd")
    parser.add_argument("-o", "--output", type=Path, default=Path("output"))
    return parser.parse_args(argv)

sha256 = compute_sha256(IMAGE_PATH)
print(f"SHA-256: {sha256}")
