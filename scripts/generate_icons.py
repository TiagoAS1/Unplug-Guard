"""Generate metadata-free app.png, 64x64 notification.png, and multi-resolution app.ico."""

from __future__ import annotations

from collections import deque
from pathlib import Path

from PIL import Image

ICON_SIZES: list[tuple[int, int]] = [
    (16, 16),
    (24, 24),
    (32, 32),
    (48, 48),
    (64, 64),
    (128, 128),
    (256, 256),
]

NOTIFICATION_ICON_SIZE: tuple[int, int] = (64, 64)
WHITE_THRESHOLD = 235
FAINT_ALPHA_THRESHOLD = 16


def _is_outer_background(pixel: tuple[int, int, int, int]) -> bool:
    r, g, b, a = pixel
    if a == 0:
        return True
    if a <= FAINT_ALPHA_THRESHOLD:
        return True
    return r >= WHITE_THRESHOLD and g >= WHITE_THRESHOLD and b >= WHITE_THRESHOLD


def _strip_metadata(image: Image.Image) -> Image.Image:
    """Copy raw RGBA pixels into a fresh image to drop ICC/gamma/chromaticity chunks."""
    rgba = image.convert("RGBA")
    clean = Image.new("RGBA", rgba.size)
    pixel_getter = getattr(rgba, "get_flattened_data", rgba.getdata)
    clean.putdata(list(pixel_getter()))
    return clean


def clean_outer_corners(image: Image.Image) -> tuple[Image.Image, int]:
    """Convert opaque white or faint-alpha outer corners to fully transparent (alpha=0).

    Uses a 4-connected flood-fill starting from the image corners so the interior
    of the rounded-square icon is never modified.
    """
    rgba = _strip_metadata(image)
    width, height = rgba.size
    pixels = rgba.load()

    corners = [
        (0, 0),
        (width - 1, 0),
        (0, height - 1),
        (width - 1, height - 1),
    ]

    visited: set[tuple[int, int]] = set()
    queue: deque[tuple[int, int]] = deque()

    for cx, cy in corners:
        if _is_outer_background(pixels[cx, cy]):
            visited.add((cx, cy))
            queue.append((cx, cy))

    if not queue:
        return rgba, 0

    cleared = 0
    while queue:
        x, y = queue.popleft()
        r, g, b, a = pixels[x, y]
        if a != 0:
            pixels[x, y] = (0, 0, 0, 0)
            cleared += 1

        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in visited:
                if _is_outer_background(pixels[nx, ny]):
                    visited.add((nx, ny))
                    queue.append((nx, ny))

    return rgba, cleared


def generate_icons(icons_dir: Path | None = None) -> tuple[Path, Path, Path]:
    """Clean app.png (stripping color profiles) and generate notification.png and app.ico."""
    repo_root = Path(__file__).resolve().parents[1]
    target_dir = icons_dir or (repo_root / "assets" / "icons")
    png_path = target_dir / "app.png"
    notification_path = target_dir / "notification.png"
    ico_path = target_dir / "app.ico"

    if not png_path.is_file():
        raise FileNotFoundError(f"Source icon not found: {png_path}")

    with Image.open(png_path) as src:
        cleaned, cleared_pixels = clean_outer_corners(src)

    # Save pure 8-bit RGBA PNG with zero embedded ICC/gamma/chromaticity metadata
    clean_img = _strip_metadata(cleaned)
    clean_img.save(png_path, format="PNG", optimize=True)
    print(
        f"[OK] Saved metadata-free PNG: {png_path} "
        f"({clean_img.size[0]}x{clean_img.size[1]}, cleared {cleared_pixels} outer pixels)"
    )

    # Generate dedicated 64x64 metadata-free PNG for Windows AUMID toast notifications
    notif_img = _strip_metadata(
        clean_img.resize(NOTIFICATION_ICON_SIZE, Image.Resampling.LANCZOS)
    )
    notif_img.save(notification_path, format="PNG", optimize=True)
    print(
        f"[OK] Generated notification PNG: {notification_path} "
        f"({notif_img.size[0]}x{notif_img.size[1]}, {notification_path.stat().st_size} bytes)"
    )

    # Pre-render each ICO size with LANCZOS from the metadata-free image
    base_256 = clean_img.resize((256, 256), Image.Resampling.LANCZOS)
    extra_frames = [
        clean_img.resize(sz, Image.Resampling.LANCZOS)
        for sz in ICON_SIZES
        if sz != (256, 256)
    ]
    base_256.save(
        ico_path,
        format="ICO",
        append_images=extra_frames,
    )

    with Image.open(ico_path) as verify_ico:
        embedded = sorted(verify_ico.info.get("sizes", set()))
    print(
        f"[OK] Generated ICO: {ico_path} "
        f"({ico_path.stat().st_size} bytes, sizes={embedded})"
    )
    return png_path, notification_path, ico_path


if __name__ == "__main__":
    generate_icons()
