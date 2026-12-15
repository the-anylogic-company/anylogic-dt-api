#!/usr/bin/env python3
"""Portable live-window screenshot capture for AnyLogic simulation & experiment windows.

Pure Python 3 standard library (uses Pillow when installed, otherwise a built-in
stdlib PNG encoder). On Windows, captures the target Chromium/AnyLogic presentation
window via Win32 PrintWindow(PW_RENDERFULLCONTENT) — works even when the window is
occluded by other windows or triggered from inside the AnyLogic simulation JVM.

Usage:
  python capture_window.py "<window title substring>" out.png
  python capture_window.py --list
"""

from __future__ import annotations

import argparse
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path


def _write_png_stdlib(out_path: Path, width: int, height: int, bgra_bytes: bytes) -> None:
    """Encode a 32-bit top-down BGRA buffer to an RGB PNG using Python stdlib only."""
    stride = width * 4
    raw_rows = bytearray()
    for y in range(height):
        raw_rows.append(0)  # PNG filter type 0 (None)
        row = bgra_bytes[y * stride : (y + 1) * stride]
        rgb = bytearray(width * 3)
        rgb[0::3] = row[2::4]  # R
        rgb[1::3] = row[1::4]  # G
        rgb[2::3] = row[0::4]  # B
        raw_rows.extend(rgb)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw_rows), level=6))
        + chunk(b"IEND", b"")
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(png)


def _list_windows_win32(min_w: int = 400, min_h: int = 300) -> list[tuple[int, str, int, int]]:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

    results: list[tuple[int, str, int, int]] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def enum_cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w, h = rect.right - rect.left, rect.bottom - rect.top
        if w >= min_w and h >= min_h:
            results.append((hwnd, buf.value, w, h))
        return True

    user32.EnumWindows(enum_cb, 0)
    return results


def _capture_hwnd_win32(hwnd: int, w: int, h: int, out_path: Path) -> None:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32

    hwnd_dc = user32.GetWindowDC(hwnd)
    mem_dc = gdi32.CreateCompatibleDC(hwnd_dc)
    bmp = gdi32.CreateCompatibleBitmap(hwnd_dc, w, h)
    old_bmp = gdi32.SelectObject(mem_dc, bmp)
    try:
        # Flag 2 = PW_RENDERFULLCONTENT (captures Chromium/WebGL/3D reliably); fallback to 0
        if not user32.PrintWindow(hwnd, mem_dc, 2):
            user32.PrintWindow(hwnd, mem_dc, 0)

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = w
        bmi.biHeight = -h  # top-down DIB
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0  # BI_RGB

        buf = ctypes.create_string_buffer(w * h * 4)
        gdi32.GetDIBits(mem_dc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
        raw = buf.raw
    finally:
        gdi32.SelectObject(mem_dc, old_bmp)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(hwnd, hwnd_dc)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image  # type: ignore

        img = Image.frombuffer("RGBA", (w, h), raw, "raw", "BGRA", 0, 1).convert("RGB")
        img.save(out_path)
    except ImportError:
        _write_png_stdlib(out_path, w, h, raw)


def capture_by_title(title_substring: str, out_path: str | Path, min_w: int = 600, min_h: int = 400) -> str:
    """Capture the first visible window whose title contains title_substring.

    Returns the matched window title. Raises RuntimeError if no window matches.
    """
    out = Path(out_path)
    needle = title_substring.lower()

    if sys.platform == "win32":
        wins = _list_windows_win32(min_w=min_w, min_h=min_h)
        # Prefer AnyLogic presentation windows ("<Model> : <Exp> - AnyLogic" or "- AnyLogic")
        matches = [item for item in wins if needle in item[1].lower()]
        if not matches:
            avail = "\n  ".join(f"{t} ({w}x{h})" for _, t, w, h in wins) or "(none)"
            raise RuntimeError(f"No visible window matching {title_substring!r}. Visible:\n  {avail}")
        matches.sort(key=lambda item: ("anylogic" not in item[1].lower(), item[0]))
        hwnd, title, w, h = matches[0]
        _capture_hwnd_win32(hwnd, w, h, out)
        return title

    if sys.platform == "darwin":
        if not shutil.which("screencapture"):
            raise RuntimeError("macOS screencapture utility not found on PATH")
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["screencapture", "-x", str(out)], check=True)
        return f"screencapture ({title_substring})"

    # Linux (X11): try ImageMagick import or scrot
    out.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("xdotool") and shutil.which("import"):
        wid = subprocess.check_output(
            ["xdotool", "search", "--onlyvisible", "--name", title_substring], text=True
        ).splitlines()
        if not wid:
            raise RuntimeError(f"No visible X11 window matching {title_substring!r}")
        subprocess.run(["import", "-window", wid[0].strip(), str(out)], check=True)
        return f"x11:{wid[0].strip()}"
    if shutil.which("scrot"):
        subprocess.run(["scrot", str(out)], check=True)
        return f"scrot ({title_substring})"
    raise RuntimeError("Unsupported platform or missing capture tools (need xdotool+import or scrot on Linux)")


def java_capture_snippet(out_filename: str, title_substring: str, script_filename: str = "capture_window.py") -> str:
    """Return a Java snippet for temporary capture inside AnyLogic StartupCode/InitialSetupCode.

    Copy capture_window.py into the model folder temporarily as script_filename so the
    Java code uses only relative paths, and remove both the hook and temporary files
    before the final model save.
    """
    return (
        f'new ProcessBuilder("python", "{script_filename}", "{title_substring}", "{out_filename}")'
        '.redirectErrorStream(true).start().waitFor();'
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture a live AnyLogic simulation/experiment window to PNG.")
    parser.add_argument("--list", action="store_true", help="List visible top-level windows and exit.")
    parser.add_argument("title", nargs="?", help="Case-insensitive substring of the window title.")
    parser.add_argument("out", nargs="?", help="Output PNG file path.")
    parser.add_argument("--min-width", type=int, default=600)
    parser.add_argument("--min-height", type=int, default=400)
    args = parser.parse_args(argv)

    if args.list:
        if sys.platform != "win32":
            print("--list is currently implemented for Windows.", file=sys.stderr)
            return 1
        for hwnd, title, w, h in _list_windows_win32(min_w=args.min_width, min_h=args.min_height):
            print(f"{hwnd:#x}  {w}x{h}  {title}")
        return 0

    if not args.title or not args.out:
        parser.error("Provide <title> and <out>, or pass --list.")

    matched = capture_by_title(args.title, args.out, min_w=args.min_width, min_h=args.min_height)
    print(f"Captured {matched!r} -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
