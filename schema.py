
from typing import NamedTuple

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
