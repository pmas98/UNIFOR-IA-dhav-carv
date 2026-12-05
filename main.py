import hashlib
from pathlib import Path
import sys

from src.db import get_existing_image, init_db, save_to_db
from src.scan import save_frames, scan_signatures
from src.video import assemble_videos

CHUNK_SIZE = 1024 * 1024
IMAGE_PATH = Path("./img.dd")
OUTPUT_DIR = Path("output")
FRAMES_DIR = OUTPUT_DIR / "frames"
VIDEOS_DIR = OUTPUT_DIR / "videos"
DB_PATH = OUTPUT_DIR / "dhav_catalog.db"
VIDEO_FPS = 10


def compute_sha256(image_path: Path, chunk_size: int = CHUNK_SIZE) -> str:
    digest = hashlib.sha256()
    with image_path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    if not IMAGE_PATH.is_file():
        print("Arquivo img.dd tem que estar na raiz do projeto", file=sys.stderr)
        return 1

    sha256 = compute_sha256(IMAGE_PATH)
    image_size = IMAGE_PATH.stat().st_size
    print(f"SHA-256: {sha256}")
    print(f"Tamanho: {image_size:,} bytes")

    conn = init_db(DB_PATH)
    try:
        existing = get_existing_image(conn, sha256)
        if existing is not None:
            prev_name, prev_count, prev_date = existing
            print(
                f"\nImagem já processada anteriormente ({prev_name}, "
                f"{prev_count} frames em {prev_date})."
            )
            resp = input("Deseja reprocessar? [s/N]: ").strip().lower()
            if resp not in ("s", "sim", "y", "yes"):
                print("Reprocessamento cancelado.")
                return 0

        headers, tempo = scan_signatures(IMAGE_PATH)
        frames = save_frames(headers, IMAGE_PATH, FRAMES_DIR)
        save_to_db(conn, IMAGE_PATH.name, sha256, image_size, frames)

        cameras = sorted({f.camera for f in frames})
        min_ts = min(f.timestamp_iso for f in frames)
        max_ts = max(f.timestamp_iso for f in frames)
        com_rodape = sum(1 for f in frames if f.has_footer)

        print(f"Frames encontrados com DHAV: {len(frames)} ({tempo * 1000:.2f} ms)")
        print(f"Câmeras: {len(cameras)} ({cameras})")
        print(f"Intervalo: {min_ts} -> {max_ts}")
        print(f"Rodapé 'dhav': {com_rodape} com | {len(frames) - com_rodape} sem")
        print(f"Banco salvo em: {DB_PATH.resolve()}")
    finally:
        conn.close()

    print("\nJuntando frames e convertendo com FFmpeg...")
    videos = assemble_videos(frames, VIDEOS_DIR, fps=VIDEO_FPS)
    for cam, info in videos.items():
        size_txt = f" ({info['mp4_size']:,} bytes)" if "mp4_size" in info else ""
        print(
            f"  Câmera {cam:02d}: {info['used']}/{info['total']} frames -> "
            f"{info['status']}{size_txt}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
