"""Capture the Nostradamus game window at native (physical) resolution.

Usage: python capture_game.py <out.png> [--window]
Default captures the client area only; --window includes the frame.
Also prints the current display mode of the primary monitor.
"""
import ctypes
import sys
from ctypes import wintypes

from PIL import ImageGrab

user32 = ctypes.windll.user32
user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2

TITLE_PREFIX = "Great Secrets: Nostradamus"


def find_window():
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        n = user32.GetWindowTextLengthW(hwnd)
        if n and user32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value.startswith(TITLE_PREFIX):
                found.append(hwnd)
        return True

    user32.EnumWindows(cb, 0)
    return found[0] if found else None


class DEVMODEW(ctypes.Structure):
    _fields_ = [("dmDeviceName", wintypes.WCHAR * 32), ("dmSpecVersion", wintypes.WORD),
                ("dmDriverVersion", wintypes.WORD), ("dmSize", wintypes.WORD),
                ("dmDriverExtra", wintypes.WORD), ("dmFields", wintypes.DWORD),
                ("dmPositionX", wintypes.LONG), ("dmPositionY", wintypes.LONG),
                ("dmDisplayOrientation", wintypes.DWORD), ("dmDisplayFixedOutput", wintypes.DWORD),
                ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short),
                ("dmYResolution", ctypes.c_short), ("dmTTOption", ctypes.c_short),
                ("dmCollate", ctypes.c_short), ("dmFormName", wintypes.WCHAR * 32),
                ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
                ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD),
                ("dmDisplayFlags", wintypes.DWORD), ("dmDisplayFrequency", wintypes.DWORD),
                ("rest", ctypes.c_byte * 64)]


def display_mode():
    dm = DEVMODEW()
    dm.dmSize = ctypes.sizeof(DEVMODEW)
    user32.EnumDisplaySettingsW(None, -1, ctypes.byref(dm))
    return dm.dmPelsWidth, dm.dmPelsHeight


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else None
    whole = "--window" in sys.argv
    hwnd = find_window()
    print("display mode:", "%dx%d" % display_mode())
    if not hwnd:
        print("game window not found")
        sys.exit(1)
    if "--focus" in sys.argv:
        import time
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.keybd_event(0x12, 0, 0, 0)
        user32.SetForegroundWindow(hwnd)
        user32.keybd_event(0x12, 0, 2, 0)
        time.sleep(3)
        print("focused; display mode:", "%dx%d" % display_mode())
    if user32.IsIconic(hwnd):
        print("window is minimized")
        sys.exit(2)
    rect = wintypes.RECT()
    if whole:
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        box = (rect.left, rect.top, rect.right, rect.bottom)
    else:
        user32.GetClientRect(hwnd, ctypes.byref(rect))
        pt = wintypes.POINT(0, 0)
        user32.ClientToScreen(hwnd, ctypes.byref(pt))
        box = (pt.x, pt.y, pt.x + rect.right, pt.y + rect.bottom)
    print("hwnd=%#x box=%s size=%dx%d fg=%s" % (hwnd, box, box[2] - box[0], box[3] - box[1],
                                               user32.GetForegroundWindow() == hwnd))
    if out:
        img = ImageGrab.grab(bbox=box, all_screens=True)
        img.save(out)
        print("saved", out, img.size)


if __name__ == "__main__":
    main()
