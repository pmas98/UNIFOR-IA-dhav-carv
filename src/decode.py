def decode_dhav_timestamp(ts: int) -> str:
    year = ((ts >> 26) & 0x3F) + 2000
    month = (ts >> 22) & 0x0F
    day = (ts >> 17) & 0x1F
    hour = (ts >> 12) & 0x1F
    minute = (ts >> 6) & 0x3F
    second = ts & 0x3F
    return f"{year:04d}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}"