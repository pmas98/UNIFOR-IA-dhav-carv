import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Iterable

from src.schema import DhavFrame


def init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image_name TEXT NOT NULL,
            image_sha256 TEXT NOT NULL UNIQUE,
            image_size INTEGER NOT NULL,
            frame_count INTEGER NOT NULL,
            processed_at TEXT NOT NULL
        );
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS frames (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image_name TEXT NOT NULL,
            image_sha256 TEXT NOT NULL,
            frame_index INTEGER NOT NULL,
            camera INTEGER NOT NULL,
            channel INTEGER NOT NULL,
            sequence INTEGER NOT NULL,
            frame_type TEXT NOT NULL,
            frame_type_name TEXT NOT NULL,
            header_size INTEGER NOT NULL,
            carved_size INTEGER NOT NULL,
            offset INTEGER NOT NULL,
            timestamp_raw INTEGER NOT NULL,
            timestamp_iso TEXT NOT NULL,
            has_footer INTEGER NOT NULL,
            output_path TEXT NOT NULL
        );
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_frames_sha256 ON frames(image_sha256);"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_frames_camera_seq ON frames(camera, sequence);"
    )
    conn.commit()
    return conn


def get_existing_image(conn: sqlite3.Connection, image_sha256: str) -> tuple | None:
    cur = conn.execute(
        """
        SELECT image_name, frame_count, processed_at
        FROM images
        WHERE image_sha256 = ?
        """,
        (image_sha256,),
    )
    return cur.fetchone()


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
        conn.execute(
            "DELETE FROM frames WHERE image_sha256 = ?",
            (image_sha256,),
        )
        conn.execute(
            "DELETE FROM images WHERE image_sha256 = ?",
            (image_sha256,),
        )
        conn.execute(
            """
            INSERT INTO images (
                image_name, image_sha256, image_size, frame_count, processed_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (image_name, image_sha256, image_size, len(frame_list), now_iso),
        )
        conn.executemany(
            """
            INSERT INTO frames (
                image_name, image_sha256, frame_index, camera, channel,
                sequence, frame_type, frame_type_name, header_size,
                carved_size, offset, timestamp_raw, timestamp_iso,
                has_footer, output_path
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    image_name,
                    image_sha256,
                    f.frame_index,
                    f.camera,
                    f.channel,
                    f.sequence,
                    f"0x{f.frame_type:02X}",
                    f.frame_type_name,
                    f.header_size,
                    f.carved_size,
                    f.offset,
                    f.timestamp_raw,
                    f.timestamp_iso,
                    int(f.has_footer),
                    f.output_path,
                )
                for f in frame_list
            ],
        )
