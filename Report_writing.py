from docx import Document
from docx.shared import Pt, RGBColor, Inches, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import pandas as pd
import os
import sys
import numpy as np
from PIL import Image, ImageEnhance
import copy
import re
import build_template
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import filtering as filtering
from pathlib import Path
import local_path


def add_note(message, date, run_num):

    title = f"{date}_run{run_num}"
    path = local_path.get_images_path(title) + f"/output/results/{title} notes.txt"
    if not os.path.exists(path):
        with open(path, "w") as f:
            pass
    with open(path, "r") as log:
        content = log.read()
    if message not in content:
        with open(path, "a") as log:
            log.write("\n" + message)


def clear_notes(date, run_num):
    title = f"{date}_run{run_num}"
    path = local_path.get_images_path(title) + f"/output/results/{title} notes"
    with open(path, "w") as log:
        pass


def consolidate_notes(date, run_num):

    title    = f"{date}_run{run_num}"
    path     = local_path.get_images_path(title) + f"/output/results/{title} notes.txt"

    if not Path(path).is_file():
        return

    with open(path, "r") as f:
        raw = f.read()

    lines = list(dict.fromkeys(ln.strip() for ln in raw.splitlines() if ln.strip()))

    TEMPLATES = [
        (
            "Suggest removing and rescanning this tile due to inaccurate measurements."
            " All dimensions returned as unbiased mean",
            "Issues experienced in analyzing side lengths from tiles {tiles}"
            " Suggest removing and rescanning these tiles due to inaccurate measurements."
            " All dimensions returned as unbiased mean",
        ),
        (
            "Suggest removing and rescanning this tile due to inaccurate measurements."
            " All dimensions returned as 0",
            "Issues experienced in analyzing side lengths from tiles {tiles}"
            " Suggest removing and rescanning these tiles due to inaccurate measurements."
            " All dimensions returned as 0",
        ),
        (
            "failed to present any counts within filtered bounds."
            " Likely caused by low image quality. We suggest rescanning the tile",
            "Tiles {tiles} failed to present any counts within filtered bounds."
            " Likely caused by low image quality. We suggest rescanning these tiles."
            " Histograms for each are included below in the graphs section.",
        ),
    ]

    # ── Group lines by template ───────────────────────────────────────────────
    # matched_groups: { template_index: [tile_numbers] }
    matched_groups: dict[int, list[int]] = {i: [] for i in range(len(TEMPLATES))}
    unmatched: list[str] = []

    for line in lines:
        found = False
        for idx, (suffix, _) in enumerate(TEMPLATES):
            if suffix in line:
                # Extract the first integer in the line as the tile number
                nums = re.findall(r'\d+', line)
                if nums:
                    matched_groups[idx].append(int(nums[0]))
                found = True
                break
        if not found:
            unmatched.append(line)

    # ── Build consolidated output ─────────────────────────────────────────────
    consolidated: list[str] = []

    for idx, (_, template) in enumerate(TEMPLATES):
        tile_list = matched_groups[idx]
        if not tile_list:
            continue
        tile_list_sorted = sorted(set(tile_list))
        tiles_str = ", ".join(str(t) for t in tile_list_sorted)
        consolidated.append(template.format(tiles=tiles_str))

    # Unmatched lines go at the end, unchanged
    consolidated.extend(unmatched)
    consolidated = list(dict.fromkeys(consolidated))
    #print(consolidated)
    clear_notes(date, run_num)
    with open(path, "w") as f:
        f.write("\n".join(consolidated))

    print(f"Notes consolidated: {path}")


def add_dataframe_table(doc, df, style="Table Grid",
                        header_font_size=10, body_font_size=9):
    df = df.copy()
    numeric_cols = df.select_dtypes(include="number").columns
    df[numeric_cols] = df[numeric_cols].round(2)

    table = doc.add_table(rows=1, cols=len(df.columns))
    table.style = style

    header_cells = table.rows[0].cells
    for i, col_name in enumerate(df.columns):
        paragraph = header_cells[i].paragraphs[0]
        run = paragraph.add_run(str(col_name))
        run.bold = True
        run.font.size = Pt(header_font_size)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for _, row in df.iterrows():
        row_cells = table.add_row().cells
        for i, value in enumerate(row):
            paragraph = row_cells[i].paragraphs[0]
            run = paragraph.add_run(str(value))
            run.font.size = Pt(body_font_size)
            if df.columns[i] in numeric_cols:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            else:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT


def add_table_to_doc(doc: Document, df):
    table = doc.add_table(rows=1, cols=len(df.columns))
    table.style = "Table Grid"

    header_cells = table.rows[0].cells
    for i, col_name in enumerate(df.columns):
        header_cells[i].text = str(col_name)

    for _, row in df.iterrows():
        row_cells = table.add_row().cells
        for i, value in enumerate(row):
            row_cells[i].text = str(value)

    return table


def get_all_dims(date, run_number, string):
    title = f"{date}_run{run_number}"
    path = local_path.get_images_path(title) + f"/output/results/results_{title}.csv"
    df = pd.read_csv(path)
    tile_num = df["tile number"].astype(int)
    short  = round(df["short side"], 2).astype(str) + "±" + round(df["short err"],   2).astype(str)
    long   = round(df["long side"],  2).astype(str) + "±" + round(df["long err"],    2).astype(str)
    radius = round(df["Dimple Radius"], 2).astype(str) + "±" + round(df["Radius Error"]).astype(str)
    thick  = round(df["Tile Thickness"], 2).astype(str) + "±" + round(df["Thickness Error"], 2).astype(str)
    df = pd.DataFrame({
        "Tile Number":    tile_num,
        "Short Side (mm)": short.tolist(),
        "Long Side":       long.tolist(),
        "Dimple Radius":   radius.tolist(),
        "Tile Thickness":  thick.tolist()
    })
    return df


def create_document(date, run_number, all_dims, odd_ones, add_notes, include_graphs, dummy=None):
    doc = build_template.create_document_with_header()
    run_title   = f"{date}_run{run_number}"
    results_dir = local_path.get_images_path(run_title) + "/output/results"

    df = pd.read_csv(results_dir + f"/results_{run_title}.csv")

    heading = doc.add_heading("Report for " + str(date) + " Run " + str(run_number), level=0)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER

    wrongdf, correctdf = filtering.return_outsideTH_indicies(df, date, run_number)

    doc.add_heading("General Run Info", level=2)
    summary, stats = create_stats_df(correctdf, wrongdf)
    doc.add_paragraph(summary)
    doc.add_heading("Statistics", level=2)
    add_dataframe_table(doc, stats)

    if all_dims:
        doc.add_heading("Dimensions of All Tiles")
        df2 = get_all_dims(date, run_number, "Meep")
        add_dataframe_table(doc, df2)

    if odd_ones:
        doc.add_heading("Misshapen Tiles with Indicies")
        wrongdf2 = filtering.generate_report(wrongdf, df)
        add_table_to_doc(doc, wrongdf2)

    if add_notes:
        extraction_notes = results_dir + "/extraction_notes.txt"
        if Path(extraction_notes).is_file():
            doc.add_heading("Extraction Notes", level=2)
            with open(extraction_notes, "r") as log:
                for line in log:
                    line = line.strip()
                    if line:
                        doc.add_paragraph(line, style="List Bullet")

        analysis_notes = results_dir + f"/{run_title} notes.txt"
        print(f"REPORT WRITING: looking for notes at {analysis_notes} ")

        if Path(analysis_notes).is_file():
            # Collapse repeated per-tile messages into single consolidated lines
            # before writing them into the document.
            consolidate_notes(date, run_number)
            doc.add_heading("Analysis Notes", level=2)
            with open(analysis_notes, "r") as log:
                for line in log:
                    line = line.strip()
                    if line:
                        doc.add_paragraph(line, style="List Bullet")

    if include_graphs:
        folder_path = Path(results_dir)
        images = sorted([f for f in folder_path.iterdir()
                         if f.is_file() and f.suffix.lower() == ".png"])
        for image_path in images:
            doc.add_picture(str(image_path), width=Inches(6))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            doc.add_paragraph("")

    out_path = 'reports/' + str(date) + '_run' + str(run_number) + '_report.docx'
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    doc.save(out_path)
    print(f"Document saved to: {os.path.abspath(out_path)}")


def create_stats_df(right_df, wrong_df):
    num_wrong = wrong_df.shape[0]#len(wrong_df['Tile Number'])
    num_right = right_df.shape[0]#len(right_df["tile number"])
    titles_arr    = np.array(["Short Side", "Long Side", "Dimple Radius", "Tile Thickness"])
    short_side    = np.array(right_df["short side"])
    long_side     = np.array(right_df["long side"])
    dimple_radius = np.array(right_df["Dimple Radius"])
    thickness     = np.array(right_df["Tile Thickness"])

    short      = round(np.mean(short_side), 2)
    short_std  = np.std(short_side)
    long       = round(np.mean(long_side), 2)
    long_std   = np.std(long_side)
    dimple     = round(np.mean(dimple_radius), 2)
    dimple_std = np.std(dimple_radius)
    thick      = np.mean(thickness)
    thick_std  = np.std(thickness)

    mean_arr           = [short, long, dimple, thick]
    standard_deviation = [short_std, long_std, dimple_std, thick_std]

    total_num_tiles = num_wrong + num_right
    per_wrong       = num_wrong / total_num_tiles
    stats_df = pd.DataFrame({" ": titles_arr, "Mean": mean_arr, "S.D.": standard_deviation})
    string = (f" Number of Tiles  {total_num_tiles}\n"
              f"    Number of tiles within Parameter: {total_num_tiles - num_wrong}\n"
              f"    Number of tiles outside of parameters: {num_wrong}\n"
              f"    Percent of tiles within parameters: {1 - per_wrong:.3f}\n"
              f"    Percent of tiles outside of parameters: {per_wrong:.3f}")
    return string, stats_df


if __name__ == "__main__":
    
    create_document(20260226, 1, True, True, True, False)