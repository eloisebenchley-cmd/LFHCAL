import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import os
import json
import local_path

master = local_path.get_local_path() + "/master_doc.json"
with open(master, "r") as f:
    constants = json.load(f)
scale = constants["px to mm ratio"]

scale_error = constants["px to mm err"]
short_ideal = constants["expected short side"]
long_ideal = constants["expected long side"]
side_thresh = constants["sides err"]
radius_ideal = constants["expected radius"]
radius_err = constants["radial error"]
thick_ideal = constants["thickness expected"]
thick_err = constants["thickness error"]
caliper_dims = constants["caliper dimensions path"]
side_errs = constants["sides err"]
#caliper_dims = 'Caliper 2.csv'
#df2 = pd.read_csv(caliper_dims)

def rms_error(list1, list2): 
    list1 = np.array(list1)
    list2 = np.array(list2)
    err = list1 - list2
    sq = err**2
    rms = np.sqrt(np.mean(sq))
    return rms

TEXT_PROPS = dict(
    transform=None,       # will be set per-axis below
    verticalalignment='top',
    horizontalalignment='right',
    bbox=dict(boxstyle="round", facecolor='white', alpha=0.5)
)

def _add_rmse_label(ax, rmse, rmse_mean):
    """Place an RMSE annotation in the upper-right corner of *ax*."""
    ax.text(
        0.95, 0.95,
        f'RMSE: {rmse:.4f}, RMSE/Mean: {rmse_mean:.4f}',
        transform=ax.transAxes,
        verticalalignment='top',
        horizontalalignment='right',
        bbox=dict(boxstyle="round", facecolor='white', alpha=0.5)
    )

def caliper_vs_computer_sl(comp_csv, caliper_dims, savePlot, output_dir):
    df = pd.read_csv(comp_csv)
    df2 = pd.read_csv(caliper_dims)
    tilenums = []
    for i in range(df.shape[0]):
        tilenums.append(i+1)
    caliper_df = pd.read_csv(caliper_dims)
    fig, axes = plt.subplots(2, 1, figsize = (10,8))
    axes[0].plot(tilenums, caliper_df['short side'], '.', label = 'caliper')
    axes[0].plot(tilenums, df['short side'], 'x', label = 'computer')
    axes[0].set_title('Short Side')
    axes[0].axhline(short_ideal, color = 'black', linestyle = '--' )
    axes[0].axhline(short_ideal + side_errs, color = 'red', linestyle = '--', label = ' 0.1 mm error')
    axes[0].axhline(short_ideal - side_errs, color = 'red', linestyle = '--')
    axes[1].plot(tilenums, caliper_df['long side'], '.')
    axes[1].plot(tilenums, df['long side'], 'x')

    axes[1].set_title('Long Side')
    axes[0].legend()
    fig.supylabel("Dimension (mm)")
    fig.supxlabel("Tile Number")
   
    short_rms_error = rms_error(df['short side'], caliper_df['short side'])
    long_rms_error = rms_error(df['long side'], caliper_df['long side'])
    rms_mean_short = short_rms_error / np.mean(np.array(df['short side']))
    rms_mean_long = long_rms_error / np.mean(np.array(df["long side"]))

    _add_rmse_label(axes[0], short_rms_error, rms_mean_short)
    _add_rmse_label(axes[1], long_rms_error, rms_mean_long)

    fig.savefig(output_dir)
    print(f"caliper computer saved to: {output_dir}")
    return short_rms_error, long_rms_error

def caliper_radius_thickness(comp_csv, caliper_dims, savePlot, run_num, date):
    df = pd.read_csv(comp_csv)
   
    caliper_df = pd.read_csv(caliper_dims)
    tilenums = []
    for i in range(df.shape[0]):
        tilenums.append(i+1)
    
    fig, axes = plt.subplots(2, 1, figsize = (10,8))
    fig.supylabel("Dimension (mm)")
    fig.supxlabel("Tile Number")
    axes[0].plot(tilenums, caliper_df['diameter']/2, '.', label = "caliper")
    axes[0].plot(tilenums, df['Dimple Radius'], 'x', label = "computer")
    axes[0].set_title('Dimple')
    axes[0].legend()
    axes[1].plot(tilenums, caliper_df['thickness'], '.')
    axes[1].plot(tilenums, df['Tile Thickness'], 'x')
    axes[1].set_title('Thickness')

    output_dir = local_path.get_images_path(f"{date}_run{run_num}") + f"/output"
    dimple_rms_error = rms_error(df['Dimple Radius'], caliper_df['diameter']/2)
    thick_rms_error = rms_error(df['Tile Thickness'], caliper_df['thickness'])
    rms_mean_dimp = dimple_rms_error / np.mean(np.array(df['Dimple Radius']))
    rms_mean_thick = thick_rms_error / np.mean(np.array(df["Tile Thickness"]))

    _add_rmse_label(axes[0], dimple_rms_error, rms_mean_dimp)
    _add_rmse_label(axes[1], thick_rms_error, rms_mean_thick)

    fig.savefig(os.path.join(output_dir, f"dimp_thick_graphs.png"))
    out = str(os.path.join(output_dir, "dimp_thick_graphs.png"))
    print(f"dimple thickness saved to: {out}  ")
    return dimple_rms_error, thick_rms_error
   
def difference_caliper_computer(comp_csv, caliper_dims, savePlot, output_dir):
    fig, axes = plt.subplots(4,1, figsize = (10,16))
    fig.supylabel("Dimension (mm)")
    fig.supxlabel("Tile Number")
    df_comp = pd.read_csv(comp_csv)
    df_calip = pd.read_csv(caliper_dims)
    tilenums = []
    for i in range(df_comp.shape[0]):
        tilenums.append(i+1)
    short_diff = df_comp["short side"] - df_calip["short side"]
    long_diff = df_comp["long side"] - df_calip["long side"]
    dimple_diff = df_comp["Dimple Radius"] - df_calip["diameter"]/2
    thickness_diff = df_comp["Tile Thickness"] - df_calip["thickness"]
    lists = [short_diff, long_diff, dimple_diff, thickness_diff]
    titles = ["Short Side", "Long Side", "Dimple Radius", "Tile Thickness"]
    for i in range(len(short_diff)):
        for j in range(4):
            item = lists[j]
            if item[i] >= 0:
                axes[j].vlines(x=i+1, ymin=0, ymax=item[i])
            else:
                axes[j].vlines(x=i+1, ymin=item[i], ymax=0)
    axes[0].scatter(tilenums, short_diff, marker='x')
    axes[1].scatter(tilenums, long_diff, marker='x')
    axes[2].scatter(tilenums, dimple_diff, marker='x')
    axes[3].scatter(tilenums, thickness_diff, marker='x')
    for i in range(4):
        axes[i].axhline(0, color='black')
        axes[i].set_title(titles[i])
        if i <= 1:
            axes[i].axhline(side_errs, color='red', linestyle='--')
            axes[i].axhline(-side_errs, color='red', linestyle='--')

    short_rms_error = rms_error(df_comp["short side"], df_calip["short side"])
    short_mean_rms = short_rms_error / np.mean(np.array(df_comp["short side"]))
    _add_rmse_label(axes[0], short_rms_error, short_mean_rms)

    long_rms_error = rms_error(df_comp["long side"], df_calip["long side"])
    long_mean_error = long_rms_error / np.mean(np.array(df_comp["long side"]))
    _add_rmse_label(axes[1], long_rms_error, long_mean_error)

    dimp_rms = rms_error(df_comp["Dimple Radius"], df_calip["diameter"]/2)
    dimp_mean_rms = dimp_rms / np.mean(np.array(df_comp["Dimple Radius"]))
    _add_rmse_label(axes[2], dimp_rms, dimp_mean_rms)

    thick_rms_err = rms_error(df_comp["Tile Thickness"], df_calip["thickness"])
    thick_mean_rms = thick_rms_err / np.mean(np.array(df_comp["Tile Thickness"]))
    _add_rmse_label(axes[3], thick_rms_err, thick_mean_rms)

    output_title = output_dir + "/difference_caliper_computer.png"
    print(f"difference graph saved to: {output_title}")
    plt.savefig(output_title)
    plt.show()
    

def long_short_v_thresh(comp_csv, savePlot, run_num, date, long_ideal, short_ideal, side_thresh):
    df = pd.read_csv(comp_csv)
    tilenums = df['tile number']
    fig, axes = plt.subplots(2, 1, figsize = (10,6))
    fig.supylabel("Dimension (mm)")
    fig.supxlabel("Tile Number")
    axes[0].plot(tilenums, df['short side'], 'x')
    axes[0].axhline(y = short_ideal, color = "g")
    axes[0].axhline(y = short_ideal+ side_thresh, color = "b", linestyle = '--')
    axes[0].axhline(y = short_ideal - side_thresh, color = "b", linestyle = '--')
    axes[0].set_title('Short Side')
    axes[1].plot(tilenums, df['long side'], 'x')
    axes[1].axhline(y = long_ideal, color = "g")
    axes[1].axhline(y = long_ideal+ side_thresh, color = "b", linestyle = '--')
    axes[1].axhline(y = long_ideal - side_thresh, color = "b", linestyle = '--')
    axes[1].set_title('Long Side')
    output_dir = f"images/{date}_run{run_num}/output"

    fig.savefig(os.path.join(output_dir, f"Side_thresh_graphs.png"))

    plt.show(block=False)
    plt.close(fig)


def modular_graphing(date, run_num, treshhold_lines, error_bars, include_calipered_data, savefig, extra):
    csv_path = local_path.get_images_path(f"{date}_run{run_num}") + f"/output/results/results_{date}_run{run_num}.csv"
    title = f"{date}_run{run_num}"
    df = pd.read_csv(csv_path)
    try:
        tilenums = df['tile number']
    except Exception as e:
        tilenums = []
        for i in range(len(df['long side'])):
            tilenums.append(i+1)
    fig, axes = plt.subplots(2, 1, figsize = (10,6))
    fig.supylabel("Dimension (mm)")
    fig.supxlabel("Tile Number")
    axes[0].plot(tilenums, df['short side'], 'x')
    combo_str = ""
    if treshhold_lines:
        axes[0].axhline(y = short_ideal, color = "g")
        axes[0].axhline(y = short_ideal+ side_thresh, color = "b", linestyle = '--')
        axes[0].axhline(y = short_ideal - side_thresh, color = "b", linestyle = '--')
        combo_str = combo_str + "_thresh"
    axes[0].set_title('Short Side')
    axes[1].plot(tilenums, df['long side'], 'x')
    if treshhold_lines:
        axes[1].axhline(y = long_ideal, color = "g")
        axes[1].axhline(y = long_ideal+ side_thresh, color = "b", linestyle = '--')
        axes[1].axhline(y = long_ideal - side_thresh, color = "b", linestyle = '--')
    if error_bars:
        short_err = np.array(df['short err'])
        long_err = np.array(df['long err'])
        axes[0].errorbar(tilenums, df['short side'], yerr=short_err, fmt ='x', label = 'Calculated Error')
        axes[1].errorbar(tilenums, df['long side'], yerr=long_err, fmt = 'x')
        combo_str = combo_str + "_errorbars"
    if include_calipered_data:
        axes[0].plot(tilenums, df2['short side'], '.', label = 'Caliper Measurement')
        axes[1].plot(tilenums, df2['long side'], '.')
        combo_str = combo_str + "_calipers" 
    axes[1].set_title('Long Side')
    output_dir = local_path.get_images_path(title) + f"/output/results/Side_graphs_with" + combo_str + ".png"
    if savefig:
        fig.savefig(output_dir)

    plt.show(block=False)
    plt.close(fig)
    return output_dir

def modular_graphing_radial(date, run_num, treshhold_lines, error_bars, include_calipered_data, savefig):
    csv_path = local_path.get_images_path(date, run_num) + f"/output/results/results_{date}_run{run_num}.csv"

    df = pd.read_csv(csv_path)
    tilenums = df['tile number']
    fig, axes = plt.subplots(2, 1, figsize = (10,6))
    fig.supylabel("Dimension (mm)")
    fig.supxlabel("Tile Number")
    axes[0].plot(tilenums, df['Dimple Radius'], 'x')
    combo_str = ""
    if treshhold_lines:
        axes[0].axhline(y = radius_ideal, color = "g")
        axes[0].axhline(y = radius_ideal + radius_err, color = "b", linestyle = '--')
        axes[0].axhline(y = radius_ideal - radius_err, color = "b", linestyle = '--')
        combo_str = combo_str + "_thresh"

    axes[0].set_title('Dimple Radius')
    axes[1].plot(tilenums, df['Tile Thickness'], 'x')
    if treshhold_lines:
        axes[1].axhline(y = thick_ideal, color = "g")
        axes[1].axhline(y = thick_ideal+ thick_err, color = "b", linestyle = '--')
        axes[1].axhline(y = thick_ideal - thick_err, color ="b", linestyle = '--')
    if error_bars:
        short_err = np.array(df['Radius Error'])
        long_err = np.array(df['Thickness Error'])
        axes[0].errorbar(tilenums, df['Dimple Radius'], yerr=short_err, fmt ='x', label = 'Calculated Error')
        axes[1].errorbar(tilenums, df['Tile Thickness'], yerr=long_err, fmt = 'x')
        combo_str = combo_str + "_errorbars"

    if include_calipered_data:
        caliper_df = pd.read_csv(caliper_dims)
        axes[0].plot(tilenums, caliper_df['dimple']/2, '.', label = 'Caliper Measurement')
        axes[1].plot(tilenums, caliper_df['thickness'], '.')
        combo_str = combo_str + "_calipers"
    axes[1].set_title('Thickness')
    title = f"{date}_run{run_num}"
    output_dir = local_path.get_images_path(title) + f"/output/results/Radial_graphs_with" + combo_str + ".png"
    if savefig:
        fig.savefig(output_dir)

    plt.show(block=False)
    plt.close(fig)
    return output_dir

#difference_caliper_computer("/home/lfhcal24/package/computer_total.csv", "/home/lfhcal24/package/true_total.csv", True)