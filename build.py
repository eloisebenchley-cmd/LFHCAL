import os 
import pathlib
import shutil
import subprocess
## replace the file that says GUI_Control whatever with your GUI file and the icon file with your app icon file
##make sure you run this in the project folder
#also make sure you have pyinstaler
print("Cleaning old build")
shutil.rmtree("dist", ignore_errors=True)
shutil.rmtree("build", ignore_errors= True)
if os.path.exists("GUI_Control_sep_window.spec"):
    os.remove("GUI_Control_sep_window.spec")
print("building app")
result = subprocess.run([
    "pyinstaller", 
    "--onedir", 
    "--add-data", "master_doc.json:.", 
    "--hidden-import", "PIL._tkinter_finder",
    "GUI_Control_sep_window.py"
])
shutil.copy("/home/lfhcal24/package/icon.png", "/home/lfhcal24/package/dist/GUI_Control_sep_window/icon.png")
if result.returncode != 0:
    print("build failed")
print("setting permissions")
os.chmod("/home/lfhcal24/package/dist/GUI_Control_sep_window/GUI_Control_sep_window", 0o755)
print("first steps done")

app_path = "/home/lfhcal24/package/dist/GUI_Control_sep_window/GUI_Control_sep_window"
icon_path = "/home/lfhcal24/package/icon.png"
desktop_entry = f"""[Desktop Entry]
Name = Tile Scan 5.0
Exec = {app_path}
Icon = {icon_path}
Type = Application
Terminal = false
Categories = Utility;
"""
## if stuff is crashing replace exec with Exec = bash -c "{app_path} > /tmp/myapp.log 2>&1"
### then run "cat /tmp/myapp.log" to see the log of what caused a crash
desktop_path = pathlib.Path.home() /".local/share/applications/myapp.desktop"
desktop_path.write_text(desktop_entry)
os.chmod(desktop_path, 0o755)
subprocess.run(["update-desktop-database", str(pathlib.Path.home() / ".local/share/applications")])
print("done!")
