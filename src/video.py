import shutil
import struct
import subprocess
from pathlib import Path

from src.scan import FOOTER_SIZE, HEADER_SIZE, SIGNATURE_FOOTER
from src.schema import DhavFrame

VIDEO_FRAME_TYPES = (0xFD, 0xFC)


def find_ffmpeg() -> Path | None:
    found = shutil.which("ffmpeg")
    if found:
        return Path(found)

    common_paths = [
        Path(r"C:\Program Files\ShareX\ffmpeg.exe"),
        Path(r"C:\Program Files\Krita (x64)\bin\ffmpeg.exe"),
        Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
    ]
    for candidate in common_paths:
        if candidate.is_file():
            return candidate
    return None


def assemble_videos(
    frames: list[DhavFrame],
    video_dir: Path,
    fps: int = 10,
) -> dict[int, dict[str, str | int]]:
    video_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_path = find_ffmpeg()

    by_camera: dict[int, list[DhavFrame]] = {}
    for f in frames:
        if f.frame_type in VIDEO_FRAME_TYPES:
            by_camera.setdefault(f.camera, []).append(f)

    results: dict[int, dict[str, str | int]] = {}

    for camera in sorted(by_camera):
        cam_frames = sorted(
            by_camera[camera],
            key=lambda x: (x.sequence, x.timestamp_raw, x.offset),
        )
        first_key_idx = next(
            (i for i, f in enumerate(cam_frames) if f.frame_type == 0xFD),
            0,
        )
        usable = cam_frames[first_key_idx:]

        h264_path = video_dir / f"camera_{camera:02d}.h264"
        dav_path = video_dir / f"camera_{camera:02d}.dav"
        mp4_path = video_dir / f"camera_{camera:02d}.mp4"

        h264_chunks: list[bytes] = []
        dav_chunks: list[bytes] = []

        for f in usable:
            raw = Path(f.output_path).read_bytes()
            payload_offset = HEADER_SIZE + f.ext_len
            if payload_offset < len(raw):
                h264_chunks.append(raw[payload_offset:])

            rebuilt_footer = SIGNATURE_FOOTER + struct.pack("<I", len(raw) + FOOTER_SIZE)
            dav_chunks.append(raw + rebuilt_footer)

        h264_path.write_bytes(b"".join(h264_chunks))
        dav_path.write_bytes(b"".join(dav_chunks))

        info: dict[str, str | int] = {
            "total": len(cam_frames),
            "used": len(usable),
            "status": "ffmpeg não encontrado (.h264 e .dav gerados)",
        }

        if ffmpeg_path is not None and h264_path.stat().st_size > 0:
            cmd = [
                str(ffmpeg_path),
                "-y",
                "-loglevel",
                "error",
                "-r",
                str(fps),
                "-f",
                "h264",
                "-i",
                str(h264_path),
                "-c:v",
                "copy",
                str(mp4_path),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0 and mp4_path.is_file():
                info["status"] = "ok"
                info["mp4_size"] = mp4_path.stat().st_size
                info["mp4_path"] = str(mp4_path)
            else:
                info["status"] = f"erro ffmpeg: {proc.stderr.strip()}"

        results[camera] = info

    return results
