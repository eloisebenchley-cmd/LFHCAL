import numpy as np
import math
import local_path
from pathlib import Path
import analyze_UPDATED as analyzer
import pandas as pd
import pickle
import json
TRUE_LONG = 2
TRUE_SHORT = 2

def extract_calibration_image():
    directory = local_path.get_images_path("0000000_run0")
    #extract.run_extraction(directory)
    filename = directory + "/output/run0000_tile0_data.pkl"
    with open(filename, 'rb') as f:
            data = pickle.load(f)
    width_px = data["width_px"]
    height_px = data["height_px"]
    width_px = np.mean(width_px)
    height_px = np.mean(height_px)
    long_px = max(width_px, height_px)
    short_px = min(width_px, height_px)
    return long_px, short_px

def calibrate(points):
    points_arr = points
    
    extracted_long, extracted_short = extract_calibration_image()
    true_long = TRUE_LONG
    true_short = TRUE_SHORT
    px_side_top = math.dist(points_arr[0], points_arr[2])
    px_side_left = math.dist(points_arr[2], points_arr[4])
    px_mid_ver = math.dist(points_arr[2], points_arr[6])
    px_mid_hor = math.dist(points_arr[0], points_arr[4])
    px_side_bot = math.dist(points_arr[4], points_arr[6])
    px_side_right = math.dist(points_arr[6], points_arr[0])

    px_horizontal = (px_side_top + px_side_bot + px_mid_hor) / 3
    px_horizontal_err = np.std([px_side_top, px_side_bot,px_mid_hor])
    px_ver_err = np.std([px_side_left, px_side_right,px_mid_ver])

    px_vertical = (px_side_left + px_side_right+ px_mid_ver) / 3
    px_long = max(px_horizontal, px_vertical)
    px_short = min(px_horizontal, px_vertical)
    if px_long == px_horizontal:
        px_long_err = px_horizontal_err
        px_short_err = px_ver_err
    else: 
        px_long_err = px_ver_err
        px_short_err = px_horizontal_err
    
    extraction_px_err_l  = px_long - extracted_long
    extraction_px_err_w = px_short - extracted_short
    extraction_px_err_total = (extraction_px_err_l + extraction_px_err_w)/2

    px_to_mm_long = true_long / px_long
    px_to_mm_short = true_short / px_short

    px_to_mm = (px_to_mm_long + px_to_mm_short) / 2
    px_to_mm_err = (px_long_err + px_short_err)/2
    print(f"pixels to mm: {px_to_mm}. pixelation extraction correction: {extraction_px_err_total}")
    print("hello world")

points_arr = [(0,2), (1,2), (2,2), (2,1), (2,0), (1,0), (0,0), (0,1)]

def calibrate_plain(points):
    d1 = math.dist(points[1], points[0])
    d2 = math.dist(points[2], points[3])
    d3 = math.dist(points[4], points[5])
    d4 = math.dist(points[6], points[7])
    d_list = np.array([d1, d2,d3,d4])
    ratio_list = d_list/5
    ratio = np.mean(ratio_list)
    ratio_err = np.std(ratio_list)
    master_doc_path = Path(local_path.get_local_path()) / "master_doc.json"
    with open(master_doc_path, "r") as f:
        data = json.load(f)
    data["px to mm ratio"] = ratio
    data["px to mm err"] = ratio_err
    with open(master_doc_path, "w") as f:
        json.dump(data, f, indent=2)
