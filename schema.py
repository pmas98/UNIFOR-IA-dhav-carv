
from typing import NamedTuple
from dataclasses import dataclass

FRAME_TYPE_NAMES = {
    0xFD: "I-frame (Keyframe)",
    0xFC: "P-frame (Dependent)",
    0xF1: "Metadata/Text",
    0xF0: "Audio",
}

class FrameHeader(NamedTuple):
    offset: int
    ftype: int
    subtype: int
    channel: int
    camera: int
    sequence: int
    header_size: int
    ts_raw: int
    ext_len: int

@dataclass(frozen=True)
class DhavFrame:
    frame_index: int
    offset: int
    frame_type: int
    frame_type_name: str
    subtype: int
    channel: int
    camera: int
    sequence: int
    header_size: int
    carved_size: int
    ext_len: int
    timestamp_raw: int
    timestamp_iso: str
    has_footer: bool
    output_path: str