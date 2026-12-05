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

def save_frames(frames, image_path: Path, output_dir: Path) -> int:
    salvos = tam_invalido = alem_do_fim = sem_trailer = 0

    with image_path.open("rb") as fh, mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        for frame_idx, f in enumerate(frames):
            end = f.offset + f.header_size

            if f.header_size < 32:
                tam_invalido += 1
                continue
            if end > len(mm):
                alem_do_fim += 1
                continue
            if mm[end - 8:end - 4] != b"dhav":
                sem_trailer += 1
                continue

            cam_dir = output_dir / f"camera_{f.camera:02d}"
            cam_dir.mkdir(parents=True, exist_ok=True)
            filename = f"frame_{frame_idx:04d}_seq_{f.sequence:06d}_0x{f.ftype:02X}.dhav"
            (cam_dir / filename).write_bytes(mm[f.offset:end])
            salvos += 1

    print(f"Salvos: {salvos} | tamanho inválido: {tam_invalido} | "
          f"além do fim: {alem_do_fim} | sem trailer: {sem_trailer}")
    print(f"Pasta de saída: {output_dir.resolve()}")
    return salvos