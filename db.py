import sqlite3
from datetime import datetime
from typing import Iterable

def init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("CREATE TABLE IF NOT EXISTS images (...);")
    conn.execute("CREATE TABLE IF NOT EXISTS frames (...);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_frames_sha256 ON frames(image_sha256);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_frames_camera_seq ON frames(camera, sequence);")
    conn.commit()
    return conn

def save_to_db(
    conn: sqlite3.Connection,
    image_name: str,
    image_sha256: str,
    image_size: int,
    frames: Iterable[DhavFrame],
) -> None:
    frame_list = list(frames)
    now_iso = datetime.now().isoformat(timespec="seconds")
    with conn:
        conn.execute("DELETE FROM frames WHERE image_sha256 = ?", (image_sha256,))
        conn.execute("DELETE FROM images WHERE image_sha256 = ?", (image_sha256,))
        conn.execute("INSERT INTO images (...) VALUES (?, ?, ?, ?, ?)", (...))
        conn.executemany("INSERT INTO frames (...) VALUES (?, ?, ..., ?)", [...])