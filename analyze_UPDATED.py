import glob
import csv
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats
import pickle
import os
from pathlib import Path
import Report_writing
import filtering as filtering
import shutil
import local_path
import json

with open(local_path.get_local_path() + "master_doc.json", "r") as f:
    constants = json.load(f)


SCALE_FACTOR = constants["px to mm ratio"]
radial_pixel_adjustment = constants["radial pixel adjustment"]
DEBUG = False
DRILL_RADIUS = constants["drill radius"]
SCALE_ERROR = constants["px to mm err"]
side_pixel_adjustment = constants["side pixel adjustment"]
SHEET_THICKNESS = constants["sheet thickness"]
TILE_THICKNES = constants["remaining tile thickness"]
FACTOR = .99
def log(msg):
    if DEBUG:
        print(f"[DEBUG] {msg}")


def loadFolder(meep):
    def tile_num_from_path(path):
        name  = os.path.basename(path)
        parts = name.replace(".pkl", "").split("_")
        for p in parts:
            if p.startswith("tile"):
                try:
                    return int(p[4:])
                except ValueError:
                    pass
        return 0

    pkl_files = sorted(
        glob.glob(meep + "/*.pkl"),
        key=tile_num_from_path
    )


    allData = []
    for filename in pkl_files:
        with open(filename, 'rb') as f:
            data = pickle.load(f)
            allData.append(data)
    df = pd.DataFrame(allData)
    df = df.set_index('tile', drop=False)
    df.index.name = None
    return df


def trim_pix(list, trim):
    return list - trim


def trim(list, lower_bound, upper_bound):
    return list[(list >= lower_bound) & (list < upper_bound)]


def conversion_werr(list, list_err, scale, scale_err):
    converted = list / scale
    converted_err = converted * np.sqrt((list_err / list) ** 2 + (scale_err / scale) ** 2)
    return converted_err


def convert_pixels(list, scale):
    return list / scale


def individual_run_histogram(list, bin_size, show):
    min_ = np.min(list)
    max_ = np.max(list)
    bins = np.arange(start=min_, stop=max_ + bin_size, step=bin_size)
    counts, bin_edges = np.histogram(list, bins=bins)
    plt.hist(list, bins=bins, edgecolor='blue')
    if show:
        plt.show()
    return counts, bin_edges, plt


def hw_analysis_old(list, bin_size, search_radius, lower_bound, upper_bound, show):
    list = trim(list, lower_bound, upper_bound)
    fig, axes = plt.subplots(2, 1, figsize=(10, 8))

    min_ = np.min(list)
    max_ = np.max(list)
    bins = np.arange(start=min_, stop=max_ + bin_size, step=bin_size)
    counts, bin_edges = np.histogram(list, bins=bins)
    max_count_ind = int(np.argmax(counts))
    bin_range = int(round(search_radius / bin_size, 0))
    bin_start = bin_edges[max(max_count_ind - bin_range, 0)]
    bin_end   = bin_edges[min(len(bin_edges) - 1, max_count_ind + bin_range - 1)]
    if show:
        print(bin_edges[max_count_ind])
        print("start and end", bin_start, bin_end)
    points_range = list[(list >= bin_start) & (list < bin_end)]
    axes[0].hist(list, bins=bins, edgecolor='blue')
    axes[1].hist(points_range, bins=20)
    counts2, edges2 = np.histogram(points_range, bins=20)
    indicies = np.where(counts2 > 100)
    if len(indicies) == 0:
        print("no points fit this search parameters: possible error")
        return [], 0

    ind_sorted = np.sort(indicies)
    max_counts_ind2 = np.argmax(counts2)
    if show:
        print(indicies)
    if len(indicies) == 1:
        bin_start2 = edges2[max_counts_ind2]
        bin_end2   = edges2[max_counts_ind2 + 1]
    else:
        bin_start2 = edges2[indicies[0]]
        bin_end2   = edges2[indicies[len(indicies) - 1] + 1]
    if show:
        print("filtered start bin:", bin_start2, "filtered end bin:", bin_end2)

    filtered_points = list[(list >= bin_start2) & (list < bin_end2)]
    dummy_error = .05
    return filtered_points, dummy_error, fig, axes


def short_long(heights, widths, tile_index, bin_size):
    height = hw_analysis(heights, bin_size)
    width  = hw_analysis(widths, bin_size)
    short_side_pair = min([height, width], key=lambda x: x[0])
    long_side_pair  = max([height, width], key=lambda x: x[0])
    return short_side_pair, long_side_pair


def histogam_tile_hw(listh, listw, bin_size, lower_bound, upper_bound,
                     date, run_num, savefig, tile_num, title):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))

    list1 = np.clip(listw, lower_bound, upper_bound)
    bins1 = np.arange(start=np.min(list1), stop=np.max(list1) + bin_size, step=bin_size)
    axes[0].hist(list1, bins=bins1)
    axes[0].set_title("widths")

    list2 = np.clip(listh, lower_bound, upper_bound)
    bins2 = np.arange(start=np.min(list2), stop=np.max(list2) + bin_size, step=bin_size)
    axes[1].hist(list2, bins=bins2)
    axes[1].set_title("heights")

    if savefig:
        plt.suptitle(title)
        output_dir = local_path.get_images_path(f"{date}_run{run_num}") + f"/output/results/Histogram_tile{tile_num}.png"
        plt.savefig(output_dir)



def save_raw_side_histogram(wlist_mm, hlist_mm, tile_number, output_dir, hw_al, bin_size=0.02):

    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    fig.suptitle(f"Tile {tile_number} — Raw Side Length Counts", fontsize=12)

    for ax, data, label, al in [
        (axes[0], wlist_mm, "Width", hw_al[0]),
        (axes[1], hlist_mm, "Height", hw_al[1]),
    ]:
        if len(data) == 0:
            ax.set_title(f"{label} (no data)")
            continue
        lo = np.floor(data.min() / bin_size) * bin_size
        hi = np.ceil(data.max()  / bin_size) * bin_size + bin_size
        bins = np.arange(45, hi, bin_size)
        ax.hist(data, bins=bins, color='steelblue', edgecolor='white', linewidth=0.4)
        ax.set_title(f"{label}  (n={len(data)})")
        ax.set_xlabel("mm")
        ax.set_ylabel("Count")
        ax.axvline(np.mean(data), color='red',    linestyle='--', linewidth=1.2, label=f"mean {np.mean(data):.3f}")
        ax.axvline(np.median(data), color='orange', linestyle=':',  linewidth=1.2, label=f"median {np.median(data):.3f}")
        ax.axvline(al, color = 'blue', linestyle = "--", linewidth = 1.2, label = f"algorithm prediction: {al: .3f}" )
        ax.legend(fontsize=8)
    

    plt.tight_layout()
    out_path = os.path.join(output_dir, f"Tile_{tile_number}_raw_side_counts.png")
    fig.savefig(out_path, dpi=120)
    plt.close(fig)
    return out_path

def hw_analysis(
    data,
    data_uncertainty,
    bin_size_initial,
    bin_size_refined,
    max_neighbor_distance,
    value_range,
    min_count,
    return_plot, tile_number, date, run_num
):
    data = np.asarray(data)
    data_uncertainty = np.asarray(data_uncertainty)

   
    if len(data) == 0:
        return 0, 0, None

    bins_initial = np.arange(
        data.min(),
        data.max() + bin_size_initial,
        bin_size_initial
    )

    counts, bin_edges = np.histogram(data, bins=bins_initial)
    bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])

    max_bin_idx    = np.argmax(counts)
    max_bin_center = bin_centers[max_bin_idx]

    valid_bins_step3 = []
    if np.sum(counts) < 100:
        mean = bin_centers[max_bin_idx]
        uncertainty = 0
        fig = None
        string = ("Issues experienced in analyzing side lengths from tile "
                  + str(tile_number)
                  + " Suggest removing and rescanning this tile due to inaccurate measurements."
                  + " All dimensions returned as unbiased mean")
        Report_writing.add_note(string, date, run_num)
        return mean, uncertainty, fig

    for i, count in enumerate(counts):
        if count == 0 or i > max_bin_idx:
            continue
        if max_neighbor_distance is not None:
            if abs(i - max_bin_idx) > max_neighbor_distance:
                continue
        if value_range is not None:
            if abs(bin_centers[i] - max_bin_center) > value_range:
                continue
        valid_bins_step3.append(i)

    if not valid_bins_step3:
        print(f"\n⚠️  hw_analysis warning: No valid bins found in step 3")
        print(f"   Data range: [{data.min():.4f}, {data.max():.4f}]")
        print(f"   Bin size: {bin_size_initial}")
        print(f"   Unique values: {len(np.unique(data))}")
        string = ("Issues experienced in analyzing side lengths from tile "
                  + str(tile_number)
                  + " Suggest removing and rescanning this tile due to inaccurate measurements."
                  + " All dimensions returned as 0")
        Report_writing.add_note(string, date, run_num)
        raise ValueError("No valid bins found in step 3")

    step3_values        = []
    step3_uncertainties = []

    for i in valid_bins_step3:
        lo, hi = bin_edges[i], bin_edges[i + 1]
        mask = (data >= lo) & (data < hi)
        step3_values.extend(data[mask])

    step3_values        = np.asarray(step3_values)

    bins_refined = np.arange(
        step3_values.min(),
        step3_values.max() + bin_size_refined,
        bin_size_refined
    )

    refined_counts, refined_edges = np.histogram(step3_values, bins=bins_refined)
    refined_centers = 0.5 * (refined_edges[:-1] + refined_edges[1:])

    valid_refined_bins = np.where(refined_counts >= min_count)[0]

    if len(valid_refined_bins) == 0:
        plt.hist(data, bins=bins_initial, alpha=0.35, label="Original histogram")
        string = ("Issues experienced in analyzing side lengths from tile "
                  + str(tile_number)
                  + " Suggest removing and rescanning this tile due to inaccurate measurements."
                  + " All dimensions returned as 0")
        Report_writing.add_note(string, date, run_num)
        return 0, 0, None

    selected_values        = []
    weights                = []

    for i in valid_refined_bins:
        lo, hi = refined_edges[i], refined_edges[i + 1]
        mask = (step3_values >= lo) & (step3_values < hi)
        values        = step3_values[mask]
        distance      = abs(refined_centers[i] - max_bin_center)
        weight        = 1.0 / (1.0 + distance)
        selected_values.extend(values)
        weights.extend([weight] * len(values))

    selected_values        = np.asarray(selected_values)
    weights                = np.asarray(weights)

    weighted_mean = np.average(selected_values, weights=weights)




    fig = None
    if return_plot:
        fig, ax = plt.subplots(figsize=(9, 5))
        ax.hist(data, bins=bins_initial, alpha=0.35, label="Original histogram")
        ax.hist(step3_values, bins=bins_refined, alpha=0.75, label="Refined histogram (step 3)")
        ax.axvline(max_bin_center, linestyle="--", label="Original peak")
        ax.axvline(weighted_mean,  linestyle=":",  label="Weighted mean")
        ax.set_xlabel("Value")
        ax.set_ylabel("Count")
        ax.legend()

    return weighted_mean, fig


def hw_analysis_raw(
    data,
    data_uncertainty,
    bin_size_initial,
):
    data = np.asarray(data)
    data_uncertainty = np.asarray(data_uncertainty)


    bins_initial = np.arange(
        data.min(),
        data.max() + bin_size_initial,
        bin_size_initial
    )

    counts, bin_edges = np.histogram(data, bins=bins_initial)
    bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])

    max_bin_idx    = np.argmax(counts)
    max_bin_center = bin_centers[max_bin_idx]
    return max_bin_center, 0.1, None


def run_radial_analyis(df, resultdf, scale, scale_err):
    dimple_radius = np.array(df['dimpleR'])
    dimple_err    = 0/1 #np.array(df['dimpleR_std'])
    rad_err       = dimple_radius / scale * np.sqrt(
        (dimple_err / dimple_radius) ** 2 + (scale_err / scale) ** 2
    )
    dimple_radius = dimple_radius / scale * FACTOR
    dimple_depth  = DRILL_RADIUS - np.sqrt(DRILL_RADIUS ** 2 - dimple_radius ** 2)
    depth_err     = (dimple_radius / np.sqrt(DRILL_RADIUS ** 2 - dimple_radius ** 2)) * dimple_err
    offset        = 0 #df['dimple_offset_mm']
    thickness     = TILE_THICKNES +    dimple_depth
    return dimple_radius, dimple_depth, thickness, rad_err, depth_err, offset


def run_all_analysis(df, bin_size, lower_bound, upper_bound, scale, Date, Run_num,
                     search_radius, trim_pixels, extraction_error, scale_error, save_side_histogram, output_dir=None):

    date    = Date
    run_num = Run_num
    rows    = df.shape[0]
    


    path2 = local_path.get_images_path(f"{date}_run{run_num}") + "/output/results/"

    if output_dir is None:
        output_dir = local_path.get_images_path(f"{date}_run{run_num}") + "/output/histograms"
        output_dir_2 = local_path.get_images_path(f"{date}_run{run_num}") + "/output/results"
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(output_dir_2, exist_ok= True)

    resultdf  = pd.DataFrame({'tile number': [], 'short side': [], 'long side': [],
                               'short err': [], 'long err': []})
    error_arr = []

    for i in range(rows):
        tile_number = str(i + 1)

        # ── Span arrays: for histogram display only ──────────────────────────────
        hlist_preconv = np.array(df.at[df.index[i], "heights"], dtype=np.float64).flatten()
        wlist_preconv = np.array(df.at[df.index[i], "widths"],  dtype=np.float64).flatten()

        hlist_preconv = hlist_preconv - side_pixel_adjustment
        wlist_preconv = wlist_preconv - side_pixel_adjustment

        log(f"Processing tile {i+1}: shape widths={wlist_preconv.shape}, heights={hlist_preconv.shape}")

        if len(wlist_preconv) == 0 or len(hlist_preconv) == 0:
            print(f"❌ Tile {i+1}: Empty arrays in pickle file!")
            continue

        # Convert span arrays to mm for the raw histogram (trim_pixels not applied —
        # span values are not edge-detected widths so trim_pixels is meaningless here)
        hlist_mm = convert_pixels(hlist_preconv, scale)
        wlist_mm = convert_pixels(wlist_preconv, scale)
        
        row_data = df.iloc[i]

        # Prefer the explicit mAR keys written by extract_merged; fall back to
        # width_px/height_px for pickles generated before this change.
        if "width_mAR_px" in row_data and not np.isnan(float(row_data["width_mAR_px"])):
            w_mAR_px = float(row_data["width_mAR_px"])
            h_mAR_px = float(row_data["height_mAR_px"])
        else:
            w_mAR_px = float(row_data["width_px"])
            h_mAR_px = float(row_data["height_px"])

        # Warn if near-square: minAreaRect long/short assignment unreliable
        if row_data.get("near_square_flag", False):
            message = (f"Tile {i+1} is near-square (long≈short). minAreaRect cannot "
                       f"reliably assign long vs short side. Measurements flagged as unreliable.")
            print(f"  ⚠️  {message}")
            Report_writing.add_note(message, Date, Run_num)

        # Apply trim_pixels correction (accounts for Canny/binary edge offset)
        w_mAR_px -= trim_pixels
        h_mAR_px -= trim_pixels

        # Convert to mm
        filteredw = w_mAR_px / scale
        filteredh = h_mAR_px / scale

        log(f"  minAreaRect: w={filteredw:.4f}mm  h={filteredh:.4f}mm")

        # Bounds check
        if not (lower_bound <= filteredw <= upper_bound) or not (lower_bound <= filteredh <= upper_bound):
            print(f"ISSUE OCCURED WITH TILE NUMBER {i+1}")
            error_arr.append(i)
            tile_index_row = filtering.get_tile_fromoutside(Date, Run_num, i + 1)
            print(f"tile index row for tile {i+1}: {tile_index_row}")
            box_num     = tile_index_row[0]
            tile_in_box = tile_index_row[1]
            message = (f"Tile {i+1} minAreaRect measurement ({filteredw:.3f} x {filteredh:.3f} mm) "
                       f"is outside expected bounds [{lower_bound}, {upper_bound}]. "
                       f"Likely caused by low image quality. We suggest rescanning the tile "
                       f"located in bin {box_num} at the {tile_in_box} tile in the box.")
            print(message)
            Report_writing.add_note(message, Date, Run_num)

        # Uncertainty: combined extraction and scale uncertainty on a single measurement
        werr = conversion_werr(np.array([w_mAR_px]), np.array([extraction_error]), scale, scale_error)[0]
        herr = conversion_werr(np.array([h_mAR_px]), np.array([extraction_error]), scale, scale_error)[0]

        shortside, longside = min(filteredh, filteredw), max(filteredh, filteredw)
        if filteredh > filteredw:
            short_err, long_err = werr, herr
        else:
            short_err, long_err = herr, werr

        row = pd.DataFrame({
            'tile number': [i + 1],
            'short side':  [shortside],
            'long side':   [longside],
            'short err':   [short_err],
            'long err':    [long_err]
        })
        resultdf = pd.concat([resultdf, row], ignore_index=True)
        if save_side_histogram:
            al = (filteredw, filteredh)
            save_raw_side_histogram(wlist_mm, hlist_mm, i + 1, output_dir, al)

    dimple_radius, dimple_depth, thickness, rad_err, depth_err, offset = \
        run_radial_analyis(df, resultdf, scale, scale_error)

    for bad_idx in error_arr:
        dimple_radius[bad_idx] = 0

    resultdf['Dimple Radius']   = dimple_radius
    resultdf['Radius Error']    = rad_err
    resultdf['Dimple Depth']    = dimple_depth
    resultdf['Tile Thickness']  = thickness
    resultdf['Thickness Error'] = depth_err
    resultdf['Center offset']   = offset

    output_csv = path2 + f"results_{date}_run{run_num}.csv"
    resultdf.to_csv(output_csv, index=False)
    return resultdf

def run_all_analysis_raw(df,scale, Date, Run_num, scale_error, pure_mean, factor, output_dir=None): 
    FACTOR = factor
    height_pixel_adjustment = -0.3/scale
    width_pixel_adjustment = -0.3/scale
    factor = FACTOR
    date    = Date
    run_num = Run_num
    rows    = df.shape[0]
    if output_dir is None:
        output_dir = local_path.get_images_path(f"{date}_run{run_num}") + "/output/histograms"
        output_dir_2 = local_path.get_images_path(f"{date}_run{run_num}") + "/output/results"
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(output_dir_2, exist_ok= True)

    path2 = local_path.get_images_path(f"{date}_run{run_num}") + "/output/results/"

    os.makedirs(path2, exist_ok= True)
    if output_dir is None:
        output_dir = local_path.get_images_path(f"{date}_run{run_num}") + "/output/histograms"
        output_dir_2 = local_path.get_images_path(f"{date}_run{run_num}") + "/output/results"
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(output_dir_2, exist_ok= True)

    resultdf  = pd.DataFrame({'short side': [], 'long side': []})
    error_arr = []
    short = []
    long = []
    width_px = np.array(df["widths"])
    height_px = np.array(df["heights"])
    for i in range(width_px.shape[0]):
        heights = np.array(height_px[i])* factor
        widths = np.array(width_px[i]) * factor
        raw_height = hw_analysis(heights, [0], 2, 1, 2, 20, 50, False, i, Date, run_num)[0]
        raw_width = hw_analysis(widths, [0], 2, 1, 2, 20, 50, False, i, Date, run_num)[0]
        raw_height = hw_analysis_raw(heights, [0], 2)[0]
        raw_width = hw_analysis_raw(widths, [0], 2)[0]
        if pure_mean:
            raw_height = np.mean(heights)
            raw_width = np.mean(widths)
        short_side = min(raw_height, raw_width) /scale
        long_side = max(raw_height, raw_width) /scale
        short.append(short_side)
        long.append(long_side)
        al = (raw_width/scale, raw_height/scale)
        path = save_raw_side_histogram(widths/scale,heights/scale, i + 1, output_dir, al)


    resultdf  = pd.DataFrame({'short side': short, 'long side': long})

    dimple_radius, dimple_depth, thickness, rad_err, depth_err, offset = \
        run_radial_analyis(df, resultdf, scale, scale_error)

    for bad_idx in error_arr:
        dimple_radius[bad_idx] = 0

    resultdf['Dimple Radius']   = dimple_radius
    resultdf['Radius Error']    = rad_err
    resultdf['Dimple Depth']    = dimple_depth
    resultdf['Tile Thickness']  = thickness
    resultdf['Thickness Error'] = depth_err
    resultdf['Center offset']   = offset

    output_csv = path2 + f"results_{date}_run{run_num}.csv"
    resultdf.to_csv(output_csv, index=False)
    print(f" line 581 Results saved to {output_csv}")
    return resultdf
