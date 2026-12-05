import mmap
import struct
import time
from pathlib import Path

from src.decode import decode_dhav_timestamp
from src.schema import FRAME_TYPE_NAMES, DhavFrame, FrameHeader

SIGNATURE_HEADER = b"DHAV"
SIGNATURE_FOOTER = b"dhav"

HEADER_STRUCT = struct.Struct("<4sBBBBIIIHBB")
HEADER_SIZE = HEADER_STRUCT.size  # 24 bytes
FOOTER_SIZE = 8


def strip_footer(frame_bytes: bytes) -> tuple[bytes, bool]:
    if len(frame_bytes) >= FOOTER_SIZE and frame_bytes[-FOOTER_SIZE:-4] == SIGNATURE_FOOTER:
        return frame_bytes[:-FOOTER_SIZE], True
    if len(frame_bytes) >= 4 and frame_bytes[-4:] == SIGNATURE_FOOTER:
        return frame_bytes[:-4], True
    return frame_bytes, False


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

                (
                    _magic,
                    ftype,
                    subtype,
                    channel,
                    _subseq,
                    sequence,
                    header_size,
                    ts_raw,
                    _ms,
                    ext_len,
                    _checksum,
                ) = HEADER_STRUCT.unpack_from(mm, start)

                frames.append(
                    FrameHeader(
                        start,
                        ftype,
                        subtype,
                        channel,
                        channel + 1,
                        sequence,
                        header_size,
                        ts_raw,
                        ext_len,
                    )
                )
    return frames, time.perf_counter() - t0


def save_frames(
    headers: list[FrameHeader],
    image_path: Path,
    output_dir: Path,
) -> list[DhavFrame]:
    output_dir.mkdir(parents=True, exist_ok=True)
    carved: list[DhavFrame] = []

    with image_path.open("rb") as fh, mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        file_size = len(mm)

        for idx, f in enumerate(headers):
            next_offset = headers[idx + 1].offset if idx + 1 < len(headers) else file_size

            # Regra 1 e 2: usa header_size quando faz sentido, sem ultrapassar próxima DHAV nem EOF
            if f.header_size >= HEADER_SIZE:
                end = min(f.offset + f.header_size, next_offset, file_size)
            else:
                end = min(next_offset, file_size)

            # Regra 3: remove o rodapé 'dhav' caso esteja presente
            clean_bytes, has_footer = strip_footer(mm[f.offset:end])

            cam_dir = output_dir / f"camera_{f.camera:02d}"
            cam_dir.mkdir(parents=True, exist_ok=True)

            filename = f"frame_{idx:04d}_seq_{f.sequence:06d}_0x{f.ftype:02X}.dhav"
            frame_path = cam_dir / filename
            frame_path.write_bytes(clean_bytes)

            carved.append(
                DhavFrame(
                    frame_index=idx,
                    offset=f.offset,
                    frame_type=f.ftype,
                    frame_type_name=FRAME_TYPE_NAMES.get(
                        f.ftype, f"Desconhecido (0x{f.ftype:02X})"
                    ),
                    subtype=f.subtype,
                    channel=f.channel,
                    camera=f.camera,
                    sequence=f.sequence,
                    header_size=f.header_size,
                    carved_size=len(clean_bytes),
                    ext_len=f.ext_len,
                    timestamp_raw=f.ts_raw,
                    timestamp_iso=decode_dhav_timestamp(f.ts_raw),
                    has_footer=has_footer,
                    output_path=str(frame_path),
                )
            )

    return carved
