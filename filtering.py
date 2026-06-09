import csv
import pandas as pd
import numpy as np
import os
import json
from pathlib import Path
import local_path

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

def _load_constants():
    path = os.path.join(_SCRIPT_DIR, "master_doc.json")
    path = local_path.get_local_path() + "/master_doc.json"
    with open(path, "r") as f:
        return json.load(f)

    
def _load_thresholds():
    c = _load_constants()
    return {
        "short_ideal":   c["expected short side"],
        "long_ideal":    c["expected long side"],
        "short_thresh":  c["sides err"],
        "long_thresh":   c["sides err"],
        "radial_ideal":  c["expected radius"],
        "radial_thresh": c["radial error"],
        "thick_ideal":   c["thickness expected"],
        "thick_thresh":  c["thickness error"],
        "center_thresh": c["off center allowed"],
    }


def _indices_csv_path(title: str) -> Path:
    return Path(local_path.get_images_path(title)) / "output" / "indicies_arr.csv"

def raw_indicies_csv_path(title):
    return Path(local_path.get_images_path(title)) / "output" / "index_raw.csv"

def load_index_arr(title: str, array):
    
    #stuff needs to be renamed to raw_index.csv

    if array != None: 
        arr = array
    else:
        csv_path = raw_indicies_csv_path(title)

        if not csv_path.is_file():
            raise FileNotFoundError(
                f"Index array CSV not found for run '{title}': {csv_path}\n"
                f"Generate it first with create_indices_csv()."
            )
        with open(csv_path, mode="r", newline="", encoding="utf-8") as f:
            arr= [[int(v) for v in row] for row in csv.reader(f) if row]
    total_run = 0
    tile_ind_list = []
    box_list = []
    in_box_list = []
    where_at = 0
    for i in range(8):
        in_box = arr[i]
        if len(in_box) == 2:
            in_box = in_box[0] *10 + in_box[1]
        for n in range(in_box):
            key = [where_at + 1, i+1, n+1]
            tile_ind_list.append(where_at+1)
            box_list.append(i+1)
            in_box_list.append(n+1)

            where_at += 1
    df = pd.DataFrame({"Tile Number": tile_ind_list, "Box Num": box_list, "Tile in Box": in_box_list}) 
    path = local_path.get_images_path(title) + "/output/indicies_arr.csv"
    df.to_csv(path, index = True)
    return df
    
def get_tile_position(index_arr: list[list[int]], overall_tile_num: int) -> tuple[int, int]:
    """
    Return (box_number, tile_number_in_box) for a given 1-based overall tile number.

    overall_tile_num is 1-based (tile 1 → index_arr[0]).
    """
    entry = index_arr.iloc[overall_tile_num-1] # convert to 0-based list index
    print(entry)
    return int(entry[0]), int(entry[1])

def _is_bad(value, ideal, thresh) -> bool:
    if pd.isna(value):
        return True
    return value > ideal + thresh or value < ideal - thresh


def check_threshold_individual(row, th: dict) -> bool:
    """
    Return True if the tile passes all thresholds, False otherwise.
    th is the dict returned by _load_thresholds().
    """
    if pd.isna(row["Dimple Radius"]) or row["Dimple Radius"] == 0:
        return False
    if _is_bad(row["short side"],      th["short_ideal"],  th["short_thresh"]):  return False
    if _is_bad(row["long side"],       th["long_ideal"],   th["long_thresh"]):   return False
    if _is_bad(row["Dimple Radius"],   th["radial_ideal"], th["radial_thresh"]): return False
    if _is_bad(row["Tile Thickness"],  th["thick_ideal"],  th["thick_thresh"]):  return False
    if pd.isna(row["Center offset"]) or row["Center offset"] > th["center_thresh"]:
        return False
    return True


def return_outsideTH_indicies(dims_df: pd.DataFrame,
                               date: str,
                               run_num: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    
    title     = f"{date}_run{run_num}"
    th        = _load_thresholds()
    index_arr = load_index_arr(title, None)   # raises clearly if CSV missing

    if len(index_arr) != len(dims_df):
        raise ValueError(
            f"Index array has {len(index_arr)} entries but dims_df has "
            f"{len(dims_df)} rows — they must match one-to-one."
        )

    failing_tile_nums = []
    failing_boxes     = []
    failing_nth       = []
    passing_rows      = []
    print("outside th indicies")
    for i, row in dims_df.iterrows():
        # overall_tile_num is 1-based: first tile in the df is tile 1
        overall_tile_num = i + 1

        if check_threshold_individual(row, th):
            passing_rows.append(row)
        else:
            
            box_num, nth_in_box = get_tile_position(index_arr, overall_tile_num)
            failing_tile_nums.append(overall_tile_num)
            failing_boxes.append(box_num)
            failing_nth.append(nth_in_box)

    wrong_df = pd.DataFrame({
        "Tile Number":        failing_tile_nums,
        "Box Number":         failing_boxes,
        "Tile number in box": failing_nth,
    })

    correct_df = (
        pd.DataFrame(passing_rows).reset_index(drop=True)
        if passing_rows
        else dims_df.iloc[0:0].copy()
    )

    return wrong_df, correct_df


def check_good_tiles(dims_df: pd.DataFrame,
                     date: str,
                     run_num: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    wrong_df, correct_df = return_outsideTH_indicies(dims_df, date, run_num)
    if wrong_df.empty:
        print("All tiles within range!")
    else:
        print(f"{len(wrong_df)} tile(s) outside range, "
              f"{len(correct_df)} tile(s) passing.")
    return wrong_df, correct_df


def _check(value, ideal, thresh) -> str:
    if pd.isna(value) or value == 0:
        return "?"
    return "x" if (value > ideal + thresh or value < ideal - thresh) else " "


def _check_center(offset, thresh) -> str:
    if pd.isna(offset):
        return "?"
    return "x" if offset > thresh else " "


def generate_report(wrong_df: pd.DataFrame, dims_df: pd.DataFrame) -> pd.DataFrame:
    
    th = _load_thresholds()

    shorts, longs, radi, thicks, centers = [], [], [], [], []

    for _, row in wrong_df.iterrows():
        # Tile Number is 1-based; dims_df is 0-based
        dims = dims_df.iloc[int(row["Tile Number"]) - 1]

        shorts.append( _check(dims["short side"],      th["short_ideal"],  th["short_thresh"]))
        longs.append(  _check(dims["long side"],       th["long_ideal"],   th["long_thresh"]))
        radi.append(   _check(dims["Dimple Radius"],   th["radial_ideal"], th["radial_thresh"]))
        thicks.append( _check(dims["Tile Thickness"],  th["thick_ideal"],  th["thick_thresh"]))
        centers.append(_check_center(dims["Center offset"], th["center_thresh"]))

    return pd.DataFrame({
        "Tile Number":        wrong_df["Tile Number"].values,
        "Box Number":         wrong_df["Box Number"].values,
        "Tile Number in Box": wrong_df["Tile number in box"].values,
        "Short side":         shorts,
        "Long side":          longs,
        "Radius":             radi,
        "Thickness":          thicks,
        "Center":             centers,
    })

def check_threshold_hw_whole_run(dims_df: pd.DataFrame) -> bool:
    """Return True only if every tile in dims_df passes all thresholds."""
    th = _load_thresholds()
    return all(check_threshold_individual(row, th) for _, row in dims_df.iterrows())

