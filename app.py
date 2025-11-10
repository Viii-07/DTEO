#!/usr/bin/env python3
"""
Infant Height Measurement (Python/OpenCV)
- Reference/Measure lines auto-hide after setting (only values remain)
- Prompt for reference length after drawing reference
- Shows Ref px + current Ref cm
- Keys: A=29.7cm quick set, E=enter ref length, ?=help overlay
- Flip controls: H(horizontal), V(vertical)
- F11 toggles fullscreen (fit to screen)
"""

import cv2
import numpy as np
import os
from datetime import datetime

# ---------- CONFIG ----------
REF_CM = 29.7          # Default reference (A4 long edge)
OUTPUT_DIR = "."
TARGET_W, TARGET_H = 1280, 720
WINDOW_NAME = "Infant Height"
# ----------------------------

# Runtime state
ref_line = None          # (x1,y1,x2,y2) stored for math
meas_line = None         # (x1,y1,x2,y2) stored for math
show_ref_line = False    # auto-hide after set
show_meas_line = False   # auto-hide after set

drawing = False
mode = None              # 'ref' | 'meas' | None
pt1 = None
pt2 = None

frozen = False
frame_frozen = None
flip_vertical = False
flip_horizontal = False
show_help = True
fullscreen = False

# ---------- CAMERA SETUP ----------
def get_camera():
    """Try multiple backends and indexes for better Windows compatibility."""
    tried = []
    for backend in [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_V4L2, cv2.CAP_ANY]:
        for idx in range(3):
            cap = cv2.VideoCapture(idx, backend)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, TARGET_W)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, TARGET_H)
                print(f"[OK] Opened camera index {idx} using backend {backend}")
                return cap
            tried.append((idx, backend))
            cap.release()
    print("[ERROR] Could not open any camera. Close other apps or check permissions.")
    print("[Debug] Tried:", tried)
    return None

# ---------- HELPERS ----------
def line_len_px(line):
    if not line:
        return None
    x1, y1, x2, y2 = line
    return float(np.hypot(x2 - x1, y2 - y1))

def cm_per_px():
    if not ref_line:
        return None
    px = line_len_px(ref_line)
    if not px or px <= 0:
        return None
    return REF_CM / px

def prompt_ref_length():
    """Ask user to type the actual reference length (cm)."""
    global REF_CM
    try:
        s = input(f"Enter reference length in cm (current {REF_CM:.2f}): ").strip()
        if s:
            REF_CM = max(0.1, float(s))
            print(f"[Ref] Using {REF_CM:.2f} cm")
    except Exception:
        print("[Ref] Invalid number; keeping current value.")

def on_mouse(event, x, y, flags, param):
    global drawing, pt1, pt2, ref_line, meas_line, mode
    global show_ref_line, show_meas_line
    if event == cv2.EVENT_LBUTTONDOWN:
        drawing = True
        pt1 = (x, y)
        pt2 = (x, y)
    elif event == cv2.EVENT_MOUSEMOVE and drawing:
        pt2 = (x, y)
    elif event == cv2.EVENT_LBUTTONUP and drawing:
        drawing = False
        pt2 = (x, y)
        if mode == 'ref':
            candidate = (*pt1, *pt2)
            rpx = line_len_px(candidate)
            if rpx is None or rpx < 10:
                print("[Ref] Line too short. Draw along a longer edge of the known object.")
            else:
                ref_line = candidate
                print(f"[Ref] Reference line set. Pixels={rpx:.1f}")
                prompt_ref_length()
                show_ref_line = False      # HIDE after setting
        elif mode == 'meas':
            meas_line = (*pt1, *pt2)
            print("[Meas] Measurement line set.")
            show_meas_line = False         # HIDE after setting

def draw_line(img, line, color, dash=False):
    if not line:
        return
    x1, y1, x2, y2 = map(int, line)
    if dash:
        length = int(np.hypot(x2 - x1, y2 - y1))
        for i in range(0, max(1, length), 12):
            t1 = i / max(1, length)
            t2 = min(1, (i + 6) / max(1, length))
            xi1 = int(x1 + (x2 - x1) * t1)
            yi1 = int(y1 + (y2 - y1) * t1)
            xi2 = int(x1 + (x2 - x1) * t2)
            yi2 = int(y1 + (y2 - y1) * t2)
            cv2.line(img, (xi1, yi1), (xi2, yi2), color, 2)
    else:
        cv2.line(img, (x1, y1), (x2, y2), color, 2)

def save_snapshot(frame):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, f"infant_height_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
    cv2.imwrite(path, frame)
    print(f"[Saved] Snapshot: {path}")

def draw_help_overlay(img):
    lines = [
        "Keys:",
        "  R  set reference (draw along known object)",
        "  M  measure (draw head->foot)",
        "  E  enter reference length (cm)    A  A4=29.7 cm",
        "  + / -  fine-tune reference cm",
        "  H  flip horizontal     V  flip vertical",
        "  F  freeze/unfreeze     S  snapshot     C  clear",
        "  F11  fullscreen toggle (fit)     ?  toggle this help",
        "  Q/ESC  quit",
    ]
    x, y = 10, 30
    for i, t in enumerate(lines):
        cv2.putText(img, t, (x, y + i * 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (230, 230, 255), 1, cv2.LINE_AA)

def toggle_fullscreen():
    global fullscreen
    fullscreen = not fullscreen
    cv2.setWindowProperty(
        WINDOW_NAME,
        cv2.WND_PROP_FULLSCREEN,
        cv2.WINDOW_FULLSCREEN if fullscreen else cv2.WINDOW_NORMAL
    )

# ---------- MAIN ----------
def main():
    global frozen, frame_frozen, REF_CM, mode
    global flip_horizontal, flip_vertical, ref_line, meas_line, show_help
    global show_ref_line, show_meas_line

    cap = get_camera()
    if cap is None:
        return

    # Use waitKeyEx if available to catch F11
    use_waitkey_ex = hasattr(cv2, "waitKeyEx")

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW_NAME, TARGET_W, TARGET_H)
    cv2.setMouseCallback(WINDOW_NAME, on_mouse)

    while True:
        ret, frame = cap.read()
        if not ret:
            print("[Error] Failed to grab frame from camera.")
            break

        # ---- Apply flips ----
        if flip_vertical and flip_horizontal:
            frame = cv2.flip(frame, -1)
        elif flip_vertical:
            frame = cv2.flip(frame, 0)
        elif flip_horizontal:
            frame = cv2.flip(frame, 1)

        # ---- Freeze logic ----
        if frozen:
            if frame_frozen is None:
                frame_frozen = frame.copy()
            draw = frame_frozen.copy()
        else:
            frame_frozen = None
            draw = frame.copy()

        # ---- Live preview line while dragging only ----
        if drawing and pt1 and pt2:
            # During drag we always show the preview
            draw_line(draw, (*pt1, *pt2), (0, 255, 255) if mode == 'ref' else (0, 255, 0))

        # After set: lines are hidden; set these True if you ever want to re-show
        if show_ref_line and ref_line:
            draw_line(draw, ref_line, (0, 255, 255), dash=True)
        if show_meas_line and meas_line:
            draw_line(draw, meas_line, (0, 255, 0), dash=False)

        # ---- Overlays ----
        cpp = cm_per_px()
        h, w = draw.shape[:2]

        if cpp:
            cv2.putText(draw, f"Scale: {cpp:.4f} cm/px", (10, h - 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 0), 2)
        else:
            cv2.putText(draw, "Scale: ??? (set reference)", (10, h - 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 0), 2)

        # Show reference diagnostics even if line is hidden
        if ref_line:
            rpx = line_len_px(ref_line)
            cv2.putText(draw, f"Ref px: {rpx:.1f}   Ref cm: {REF_CM:.2f}",
                        (10, h - 85), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (180, 255, 255), 2)

        # Show height even if measurement line is hidden
        if meas_line and cpp:
            px = line_len_px(meas_line)
            cm = px * cpp
            cv2.putText(draw, f"Height: {cm:.1f} cm", (10, h - 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.85, (0, 255, 0), 2)

        flip_info = f"Flip: {'V' if flip_vertical else ''}{'H' if flip_horizontal else ''}"
        cv2.putText(draw, flip_info or "Flip: None", (w - 220, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (180, 180, 255), 1)

        if show_help:
            draw_help_overlay(draw)

        cv2.imshow(WINDOW_NAME, draw)
        key = (cv2.waitKeyEx(1) if use_waitkey_ex else cv2.waitKey(1)) & 0xFFFFFFFF

        # ---- Key Controls ----
        if key in [27, ord('q'), ord('Q')]:
            break
        elif key in [ord('r'), ord('R')]:
            mode = 'ref'
            # while setting, show the preview; once set, it hides automatically
            print("[Mode] Set reference")
        elif key in [ord('m'), ord('M')]:
            mode = 'meas'
            print("[Mode] Manual measure")
        elif key in [ord('f'), ord('F')]:
            frozen = not frozen
            print(f"[Freeze] {'ON' if frozen else 'OFF'}")
        elif key in [ord('c'), ord('C')]:
            ref_line = None
            meas_line = None
            print("[Clear] Cleared all lines and values.")
        elif key in [ord('s'), ord('S')]:
            save_snapshot(draw)
        elif key in [ord('+'), ord('=')]:
            REF_CM += 0.1
            print(f"[Ref] {REF_CM:.2f} cm")
        elif key in [ord('-'), ord('_')]:
            REF_CM = max(0.1, REF_CM - 0.1)
            print(f"[Ref] {REF_CM:.2f} cm")
        elif key in [ord('h'), ord('H')]:
            flip_horizontal = not flip_horizontal
            print(f"[Flip] Horizontal: {'ON' if flip_horizontal else 'OFF'}")
        elif key in [ord('v'), ord('V')]:
            flip_vertical = not flip_vertical
            print(f"[Flip] Vertical: {'ON' if flip_vertical else 'OFF'}")
        elif key in [ord('a'), ord('A')]:
            REF_CM = 29.7
            print("[Ref] Quick set: A4 = 29.70 cm")
        elif key in [ord('e'), ord('E')]:
            prompt_ref_length()
        elif use_waitkey_ex and key == 0x7A:  # VK_F11
            toggle_fullscreen()
            print(f"[View] Fullscreen: {'ON' if fullscreen else 'OFF'}")
        elif not use_waitkey_ex and key == ord('z'):  # fallback toggle
            toggle_fullscreen()
            print(f"[View] Fullscreen: {'ON' if fullscreen else 'OFF'}")
        elif key in [ord('?')]:
            show_help = not show_help

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
