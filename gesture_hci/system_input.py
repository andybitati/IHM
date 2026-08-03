from __future__ import annotations

import ctypes
import sys
import time


if sys.platform == "win32":
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    INPUT_MOUSE = 0
    INPUT_KEYBOARD = 1
    KEYEVENTF_KEYUP = 0x0002
    MOUSEEVENTF_WHEEL = 0x0800
    VK_CONTROL = 0x11
    VK_LEFT = 0x25
    VK_RIGHT = 0x27
    WHEEL_DELTA = 120

    ULONG_PTR = ctypes.POINTER(ctypes.c_ulong)

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = (
            ("dx", ctypes.c_long),
            ("dy", ctypes.c_long),
            ("mouseData", ctypes.c_ulong),
            ("dwFlags", ctypes.c_ulong),
            ("time", ctypes.c_ulong),
            ("dwExtraInfo", ULONG_PTR),
        )

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = (
            ("wVk", ctypes.c_ushort),
            ("wScan", ctypes.c_ushort),
            ("dwFlags", ctypes.c_ulong),
            ("time", ctypes.c_ulong),
            ("dwExtraInfo", ULONG_PTR),
        )

    class INPUT_UNION(ctypes.Union):
        _fields_ = (("mi", MOUSEINPUT), ("ki", KEYBDINPUT))

    class INPUT(ctypes.Structure):
        _fields_ = (("type", ctypes.c_ulong), ("union", INPUT_UNION))


class SystemInputController:
    def __init__(self) -> None:
        if sys.platform != "win32":
            raise RuntimeError("Le controle systeme est disponible uniquement sur Windows.")

    def zoom_in(self) -> None:
        self._ctrl_wheel(WHEEL_DELTA)

    def zoom_out(self) -> None:
        self._ctrl_wheel(-WHEEL_DELTA)

    def scroll_up(self, steps: int = 1) -> None:
        self._wheel(max(1, steps) * WHEEL_DELTA // 2)

    def scroll_down(self, steps: int = 1) -> None:
        self._wheel(-(max(1, steps) * WHEEL_DELTA // 2))

    def next_page(self) -> None:
        self._key(VK_RIGHT)

    def previous_page(self) -> None:
        self._key(VK_LEFT)

    def _ctrl_wheel(self, delta: int) -> None:
        self._key_down(VK_CONTROL)
        time.sleep(0.01)
        self._wheel(delta)
        time.sleep(0.01)
        self._key_up(VK_CONTROL)

    def _key(self, key_code: int) -> None:
        self._key_down(key_code)
        time.sleep(0.01)
        self._key_up(key_code)

    def _key_down(self, key_code: int) -> None:
        self._send(INPUT(INPUT_KEYBOARD, INPUT_UNION(ki=KEYBDINPUT(key_code, 0, 0, 0, None))))

    def _key_up(self, key_code: int) -> None:
        self._send(
            INPUT(
                INPUT_KEYBOARD,
                INPUT_UNION(ki=KEYBDINPUT(key_code, 0, KEYEVENTF_KEYUP, 0, None)),
            )
        )

    def _wheel(self, delta: int) -> None:
        self._send(
            INPUT(
                INPUT_MOUSE,
                INPUT_UNION(mi=MOUSEINPUT(0, 0, delta, MOUSEEVENTF_WHEEL, 0, None)),
            )
        )

    def _send(self, *inputs: INPUT) -> None:
        sent = user32.SendInput(len(inputs), (INPUT * len(inputs))(*inputs), ctypes.sizeof(INPUT))
        if sent != len(inputs):
            raise ctypes.WinError(ctypes.get_last_error())
