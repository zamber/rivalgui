"""Sensei LCD bitmap helpers (128x32, 1bpp, four 8-pixel pages, LSB first)."""

from __future__ import annotations

from PIL import Image

WIDTH = 128
HEIGHT = 32
SIZE = WIDTH * HEIGHT // 8  # 512 bytes


def decode_bitmap(data: bytes) -> Image.Image:
    """Decode raw 512-byte LCD data into a 128x32 grayscale PIL image."""
    data = bytes(data)
    if len(data) < SIZE:
        data = data + bytes(SIZE - len(data))
    active = set()
    for y in range(HEIGHT):
        page = (y // 8) * WIDTH
        bit = 1 << (y % 8)
        for x in range(WIDTH):
            if data[page + x] & bit:
                active.add((x, y))
    img = Image.new("L", (WIDTH, HEIGHT), 0)
    px = img.load()
    for x, y in active:
        px[x, y] = 255
    return img


def encode_image(image: Image.Image) -> bytes:
    """Encode a PIL image into raw 512-byte LCD data (pixels > 127 are on)."""
    img = image.convert("L").resize((WIDTH, HEIGHT), Image.Resampling.NEAREST)
    px = img.load()
    out = bytearray(SIZE)
    for y in range(HEIGHT):
        page = (y // 8) * WIDTH
        bit = 1 << (y % 8)
        for x in range(WIDTH):
            if px[x, y] > 127:
                out[page + x] |= bit
    return bytes(out)


def decode_base64_bitmap(text: str) -> Image.Image:
    import base64

    return decode_bitmap(base64.b64decode(text))


def editor_value_to_bytes(value) -> bytes | None:
    """Convert a Gradio ImageEditor value (dict or PIL image) to 512 bytes."""
    if value is None:
        return None
    image = None
    if isinstance(value, dict):
        image = value.get("composite") or value.get("background")
    else:
        image = value
    if image is None:
        return None
    if isinstance(image, str):
        image = Image.open(image)
    if not isinstance(image, Image.Image):
        return None
    if image.mode == "RGBA":
        rgba = image
        background = Image.new("RGBA", rgba.size, (0, 0, 0, 255))
        image = Image.alpha_composite(background, rgba)
    elif image.mode not in ("L", "RGB"):
        image = image.convert("RGB")
    return encode_image(image)


def blank_image() -> Image.Image:
    return Image.new("L", (WIDTH, HEIGHT), 0)
