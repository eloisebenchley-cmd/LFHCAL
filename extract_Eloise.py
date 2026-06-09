import cv2
import numpy as np
import os
import glob
import pickle
import math
from concurrent.futures import ThreadPoolExecutor, as_completed
import multiprocessing
import Report_writing
import local_path
import json

Date = ""
Run_num = ""
PIXELS_PER_MM = 21.02
DEBUG = False

MIN_SPAN_PX = 600

EROSION_KERNEL_SIZE = 3
EROSION_ITERATIONS  = 1

SPAN_PERCENTILE = 88
INNER_SUPPRESS_RADIUS_PX = 0
BRIGHT_THRESHOLD = 0

DIMPLE_CROP_HALF = 300
master = local_path.get_local_path() + "/master_doc.json"
with open(master, "r") as f:
    constants = json.load(f)

preview = constants["previews"]
if preview == 0:
    MAKE_PREVIEWS = True
else:
    MAKE_PREVIEWS = False

def testing(folder_path):
    print(folder_path)


def log(msg):
    if DEBUG:
        print("[DEBUG]", msg)


def get_tile_info_from_path(path):
    tail = path.split("tile")[1]
    num  = tail.split("_")[0]
    base = path.split("run00")[0]
    return num, base


def read_img(path):
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(f"Could not load: {path}")
    return img


def rotate_image(img, angle, cx=None, cy=None, border_val=(0, 0, 0)):
    h, w = img.shape[:2]
    if cx is None:
        cx = w / 2
    if cy is None:
        cy = h / 2

    M     = cv2.getRotationMatrix2D((cx, cy), angle, 1.0)
    cos_a = abs(M[0, 0])
    sin_a = abs(M[0, 1])
    nw    = int(h * sin_a + w * cos_a)
    nh    = int(h * cos_a + w * sin_a)
    M[0, 2] += nw / 2 - cx
    M[1, 2] += nh / 2 - cy
    return cv2.warpAffine(img, M, (nw, nh), borderValue=border_val)


def resize_to_height(img, h):
    scale   = h / img.shape[0]
    resized = cv2.resize(img, (int(round(img.shape[1] * scale)),
                               int(round(img.shape[1] * scale))))
    if resized.shape[0] > h:
        resized = resized[:h, :]
    elif resized.shape[0] < h:
        pad     = np.zeros((h - resized.shape[0], resized.shape[1], 3),
                           dtype=resized.dtype)
        resized = np.vstack((resized, pad))
    return resized


def find_best(img):
    BLUR_KERNEL_SIZE = (5, 5)
    blurred  = cv2.GaussianBlur(img, BLUR_KERNEL_SIZE, 0)
    gray     = cv2.cvtColor(blurred, cv2.COLOR_BGR2GRAY)
    blurred  = cv2.GaussianBlur(gray, (5, 5), 0)
    threshBW = cv2.adaptiveThreshold(blurred, 255,
                                     cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                     cv2.THRESH_BINARY, 21, 1)
    threshBW = cv2.adaptiveThreshold(gray, 255,
                                     cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                     cv2.THRESH_BINARY, 11, 2)
    THRESHOLD_VALUE  = 15
    _, threshed_backup = cv2.threshold(gray, THRESHOLD_VALUE, 255,
                                       cv2.THRESH_BINARY)
    edges_adaptive = cv2.Canny(threshBW,       30, 75)
    edges_regular  = cv2.Canny(threshed_backup, 30, 75)
    if np.sum(edges_adaptive) > np.sum(edges_regular):
        edges         = edges_adaptive
        threshBW_final = threshBW
    else:
        edges         = edges_regular
        threshBW_final = threshed_backup
    if np.sum(edges) < 1000:
        print("Warning: Very few edges detected, trying more aggressive parameters")
        edges         = cv2.Canny(gray, 10, 30)
        threshBW_final = cv2.threshold(gray, 20, 255, cv2.THRESH_BINARY)[1]
    threshed = cv2.cvtColor(threshBW_final, cv2.COLOR_GRAY2BGR)
    return threshBW_final


def prepare_image(img):
    return cv2.GaussianBlur(img, (5, 5), 0)

def det_clipped(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    _, binary = cv2.threshold(gray, 0, 255,
                              cv2.THRESH_BINARY + cv2.THRESH_OTSU)


    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return 0.0
    largest = max(contours, key = cv2.contourArea)
    pts = largest.reshape(-1,2)
    h_img, w_img = img.shape[:2]
    touches_top = int(pts[:, 1].min()) <=1
    touches_bottom = int(pts[:, 1].max()) >= h_img -2
    if not touches_top and not touches_bottom:
        return 0.0

    rect = cv2.minAreaRect(largest)
    center, (rw,rh), angle = rect

    box = cv2.boxPoints(rect)
    if rw <rh:
        rw, rh = rh, rw
        angle += 90
    if angle >45:
        angle -= 90
    theta = abs(np.radians(angle))

    horiz_span = float(pts[:, 0].max() - pts[:, 0].min())
    true_side = horiz_span/ (np.cos(theta) + np.sin(theta))
    order = np.argsort(box[:, 1])
    top_corners = box[order[:2]]
    bot_corners = box[order[2:]]
    tb_vec = bot_corners.mean(axis = 0) - top_corners.mean(axis = 0)
    tb_len = np.linalg.norm(tb_vec)

    if tb_len <1: 
        return 0.0
    tb_unit = tb_vec/tb_len
    top_sorted = top_corners[np.argsort(top_corners[:, 0])]
    bot_sorted = bot_corners[np.argsort(bot_corners[:, 0])]

    if touches_bottom and not touches_top:
        true_bot = top_sorted + true_side *tb_unit
        overhang = float(true_bot[:, 1].max()) - h_img
        return float(overhang) if overhang > 0 else 0.0
    elif touches_top and not touches_bottom:
        true_top = bot_sorted - true_side* tb_unit
        overhang = -float(true_top[:, 1].min())
        return -float(overhang) if overhang > 0 else 0.0
    else:
        return 0.0
    
   


def getDimensions(path, preview=MAKE_PREVIEWS, save_crop=False, crop_margin=10):

    img_raw = read_img(path)                        # step 1: original
    img     = prepare_image(img_raw)                # step 2: blurred
    gray    = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) # step 3: grayscale

    _, binary = cv2.threshold(gray, 0, 255,
                              cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    binary_otsu = binary.copy()                     # step 4: Otsu threshold

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN,  kernel)
    binary_morph = binary.copy()                    # step 5: after morphology

    if EROSION_ITERATIONS > 0:
        ek     = cv2.getStructuringElement(cv2.MORPH_RECT,
                                           (EROSION_KERNEL_SIZE,
                                            EROSION_KERNEL_SIZE))
        binary = cv2.erode(binary, ek, iterations=EROSION_ITERATIONS)
    binary_eroded = binary.copy()                   # step 6: after erosion

    # ------------------------------------------------------------------ #
    # INNER SUPPRESSION: prevents interior features (dimple, dirt,
    # reflections) from polluting the contour fit.
    # ------------------------------------------------------------------ #
    contours_raw, _   = cv2.findContours(binary, cv2.RETR_EXTERNAL,
                                         cv2.CHAIN_APPROX_SIMPLE)
    binary_suppressed = binary.copy()
    suppress_center   = None

    contours, _ = cv2.findContours(binary_suppressed, cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        log("WARNING: No contours found after suppression")
        empty = np.array([], dtype=np.float32)
        return {"rotation": 0.0, "width_px": 0.0, "height_px": 0.0,
                "widths": empty, "heights": empty, "clipped": False}

    largest = max(contours, key=cv2.contourArea)
    area    = cv2.contourArea(largest)

    img_h, img_w = binary_suppressed.shape[:2]
    contour_pts  = largest.reshape(-1, 2)
    clipped = (
        int(contour_pts[:, 0].min()) <= 1 or
        int(contour_pts[:, 0].max()) >= img_w - 2 or
        int(contour_pts[:, 1].min()) <= 1 or
        int(contour_pts[:, 1].max()) >= img_h - 2
    )
    if clipped:
        log("WARNING: tile contour touches image boundary — "
            "tile may be partially out of frame")

    rect               = cv2.minAreaRect(largest)
    center, (rw, rh), angle = rect

    if rw < rh:
        rw, rh = rh, rw
        angle += 90
    if angle > 45:
        angle -= 90

    log(f"Detected rotation: {angle:.2f}°")
    log(f"minAreaRect: {rw:.1f} x {rh:.1f} px  "
        f"({rw/PIXELS_PER_MM:.2f} x {rh/PIXELS_PER_MM:.2f} mm)")

    # -- optional crop ----------------------------------------------------
    cropped_path = None
    if save_crop:
        box      = cv2.boxPoints(rect)
        box      = np.intp(box)
        x_coords = box[:, 0]
        y_coords = box[:, 1]
        x_min    = max(0, int(np.min(x_coords)) - crop_margin)
        x_max    = min(img.shape[1], int(np.max(x_coords)) + crop_margin)
        y_min    = max(0, int(np.min(y_coords)) - crop_margin)
        y_max    = min(img.shape[0], int(np.max(y_coords)) + crop_margin)
        cropped_img  = img[y_min:y_max, x_min:x_max]
        base_path    = path.replace("_bright.png", "_bright_cropped.png")
        cv2.imwrite(base_path, cropped_img)
        cropped_path = base_path
        log(f"Saved cropped image: {os.path.basename(base_path)} "
            f"({x_max-x_min}x{y_max-y_min} px)")

    tile_cx_orig = float(center[0])
    tile_cy_orig = float(center[1])

    rotated_bin = rotate_image(binary_suppressed, angle,
                               cx=tile_cx_orig, cy=tile_cy_orig,
                               border_val=(0, 0, 0))
    print(f"rotation angle: {angle}")

    # -- scan row/col edges -----------------------------------------------
    left_edges_list, right_edges_list = [], []
    top_edges_list,  bot_edges_list   = [], []
    for row in rotated_bin:
        nz = np.nonzero(row)[0]
        if len(nz) >= 2 and (int(nz[-1]) - int(nz[0])) > MIN_SPAN_PX:
            left_edges_list.append(int(nz[0]))
            right_edges_list.append(int(nz[-1]))

    for col in rotated_bin.T:
        nz = np.nonzero(col)[0]
        if len(nz) >= 2 and (int(nz[-1]) - int(nz[0])) > MIN_SPAN_PX:
            top_edges_list.append(int(nz[0]))
            bot_edges_list.append(int(nz[-1]))

    # -- span arrays ------------------------------------------------------
    widths_list  = [r - l for l, r in zip(left_edges_list,  right_edges_list)]
    heights_list = [b - t for t, b in zip(top_edges_list,   bot_edges_list)]

    widths_arr  = np.array(widths_list,  dtype=np.float32).flatten()
    heights_arr = np.array(heights_list, dtype=np.float32).flatten()

    # -- widths preview ---------------------------------------------------
    COLOR_A = (0, 60, 255)
    COLOR_B = (255, 180, 0)
    widths_preview = cv2.cvtColor(rotated_bin.copy(), cv2.COLOR_GRAY2BGR)
    row_indices = [r for r in range(rotated_bin.shape[0])
                   if len(np.nonzero(rotated_bin[r])[0]) >= 2
                   and (int(np.nonzero(rotated_bin[r])[0][-1]) -
                        int(np.nonzero(rotated_bin[r])[0][0])) > MIN_SPAN_PX]
    for i, (l, r) in enumerate(zip(left_edges_list, right_edges_list)):
        row   = row_indices[i] if i < len(row_indices) else i
        color = COLOR_A if i % 2 == 0 else COLOR_B
        cv2.line(widths_preview, (l, row), (r, row), color, 1)

    # -- lengths preview --------------------------------------------------
    lengths_preview = cv2.cvtColor(rotated_bin.copy(), cv2.COLOR_GRAY2BGR)
    col_indices = [c for c in range(rotated_bin.shape[1])
                   if len(np.nonzero(rotated_bin[:, c])[0]) >= 2
                   and (int(np.nonzero(rotated_bin[:, c])[0][-1]) -
                        int(np.nonzero(rotated_bin[:, c])[0][0])) > MIN_SPAN_PX]
    for i, (t, b) in enumerate(zip(top_edges_list, bot_edges_list)):
        col   = col_indices[i] if i < len(col_indices) else i
        color = COLOR_A if i % 2 == 0 else COLOR_B
        cv2.line(lengths_preview, (col, t), (col, b), color, 1)

    if widths_arr.size == 0 or heights_arr.size == 0:
        log("WARNING: No valid spans — falling back to minAreaRect values")
        widths_arr  = np.array([rw], dtype=np.float32)
        heights_arr = np.array([rh], dtype=np.float32)

    if len(widths_arr) < 50 or len(heights_arr) < 50:
        log(f"WARNING: very few spans collected "
            f"(n_w={len(widths_arr)}, n_h={len(heights_arr)}) — "
            f"tile may be clipped or de-rotation failed")

    width_px  = float(np.percentile(widths_arr,  SPAN_PERCENTILE))
    height_px = float(np.percentile(heights_arr, SPAN_PERCENTILE))

    log(f"Tile dimensions (p{SPAN_PERCENTILE}): "
        f"{width_px:.1f} x {height_px:.1f} px  "
        f"({width_px/PIXELS_PER_MM:.2f} x {height_px/PIXELS_PER_MM:.2f} mm)")

    # -- tile centre in rotated canvas ------------------------------------
    if left_edges_list and top_edges_list:
        tile_cx_rot = float(
            (np.median(left_edges_list) + np.median(right_edges_list)) / 2)
        tile_cy_rot = float(
            (np.median(top_edges_list)  + np.median(bot_edges_list))   / 2)
    else:
        tile_cx_rot = float(rotated_bin.shape[1]) / 2
        tile_cy_rot = float(rotated_bin.shape[0]) / 2

    rot_canvas_w = float(rotated_bin.shape[1])
    rot_canvas_h = float(rotated_bin.shape[0])
    orig_img_w   = float(img.shape[1])
    orig_img_h   = float(img.shape[0])

    data = {
        "rotation":      float(angle),
        "width_px":      width_px,
        "height_px":     height_px,
        "widths":        widths_arr,
        "heights":       heights_arr,
        "area":          float(area),
        "minAreaRect":   rect,
        "tile_cx_rot":   tile_cx_rot,
        "tile_cy_rot":   tile_cy_rot,
        "rot_canvas_w":  rot_canvas_w,
        "rot_canvas_h":  rot_canvas_h,
        "orig_img_w":    orig_img_w,
        "orig_img_h":    orig_img_h,
        "clipped":       clipped,
    }

    if cropped_path:
        data["cropped_path"] = cropped_path

    rotated_img = rotate_image(img, angle,
                               cx=tile_cx_orig, cy=tile_cy_orig)
    
    if preview:
        # ── annotated final panel (bounding box + label) ──────────────────
        panel_vis = rotated_img.copy()
        rotated_contours, _ = cv2.findContours(rotated_bin,
                                               cv2.RETR_EXTERNAL,
                                               cv2.CHAIN_APPROX_SIMPLE)
        if rotated_contours:
            rot_rect = cv2.minAreaRect(
                max(rotated_contours, key=cv2.contourArea))
            rot_box  = np.intp(cv2.boxPoints(rot_rect))
            cv2.drawContours(panel_vis, [rot_box], 0, (0, 255, 0), 3)

        w_mm  = width_px  / PIXELS_PER_MM
        h_mm  = height_px / PIXELS_PER_MM
        label = f"W:{w_mm:.2f}mm  H:{h_mm:.2f}mm  rot:{angle:.1f}deg"
        cv2.putText(panel_vis, label, (20, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 2,
                    cv2.LINE_AA)

        # ── helper: resize all panels to the same height ──────────────────
        PREV_H = 480

        def _to_bgr(src, lbl):
            """Convert gray or BGR src to a labelled BGR panel at PREV_H."""
            out = (cv2.cvtColor(src, cv2.COLOR_GRAY2BGR)
                   if src.ndim == 2 else src.copy())
            cv2.putText(out, lbl, (20, 55),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 2,
                        cv2.LINE_AA)
            h, w = out.shape[:2]
            scale = PREV_H / h
            return cv2.resize(out, (max(1, int(w * scale)), PREV_H))

        # ── build one panel per pipeline stage ────────────────────────────
        p1 = _to_bgr(img_raw,        "1. original")
        p2 = _to_bgr(img,            "2. blurred")
        p3 = _to_bgr(gray,           "3. grayscale")
        p4 = _to_bgr(binary_otsu,    "4. Otsu threshold")
        p5 = _to_bgr(binary_morph,   "5. morph close+open")
        p6 = _to_bgr(binary_eroded,  "6. eroded")
        p7 = _to_bgr(rotated_bin,    "7. rotated binary")
        p8 = _to_bgr(widths_preview, "8. width scan lines")
        p9 = _to_bgr(lengths_preview,"9. height scan lines")
        p10= _to_bgr(panel_vis,      "10. final + bbox")

        # ── lay out in two rows of 5 ──────────────────────────────────────
        row1 = np.hstack([p1,  p2,  p3,  p4,  p5])
        row2 = np.hstack([p6,  p7,  p8,  p9,  p10])

        # Pad narrower row to match the wider one
        if row1.shape[1] != row2.shape[1]:
            target_w = max(row1.shape[1], row2.shape[1])
            def _pad_row(row):
                pad = target_w - row.shape[1]
                if pad > 0:
                    row = np.hstack([row,
                                     np.zeros((row.shape[0], pad, 3),
                                              dtype=row.dtype)])
                return row
            row1 = _pad_row(row1)
            row2 = _pad_row(row2)

        total = np.vstack([row1, row2])

        data["preview"]         = total
        data["widths_preview"]  = widths_preview
        data["lengths_preview"] = lengths_preview

        info            = get_tile_info_from_path(path)
        hw_preview_path = (info[1] +
                           f"output/previews/tile{info[0]}_preview.png")
        rotated_path = (info[1]+ f"results/tile{info[0]}_rotated.png")
        cv2.imwrite(hw_preview_path, total)
        print(f"Saved dimensions preview: {hw_preview_path}")

    return data


def rotateImg_simple(img, angle):
    """Rotate img about its own centre, expanding canvas to avoid clipping."""
    (h, w) = img.shape[:2]
    M       = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
    abs_cos = abs(M[0, 0])
    abs_sin = abs(M[0, 1])
    new_w   = int(h * abs_sin + w * abs_cos)
    new_h   = int(h * abs_cos + w * abs_sin)
    M[0, 2] += new_w / 2 - w / 2
    M[1, 2] += new_h / 2 - h / 2
    return cv2.warpAffine(img, M, (new_w, new_h))


def _build_tile_mask(dark_rotated):
    """Return an eroded binary mask of the tile area from the dark image."""
    gray = cv2.cvtColor(dark_rotated, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, 10, 255, cv2.THRESH_BINARY)
    ek   = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (60, 60))
    return cv2.erode(mask, ek)


def _tile_center_from_mask(mask):
    """Return (cx, cy) as the midpoint of the mask bounding box."""
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        h, w = mask.shape[:2]
        return w // 2, h // 2
    return int((xs.min() + xs.max()) // 2), int((ys.min() + ys.max()) // 2)


def _prep_dark_for_hough(dark_rotated, tile_mask):

    blue = cv2.split(dark_rotated)[0]

    # Background subtraction — 101-px kernel captures the slow radial
    # illumination gradient without smearing the ~250 px dimple feature
    bg   = cv2.GaussianBlur(blue, (101, 101), 0)
    flat = cv2.subtract(blue, bg)          # dimple = local bright bump
    flat[tile_mask == 0] = 0

    clahe = cv2.createCLAHE(clipLimit=4.0, tileGridSize=(8, 8))
    enh   = clahe.apply(flat)
    enh[tile_mask == 0] = 0

    blurred = cv2.GaussianBlur(enh, (9, 9), 2)
    inv     = cv2.bitwise_not(blurred)     # dimple → dark circle for Hough
    inv[tile_mask == 0] = 128              # neutral outside tile

    return inv


def _make_pipeline_stage_panel(dark_b, flat, enh, inv,
                                tile_cx, tile_cy,
                                dimple_x, dimple_y, dimple_r,
                                cx0, cy0, crop_h, crop_w):

    PANEL_H = 480

    def _to_bgr_resized(gray, label, circle=True):
        out = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        # Tile centre — blue dot
        cv2.circle(out, (tile_cx, tile_cy), 8, (255, 0, 0), -1)
        # Known dimple location — cyan ring
        if circle and dimple_r > 0:
            cv2.circle(out, (int(dimple_x), int(dimple_y)),
                       int(dimple_r), (0, 255, 255), 3)
            cv2.circle(out, (int(dimple_x), int(dimple_y)),
                       5, (0, 255, 255), -1)
        # Label strip
        cv2.putText(out, label, (20, 55),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
        h, w = out.shape[:2]
        scale = PANEL_H / h
        return cv2.resize(out, (int(w * scale), PANEL_H))

    def _to_bgr_resized_inv(gray, label):
        """Last panel: also draw crop box."""
        out = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        cv2.circle(out, (tile_cx, tile_cy), 8, (255, 0, 0), -1)
        # Crop box (yellow)
        cv2.rectangle(out, (cx0, cy0),
                      (cx0 + crop_w, cy0 + crop_h),
                      (0, 200, 255), 3)
        # Detected circle (green)
        if dimple_r > 0:
            cv2.circle(out, (int(dimple_x), int(dimple_y)),
                       int(dimple_r), (0, 255, 0), 4)
            cv2.circle(out, (int(dimple_x), int(dimple_y)),
                       5, (0, 255, 0), -1)
            cv2.putText(out,
                        f"r={dimple_r:.0f}px",
                        (int(dimple_x) - 60,
                         int(dimple_y) - int(dimple_r) - 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)
        cv2.putText(out, label, (20, 55),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
        h, w = out.shape[:2]
        scale = PANEL_H / h
        return cv2.resize(out, (int(w * scale), PANEL_H))

    p1 = _to_bgr_resized(dark_b,  "1. raw blue channel")
    p2 = _to_bgr_resized(flat,    "2. bg subtracted")
    p3 = _to_bgr_resized(enh,     "3. CLAHE enhanced")
    p4 = _to_bgr_resized_inv(inv, "4. inverted + Hough")

    return np.hstack([p1, p2, p3, p4])


def detect_dimple(dark_img_path, rotate_angle, makePreview=MAKE_PREVIEWS):
 
    data = {}

    # ── load & rotate ────────────────────────────────────────────────────
    dark_raw     = read_img(dark_img_path)
    dark_rotated = rotateImg_simple(dark_raw, rotate_angle)
    h, w         = dark_rotated.shape[:2]

    # ── tile mask & centre ───────────────────────────────────────────────
    tile_mask        = _build_tile_mask(dark_rotated)
    tile_cx, tile_cy = _tile_center_from_mask(tile_mask)

    # ── image preparation pipeline ───────────────────────────────────────
    dark_b  = cv2.split(dark_rotated)[0]                 # raw blue (for preview)
    bg      = cv2.GaussianBlur(dark_b, (101, 101), 0)
    flat    = cv2.subtract(dark_b, bg)
    flat_m  = flat.copy()
    flat_m[tile_mask == 0] = 0
    clahe   = cv2.createCLAHE(clipLimit=4.0, tileGridSize=(8, 8))
    enh     = clahe.apply(flat_m)
    enh[tile_mask == 0] = 0
    blurred = cv2.GaussianBlur(enh, (9, 9), 2)
    inv     = cv2.bitwise_not(blurred)
    inv[tile_mask == 0] = 128

    # ── centre crop ──────────────────────────────────────────────────────
    # Restricting the search region to the tile interior is the critical
    # fix: HoughCircles only sees the dimple and nothing else.
    cx0 = max(0, tile_cx - DIMPLE_CROP_HALF)
    cx1 = min(w, tile_cx + DIMPLE_CROP_HALF)
    cy0 = max(0, tile_cy - DIMPLE_CROP_HALF)
    cy1 = min(h, tile_cy + DIMPLE_CROP_HALF)
    inv_crop = inv[cy0:cy1, cx0:cx1]

    crop_h, crop_w = inv_crop.shape[:2]

    # ── HoughCircles ─────────────────────────────────────────────────────
    circles = cv2.HoughCircles(
        inv_crop, cv2.HOUGH_GRADIENT, dp=1, minDist=5000,
        param1=30, param2=8,
        minRadius=50, maxRadius=200
    )

    if circles is None:
        # Save the failed prep image for diagnosis
        info = get_tile_info_from_path(dark_img_path)
        fail_path = info[1] + f"tile{info[0]}_dimple_preview.png"
        cv2.imwrite(fail_path, inv_crop)
        raise ValueError(
            f"detect_dimple: no circle found in centre crop of {dark_img_path}"
        )

    # Convert crop-local coords back to full-image coords
    x_crop, y_crop, r = circles[0][0]
    dimple_x = float(x_crop) + cx0
    dimple_y = float(y_crop) + cy0
    dimple_r = float(r)

    dist_from_center = math.sqrt((dimple_x - tile_cx) ** 2 +
                                  (dimple_y - tile_cy) ** 2)
    print(f"Dimple found at ({dimple_x:.0f}, {dimple_y:.0f})  "
          f"r={dimple_r:.0f}px  "
          f"dist_from_tile_centre={dist_from_center:.0f}px")

    data["dimpleX"] = dimple_x
    data["dimpleY"] = dimple_y
    data["dimpleR"] = dimple_r

    # ── previews ─────────────────────────────────────────────────────────
    if makePreview:
        info             = get_tile_info_from_path(dark_img_path)
        preview_base     = info[1] + f"output/previews/tile{info[0]}"

        # 1) Classic dimple preview: original dark image with circle overlay
        orig_annotated = dark_raw.copy()
        cv2.circle(orig_annotated,
                   (int(dimple_x), int(dimple_y)), int(dimple_r),
                   (0, 255, 0), 3)
        cv2.circle(orig_annotated,
                   (int(dimple_x), int(dimple_y)), int(dimple_r) + 8,
                   (0, 200, 0), 1)
        cv2.circle(orig_annotated,
                   (int(dimple_x), int(dimple_y)), 5, (0, 255, 0), -1)
        cv2.putText(orig_annotated,
                    f"r={dimple_r:.1f}px",
                    (int(dimple_x) - 70, int(dimple_y) - int(dimple_r) - 15),
                    cv2.FONT_HERSHEY_COMPLEX, 1, (0, 255, 0), 2)

        # Stack original (un-rotated, annotated) above the inverted prep crop
        crop_bgr = cv2.cvtColor(inv_crop, cv2.COLOR_GRAY2BGR)
        cv2.circle(crop_bgr,
                   (int(x_crop), int(y_crop)), int(dimple_r),
                   (0, 255, 0), 3)
        cv2.circle(crop_bgr,
                   (int(x_crop), int(y_crop)), 5, (0, 255, 0), -1)

        # Resize to same width for vstack
        tw = orig_annotated.shape[1]
        crop_bgr_rs = cv2.resize(
            crop_bgr,
            (tw, int(crop_bgr.shape[0] * tw / crop_bgr.shape[1]))
        )
        dimple_preview = np.vstack((orig_annotated, crop_bgr_rs))
        data["dimplePreview"] = dimple_preview

        dimple_preview_path = preview_base + "_dimple_preview.png"
        cv2.imwrite(dimple_preview_path, dimple_preview)
        print(f"Saved dimple preview: {dimple_preview_path}")

        # 2) Pipeline stages panel
        pipeline_panel = _make_pipeline_stage_panel(
            dark_b, flat_m, enh, inv,
            tile_cx, tile_cy,
            dimple_x, dimple_y, dimple_r,
            cx0, cy0, crop_h, crop_w
        )
        pipeline_path = preview_base + "_pipeline_stages.png"
        cv2.imwrite(pipeline_path, pipeline_panel)
        print(f"Saved pipeline stages: {pipeline_path}")

    return data



def detect_dimple2(path, tile_data=None, num_rotations=1):

    img  = read_img(path)
    h, w = img.shape[:2]

    crop = img[int(0.25 * h):int(0.75 * h),
               int(0.35 * w):int(0.75 * w)]

    all_detections    = []
    rotation_angles   = [i * (360.0 / num_rotations)
                         for i in range(num_rotations)]

    for angle in rotation_angles:
        if angle == 0:
            rotated_crop = crop
        else:
            crop_h, crop_w = crop.shape[:2]
            M = cv2.getRotationMatrix2D((crop_w / 2, crop_h / 2), angle, 1.0)
            rotated_crop = cv2.warpAffine(crop, M, (crop_w, crop_h))

        gray     = cv2.cvtColor(rotated_crop, cv2.COLOR_BGR2GRAY)
        clahe    = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)

        circles = cv2.HoughCircles(
            enhanced, cv2.HOUGH_GRADIENT,
            dp=1, minDist=10000,
            param1=30, param2=10,
            minRadius=80, maxRadius=200,
        )

        if circles is not None:
            x_rot, y_rot, r_rot = circles[0][0]
            if angle != 0:
                angle_rad  = -np.radians(angle)
                crop_h, crop_w = crop.shape[:2]
                cx, cy     = crop_w / 2, crop_h / 2
                x_c        = x_rot - cx
                y_c        = y_rot - cy
                x_rot      = (x_c * np.cos(angle_rad) -
                               y_c * np.sin(angle_rad) + cx)
                y_rot      = (x_c * np.sin(angle_rad) +
                               y_c * np.cos(angle_rad) + cy)
            all_detections.append(
                {'x': x_rot, 'y': y_rot, 'r': r_rot, 'angle': angle})

    if not all_detections:
        log("No dimple found at any rotation angle")
        raise ValueError("no dimple found with detect_dimple2")

    avg_x = np.mean([d['x'] for d in all_detections])
    avg_y = np.mean([d['y'] for d in all_detections])
    avg_r = np.mean([d['r'] for d in all_detections])
    std_r = np.std([d['r']  for d in all_detections])

    x = avg_x + int(0.35 * w)
    y = avg_y + int(0.25 * h)

    log(f"Dimple found at ({x:.1f}, {y:.1f}), "
        f"radius={avg_r:.1f}±{std_r:.1f} px")

    result = {
        'dimpleX':           float(x),
        'dimpleY':           float(y),
        'dimpleR':           float(avg_r),
        'dimpleR_std':       float(std_r),
        'dimple_detections': len(all_detections),
    }

    if tile_data and 'tile_cx_rot' in tile_data:
        rotation_deg = tile_data.get('rotation', 0.0)
        rot_canvas_w = tile_data['rot_canvas_w']
        rot_canvas_h = tile_data['rot_canvas_h']
        orig_img_w   = tile_data['orig_img_w']
        orig_img_h   = tile_data['orig_img_h']
        tile_cx_rot  = tile_data['tile_cx_rot']
        tile_cy_rot  = tile_data['tile_cy_rot']

        angle_rad    = math.radians(rotation_deg)
        cos_a        = math.cos(angle_rad)
        sin_a        = math.sin(angle_rad)
        dx           = x - orig_img_w / 2
        dy           = y - orig_img_h / 2
        dim_rot_x    = cos_a * dx - sin_a * dy + rot_canvas_w / 2
        dim_rot_y    = sin_a * dx + cos_a * dy + rot_canvas_h / 2

        offset_x_rot = dim_rot_x - tile_cx_rot
        offset_y_rot = dim_rot_y - tile_cy_rot
        offset_px    = math.sqrt(offset_x_rot ** 2 + offset_y_rot ** 2)
        offset_mm    = offset_px / PIXELS_PER_MM
        offset_x_mm  = offset_x_rot / PIXELS_PER_MM
        offset_y_mm  = offset_y_rot / PIXELS_PER_MM

        result['dimple_offset_px']   = float(offset_px)
        result['dimple_offset_mm']   = float(offset_mm)
        result['dimple_offset_x_px'] = float(offset_x_rot)
        result['dimple_offset_y_px'] = float(offset_y_rot)
        result['dimple_offset_x_mm'] = float(offset_x_mm)
        result['dimple_offset_y_mm'] = float(offset_y_mm)

        log(f"  Dimple offset: {offset_px:.1f} px ({offset_mm:.3f} mm)")
        if offset_mm > 2.0:
            log(f"  ⚠️  WARNING: Dimple is {offset_mm:.2f} mm "
                f"off-centre (> 2.0 mm)")

    return result


def edgeDetection(img):
    BLUR_KERNEL_SIZE = (5, 5)
    blurred  = cv2.GaussianBlur(img, BLUR_KERNEL_SIZE, 0)
    gray     = cv2.cvtColor(blurred, cv2.COLOR_BGR2GRAY)
    blurred  = cv2.GaussianBlur(gray, (5, 5), 0)
    threshBW = cv2.adaptiveThreshold(blurred, 255,
                                     cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                     cv2.THRESH_BINARY, 21, 1)
    threshBW = cv2.adaptiveThreshold(gray, 255,
                                     cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                     cv2.THRESH_BINARY, 11, 2)
    THRESHOLD_VALUE  = 15
    _, threshed_backup = cv2.threshold(gray, THRESHOLD_VALUE, 255,
                                       cv2.THRESH_BINARY)
    edges_adaptive = cv2.Canny(threshBW,       30, 75)
    edges_regular  = cv2.Canny(threshed_backup, 30, 75)
    if np.sum(edges_adaptive) > np.sum(edges_regular):
        edges         = edges_adaptive
        threshBW_final = threshBW
    else:
        edges         = edges_regular
        threshBW_final = threshed_backup
    if np.sum(edges) < 1000:
        print("Warning: Very few edges detected, "
              "trying more aggressive parameters")
        edges         = cv2.Canny(gray, 10, 30)
        threshBW_final = cv2.threshold(gray, 20, 255, cv2.THRESH_BINARY)[1]
    threshed = cv2.cvtColor(threshBW_final, cv2.COLOR_GRAY2BGR)
    return blurred, threshed, gray, threshBW_final, edges


def checkTileOnEdge(rawImgPath):
    img = cv2.imread(rawImgPath)
    blurred, threshed, gray, threshBW, edges = edgeDetection(img)
    if np.sum(edges[0,  :]) > 0:
        print("off top");    return "off top"
    if np.sum(edges[-1, :]) > 0:
        print("off bottom"); return "off bottom"
    if np.sum(edges[:,  0]) > 0:
        print("off left");   return "off left"
    if np.sum(edges[:, -1]) > 0:
        print("off right");  return "off right"
    return False



def processScan(bright, dark, save_cropped_images=False):

    meta = parse_name(dark)
    
    try:
        log(f"Processing Run={meta['run']} Box={meta['box']} "
            f"Tile={meta['tile']}")

        dim              = getDimensions(dark,
                                         save_crop=save_cropped_images,
                                         crop_margin=10)
        dim.update(meta)
        img_rotate_angle = dim["rotation"]

        # detect_dimple now uses the dark image exclusively via the
        # validated bg-subtraction pipeline with centre-crop Hough.
        try:
            # if it does wack stuff use bright
            dimple = detect_dimple(dark, img_rotate_angle)
        except Exception as e:
            print(f"detect_dimple failed: {e}  — returning zero dimple")
            dimple = {"dimpleX": 0, "dimpleY": 0, "dimpleR": 0}

        dim.update(dimple)

        if dim.get('clipped', False):
            message = (f"\n  ⚠️  Tile {meta['tile']}: contour touches image "
                       f"boundary — tile may be partially out of frame, "
                       f"span data unreliable")
            extraction_logging_FORCED(message, 0)

        outdir = os.path.join(os.path.dirname(dark), "output")
        os.makedirs(outdir, exist_ok=True)

        name = f"run{meta['run']:04d}_tile{meta['tile']:04d}"
        with open(os.path.join(outdir, name + ".pkl"), "wb") as f:
            pickle.dump(dim, f)

        log(f"✓ Saved {name}.pkl")
        return True, name

    except Exception as e:
        log(f"✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False, f"{bright}|{dark}"


def pair_images(folder):
    files = glob.glob(folder + "/**/*.png", recursive=True)
    bright, dark = {}, {}
    for f in files:
        b = os.path.basename(f)
        if b.endswith("_bright.png"):
            bright[b.replace("_bright.png", "")] = f
        elif b.endswith("_dark.png"):
            dark[b.replace("_dark.png", "")] = f

    pairs = []
    for k in bright:
        if k in dark:
            pairs.append((bright[k], dark[k]))
        else:
            log(f"Missing dark for {os.path.basename(bright[k])}")

    pairs.sort(key=lambda p: parse_name(p[0]).get("tile") or 0)
    return pairs


def run_extraction(folder, date, run_num,
                   workers=None, save_cropped_images=False):

    pairs = pair_images(folder)
    if not pairs:
        print("No image pairs found!")
        return 0, []

    output_dir = os.path.join(folder, "output")
    preview_dir = os.path.join(output_dir, "previews")
    os.makedirs(preview_dir, exist_ok = True)
    if os.path.exists(output_dir):
        old = glob.glob(os.path.join(output_dir, "*.pkl"))
        if old:
            print(f"\nCleaning up {len(old)} stale pickle file(s)...")
            for pkl in old:
                try:
                    os.remove(pkl)
                    log(f"Deleted {os.path.basename(pkl)}")
                except Exception as e:
                    print(f"  Warning: could not delete {pkl}: {e}")
            print("✓ Stale files removed\n")

    if workers is None:
        workers = max(1, multiprocessing.cpu_count() - 1)
    workers = int(workers)

    print(f"Found {len(pairs)} image pairs (sorted by tile number)")
    print(f"Using {workers} worker thread(s)")
    if save_cropped_images:
        print("Cropped images will be saved as *_bright_cropped.png")
    print()

    success_count = 0
    failed_pairs  = []

    if len(pairs) <= 10 or DEBUG:
        for i, (b, d) in enumerate(pairs, 1):
            print(f"[{i}/{len(pairs)}] {os.path.basename(b)}")
            ok, ident = processScan(b, d,
                                    save_cropped_images=save_cropped_images)
            if ok:
                success_count += 1
            else:
                failed_pairs.append(ident)
    else:
        with ThreadPoolExecutor(workers) as ex:
            futures = {ex.submit(processScan, b, d, save_cropped_images):
                       (b, d) for b, d in pairs}
            for f in as_completed(futures):
                try:
                    ok, ident = f.result()
                    if ok:
                        success_count += 1
                    else:
                        failed_pairs.append(ident)
                except Exception as e:
                    b, d = futures[f]
                    failed_pairs.append(f"{b}|{d}")
                    log(f"Exception: {e}")

    print(f"\n{'='*60}")
    print(f"EXTRACTION COMPLETE")
    print(f"{'='*60}")
    print(f"Success: {success_count}/{len(pairs)}")
    print(f"Failed:  {len(failed_pairs)}/{len(pairs)}")
    if failed_pairs:
        for fp in failed_pairs:
            print(f"  ✗ {fp}")
    print(f"{'='*60}\n")

    return success_count, failed_pairs


def dummy(date, height, folder):
    print("threaded properly!!")
    extraction_logging("hello world", folder)


import json


def extraction_logging(message, output_dir):
    results = os.path.join(output_dir, "output/results")
    main_p  = local_path.get_local_path()
    results = os.path.join(main_p, results)
    os.makedirs(results, exist_ok=True)
    path = results + "/extraction_notes.txt"
    with open(path, 'a') as f:
        f.write(message)


def extraction_logging_FORCED(message, i):
    runs_log = local_path.get_local_path() + "run_titles.json"
    with open(runs_log, "r") as fh:
        run_titles = json.load(fh)
    titles     = run_titles.get("runs", [])
    title      = titles[i]
    output_dir = local_path.get_images_path(title) + "/output/results"
    os.makedirs(output_dir, exist_ok=True)
    path = output_dir + "/extraction_notes.txt"
    with open(path, 'a') as f:
        f.write(message)
        print(f"saved to:{path}")


def extraction_logging_nice(message):
    runs_log = local_path.get_local_path() + "run_titles.json"
    with open(runs_log, "r") as fh:
        run_titles = json.load(fh)
    titles     = run_titles.get("runs", [])
    title      = titles[0]
    output_dir = local_path.get_images_path(title) + "/output/results"
    os.makedirs(output_dir, exist_ok=True)
    path = output_dir + "/extraction_notes.txt"
    with open(path, 'a') as f:
        f.write(message)
        print(f"saved to:{path}")


def parse_name(path):
    name  = os.path.basename(path)
    parts = name.split("_")

    def get(prefix):
        for p in parts:
            if p.startswith(prefix):
                try:
                    return int(p[len(prefix):])
                except ValueError:
                    pass
        return None

    return {"run": get("run"), "tile": get("tile"), "box": get("box")}

