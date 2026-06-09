
import extract_Eloise as extract
import analyze_UPDATED as analyzer
import pandas as pd
import numpy as np
import graphing as graph
import json
import filtering as filter
import Report_writing
from pathlib import Path
import local_path
import os
import csv
master = local_path.get_local_path() + "/master_doc.json"
with open(master, "r") as f:
    constants = json.load(f)
date = ''
run_num = ''
scale = constants["px to mm ratio"]
ideal_dim_min = 30  # mm
ideal_dim_max = 70  # mm
search_margin = 2   
bin_size = 0.1   
factor = constants["global factor"]

edge_trim = 0
extraction_error = 0.01  
scale_error = constants["px to mm err"]
short_expected = constants["expected short side"]
long_expected = constants["expected long side"]
side_error = constants["sides err"]
short_error_margin = side_error
long_error_margin = side_error
MAKE_PREVIEW = True


def extraction(date, run_num):
    title = f"{date}_run{run_num}"
    path2 = local_path.get_images_path(title) + "/output"
    Path(path2).mkdir(exist_ok = True)
    image_folder = local_path.get_images_path(title)
    suc_pairs, fail_pairs = extract.run_extraction(image_folder, date, run_num, workers = None)
    if fail_pairs is None:
        fail_pairs = 0
    return suc_pairs, fail_pairs
def extract_tester(date, run_num):
    return extraction(date, run_num)
def analyze(date, run_num):

    title = f"{date}_run{run_num}"
    image_folder = local_path.get_images_path(title)

    output_folder = f'{image_folder}/output'
    results_os = output_folder + "/results"
    os.makedirs(results_os, exist_ok = True)
    output_csv = output_folder + "/results/results_csv.csv"
    if os.path.exists(output_csv):
        result_df = pd.read_csv(output_csv)
    else:
        df = analyzer.loadFolder(output_folder)
    
        
        result_df = analyzer.run_all_analysis_raw(df, scale, date, run_num, scale_error,True, factor, output_dir= None)
        output_csv = output_folder + "/results/results_csv.csv"

        result_df.to_csv(output_csv, index=False)
    print(f" Results saved to {output_csv}")
    return result_df

def graph_sides(csv_1):
    if csv_1 == None:
        print("no csv found")
    date = csv_1.split('_')[1]
    run_num = csv_1.split('_')[2].split('n')[1].split('.')[0]
    extended_path = f"/images/{date}_run{run_num}/output/results/results_{date}_run{run_num}.csv"
    graph.long_short_v_thresh(extended_path, False, run_num, date, long_expected, short_expected, side_error )

def modular_graph( date, run_num, thresh, err, calip, savefig, extra):
    
    graph1 = graph.modular_graphing(date, run_num, thresh, err, calip, True, extra)
    print("graphing")

def modular_graph_radial(date, run_num, thresh, err, calip, savefig):
    
    #extended_path = f"/images/{date}_run{run_num}/output/results/results_{date}_run{run_num}.csv"
    path = f"/images/{date}_run{run_num}/output/results/results_{date}_run{run_num}.csv"
    
    graph1 = graph.modular_graphing_radial(date, run_num,thresh, err, calip,True)
    print("graphing")

def generate_report(date, run_num, all_dims, issue_tiles, notes, figures, dummy):
    print("creating report.......")
    Report_writing.create_document(date, run_num, all_dims, issue_tiles, notes, figures, dummy)

def save_entries(entries, date, run_num):
    title = f"{date}_run{run_num}"
    output_folder = local_path.get_images_path(title) +"/output"
    os.makedirs(output_folder, exist_ok=True)
    entires_path = output_folder + "/index_raw.csv"
    box_1 = entries[0][0]
    box_2 = entries[0][1]
    box_3 = entries[1][0]
    box_4 = entries[1][1]
    box_5 = entries[2][0]
    box_6 = entries[2][1]
    box_7 = entries[3][0]
    box_8 = entries[3][1]
    
    entries_list = [box_1, box_2, box_3, box_4, box_5, box_6, box_7, box_8]
    with open(entires_path, "w", newline='') as csvfile:
        csv.writer(csvfile).writerows(entries_list)
    print(f"saved entries to: {entires_path}")

def check_in_frame(img):
    off = extract.det_clipped(img)
    off = off /180
    print(f"image is off by: {off}")
    if off == 0:
        return 0
    else: 
        return off
    
def check_in_frame_dum(img):
    off = 20/scale
    return off