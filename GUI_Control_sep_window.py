import tkinter as tk
from tkinter import *
from tkinter import ttk
from tkinter.ttk import Progressbar
from tkinter import Toplevel
import subprocess as sub
import sys
import math 
import cv2
from cv2 import (VideoCapture, namedWindow, imshow, waitKey, destroyWindow, imwrite, CAP_PROP_EXPOSURE) # type: ignore

import numpy as np
import time
import serial
from PIL import Image, ImageTk
import pathlib
import glob
import threading
import datetime
import matplotlib.pyplot as plt
import calibration

#from Graphings import Graphing_GUI
import re
from datetime import date
import os
import json
from pathlib import Path
import analysis_helper as analyzer
from toggle_buttons import make_toggle_button
from graphing_window import GraphingWindow
from datetime import date
import os
import json
from pathlib import Path
import analysis_helper as analyzer
import local_path

BRIGHT_IMAGE = 50
SAVE_PRE_GO = False
BRIGHT_NEC = True
#Variables to keep track of the relay on/off and the three motor positions
relayStatus=None
motor1Pos=0
motor2Pos=0
motor3Pos=0

#Connect to motor and relay serial ports
relaySerPort = serial.Serial("/dev/ttyACM0", 19200, timeout=1)
motorSerPort = serial.Serial("/dev/ttyUSB0",9600,timeout=None)

#Motor set up
motorSerPort.write("F,A1M2,A2M2,A3M2,R".encode())

#Camera set up
global cap 
cap = VideoCapture(1)
cap.set(3,1600) #width=640
cap.set(4,1200) #height=480



#Move all motors in the negative direction toward their limit switch and reset zeros
def home():
    command="C,"
    command+="S1M-50,I1M-0,"#Move X back to limit switch
    command+="S2M-50,I2M-0,"#Move y back
    command+="S3M-50,I3M-0,"#Move z back

    command+="I2M25400,I1M25400,I3M100,"#Move y into position then x
    command+="IA1M-0,IA2M-0,IA3M-0,"#set 0 position
    command+="R"
    motorSerPort.write(command.encode())
#Move relative amount
def move(x,y,z):
    x=x*2000
    y=y*2000
    z=z*2000

    command="C,"
    if(x!=0):
        command+="I1M"+str(int(x))+","
    if(y!=0):
        command+="I2M"+str(int(y))+","
    if(z!=0):
        command+="I3M"+str(int(z))+","

    command+="R"
    motorSerPort.write(command.encode())
#Go to position x,y,z in the order defined by "order="
def goToPos(x,y,z,order=("x","y","z")):
    x=x*2000
    y=y*2000
    z=z*2000

    x=round(x)
    y=round(y)
    z=round(z)

    command="C,"
    commandX="IA1M"+str(int(x))+","
    commandY="IA2M"+str(int(y))+","
    commandZ="IA3M"+str(int(z))+","

    for i in order:
        if i=="x":command+=commandX
        if i=="y":command+=commandY
        if i=="z":command+=commandZ

    command+="R"
    motorSerPort.write(command.encode())

#Go to position specified by our gui
def goToScale(value):
    print(xScale.get(),yScale.get(),zScale.get())
    goToPos(xScale.get(),yScale.get(),zScale.get())

#Check the relay status and update the button
_relay_after_id = None
_motor_after_id = None

def checkRelayLoop():
    global relayStatus,_relay_after_id
    status=relaySerPort.read(relaySerPort.inWaiting()).decode("utf-8")

    if(status.find("on")>0):
        relayButton.config(text="Relay: on")
        relayButton.config(bg="lightgreen")
        relayStatus="on"
    elif(status.find("off")>0):
        relayButton.config(text="Relay: off")
        relayButton.config(bg="lightpink")
        relayStatus="off"
    else:
        relayButton.config(text="ERROR")
        relayButton.config(bg="orange")
        relayStatus=None

    #Send the serial message that we will read next time we loop
    relaySerPort.write("relay read 0\n\r".encode())

    #Keep running this loop every 200ms
    _relay_after_id = root.after(200,checkRelayLoop)

#Read motor positions, update gui and global variables
def checkMotorLoop():
    global motor1Pos, motor2Pos, motor3Pos, _motor_after_id


    motorSerPort.read_all()
    motorSerPort.write("C".encode())

    #check if the motor is busy
    motorSerPort.write("V".encode())
    global status
    status=motorSerPort.read(1).decode()
    if status=="R":#only read motor positions if not busy

        x,y,z=None,None,None

        try:
            motorSerPort.write('C,X,R'.encode())
            x=int(motorSerPort.read(10).decode()[0:-1])
            if xScale.get()!=x/2000 and motor1Pos!=x/2000:#update gui
                xScale.set(x/2000)

            motor1Pos=x/2000
        except Exception as e:
            print("error reading X")
            print(e)

        try:

            motorSerPort.write('C,Y,R'.encode())
            y=int(motorSerPort.read(10).decode()[0:-1])
            if yScale.get()!=y/2000 and motor2Pos!=y/2000:
                yScale.set(y/2000)

            motor2Pos=y/2000
        except Exception as e:
            print("error reading Y")
            print(e)

        try:

            motorSerPort.write('C,Z,R'.encode())
            z=int(motorSerPort.read(10).decode()[0:-1])

            if zScale.get()!=z/2000 and motor3Pos!=z/2000:
                zScale.set(z/2000)

            motor3Pos=z/2000
        except Exception:
            print("error reading Z")

    #check motors every 50ms
    _motor_after_id = root.after(50,checkMotorLoop)


def triggerNextUpdate(self):
    self._after_id = root.after(250, lambda: self.updateLoop())

def cancel(self):
    if hasattr(self, '_after_id') and self._after_id is not None:
        root.after_cancel(self._after_id)
        self._after_id = None

#kill active programs
def kill():
    motorSerPort.write("K".encode())
    c.kill()
    t.kill()
    # Kill BigScan if it exists
    if 'big_scan_instance' in globals():
        big_scan_instance.kill()

#quit gui
def quit():
    global _relay_after_id, _motor_after_id
    if _relay_after_id is not None:
        root.after_cancel(_relay_after_id)

    if _motor_after_id is not None:
        root.after_cancel(_motor_after_id)   # fixed typo: after_calcel → after_cancel

    for instance in (c,t):
        instance.cancel()
    if 'big_scan_instance' in globals():
        big_scan_instance.cancel()

    cap.release()
    try:
        relaySerPort.close()
    except Exception:
        pass
    try:
        motorSerPort.close()
    except Exception:
        pass
    root.destroy()
    sys.exit(0)   # fixed typo: sys.exist → sys.exit
    

#Functions to toggle relay
def relayOn():
    relaySerPort.write("relay on 0\n\r".encode())
def relayOff():
    relaySerPort.write("relay off 0\n\r".encode())

def toggleRelay():
    global relayStatus
    if relayStatus == "on":
        relayOff()
    elif relayStatus=="off":
        relayOn()


#Manual imaging
def takeImage():
    print("Taking Image...")

    cap.set(cv2.CAP_PROP_BUFFERSIZE,1)#How many images to store in the queue

    #Set brightness 0 for dark image
    cap.set(cv2.CAP_PROP_BRIGHTNESS, 0)#Brightness from 0 to 127
    #Take 10 photos before we take the real one so the camera has a chance to calibrate
    for i in range(10):
        ret, img = cap.read()
    ret, darkImg = cap.read()

    #set brightness 127 for bright image
    cap.set(cv2.CAP_PROP_BRIGHTNESS, BRIGHT_IMAGE)
    for i in range(10):
        ret, img = cap.read()
    ret, brightImg = cap.read()

    # Build save path using local_path so images always land in the right place
    images_root = Path(local_path.get_local_path()) / "images" / "manual_imgs"
    
    prevRuns = list(images_root.glob("run *"))
    

    #repeat n times
    nframes = int(nImages.get())
    for i in range(nframes):
        ret, img = cap.read()
        timestr = time.strftime("%Y%m%d-%H%M%S")
        base = images_root / f"{timestr}"
        imwrite(str(base) + "_dark.png",   darkImg)
        imwrite(str(base) + "_bright.png", brightImg)

#Manually trigger janus
def runJanus():
    p=sub.Popen(["sudo","./JanusC"],stdout=sys.stdout,stdin=sub.PIPE,shell=False,stderr=sub.DEVNULL,cwd="/home/lfhcal24/Janus_5202_3.6.0_20240514_linux/bin/")
    time.sleep(2)
    print("s")
    p.stdin.write("s".encode()+b"\n")
    p.stdin.flush()

    #How long to run janus hear
    time.sleep(9000)

    print("q")
    p.stdin.write("q".encode())
    p.stdin.flush()


#x and y of input and output containers
INPUTX=-1.32
INPUTY=7.75
OUTPUTX=-1.32
OUTPUTY=-10.72

#Position to take picture in
CAMERAY= 1.53
CAMERAX=-12.60
CAMERAZ=5.5

#This is the strontium 90 scan code 
class TileScan:
    def __init__(self):

        #TILE SIZE IN BOTH DIRECTIONS
        self.tileWidth=4
        self.tileHeight=4

        #x,y,z coord of the translation stage when all three tiles are aligned
        self.tileCenterX=0.48
        self.tileCenterY=0.25
        self.tileCenterZ=-0.005

        #matrix of 5x5 positions in tile
        self.tileXDivisions=4
        self.tileYDivisions=4

        #How long each step in the x/y direction is
        self.xStepDist=self.tileWidth/self.tileXDivisions
        self.yStepDist=self.tileHeight/self.tileYDivisions

        #Keep track of current step location
        self.currentStep=None
        self.currXIndex=None
        self.currYIndex=None

        #How long the Janus scan will run for
        self.janusTime=9000#seconds

        #Keep track of delays and positional targets
        self.waitUntil=datetime.datetime.now()
        self.positionGoal=(None,None,None)

        #Whether or not to trigger the Janus application; False will still run the sequence but not trigger Janus
        self.runJanus=True

        self.janusProcess=None

        self._after_id = None

    def start(self):
        self.currentStep="start"
        self.currXIndex=0
        self.currYIndex=0
    
    def kill(self):
        self.currentStep=""
        self.positionGoal=(None,None,None)
    
    def goToPos(self,x,y,z,order=("z","x","y")):
        x=round(x*2000)/2000
        y=round(y*2000)/2000
        z=round(z*2000)/2000

        self.positionGoal=(x,y,z)
        goToPos(x,y,z,order)

    #Keep calling this function to keep looping
    def triggerNextUpdate(self):
        root.after(250,lambda: self.updateLoop())

    def updateLoop(self):
        global motor1Pos, motor2Pos, motor3Pos

        #Don't do anything if motor is busy
        motorSerPort.write("V".encode())
        status=motorSerPort.read(1).decode()
        if status!="R":
            self.triggerNextUpdate()
            return

        #Don't do anything if we're not on a step
        if self.currentStep=="":
            self.triggerNextUpdate()
            return

        #If we haven't reached our target position don't do anything
        if (motor1Pos,motor2Pos,motor3Pos) != self.positionGoal and self.positionGoal != (None,None,None):
            self.triggerNextUpdate()
            return
        
        #if we are waiting 
        if datetime.datetime.now()<self.waitUntil:
            self.triggerNextUpdate()
            return

        #Step 1: Open Janus
        if self.currentStep=="start":
            self.goToPos(self.tileCenterX,self.tileCenterY,self.tileCenterZ)

            if self.runJanus:
                self.janusProcess=sub.Popen(["sudo","./JanusC"],stdout=sys.stdout,stdin=sub.PIPE,shell=False,stderr=sub.DEVNULL,cwd="/home/lfhcal24/Janus_5202_3.6.0_20240514_linux/bin/")
                self.waitUntil=datetime.datetime.now()+datetime.timedelta(seconds=2)
            self.currentStep="wait for janus to open"

            
        #Wait for Janus to run a certain amount of time
        elif self.currentStep=="wait for janus to open":
            self.currentStep="wait for janus"

            if(self.runJanus):
                self.janusProcess.stdin.write("h".encode()+b"\n")
                self.janusProcess.stdin.flush()
                print("h")
                time.sleep(1)

                self.janusProcess.stdin.write("H".encode()+b"\n")
                self.janusProcess.stdin.flush()
                print("H")
                time.sleep(1)

                self.janusProcess.stdin.write("q".encode()+b"\n")
                self.janusProcess.stdin.flush()
                print("q")
                time.sleep(1)


        #Go to scan position
        elif self.currentStep=="wait for janus" or self.currentStep=="increment":
            self.currentStep="go to scan"

            #center of tile
            x=self.tileCenterX
            y=self.tileCenterY
            z=self.tileCenterZ

            #corner of tile
            x-=self.tileWidth/2
            y-=self.tileHeight/2

            #center of corner scan area
            x+=self.xStepDist/2
            y+=self.yStepDist/2

            x+=self.xStepDist*self.currXIndex
            y+=self.yStepDist*self.currYIndex

            self.goToPos(x,y,z)
            
        #Do scan
        elif self.currentStep=="go to scan":
            self.currentStep="do scan"

            print("s")
            self.janusProcess.stdin.write("s".encode()+b"\n")
            self.janusProcess.stdin.flush()

            #HOW MANY SECONDS OF TAKING STRONTIUM 90 DATA
            self.waitUntil=datetime.datetime.now()+datetime.timedelta(seconds=self.janusTime)
            
        #Go to next scan position
        elif self.currentStep=="do scan":
            self.currentStep="increment"
            #increment scan location
            if(self.currXIndex%2==0):
                if self.currYIndex==self.tileYDivisions-1:
                    self.currXIndex+=1
                else:
                    self.currYIndex+=1
            else:
                if self.currYIndex==0:
                    self.currXIndex+=1
                else:
                    self.currYIndex-=1
            
            if(self.currXIndex>=self.tileXDivisions):
                self.currentStep=None

                self.janusProcess.stdin.write("h".encode()+b"\n")
                self.janusProcess.stdin.flush()
                print("h")
                time.sleep(1)

                self.janusProcess.stdin.write("H".encode()+b"\n")
                self.janusProcess.stdin.flush()
                print("H")
                time.sleep(1)

                self.janusProcess.stdin.write("q".encode()+b"\n")
                self.janusProcess.stdin.flush()
                print("q")
                time.sleep(1)

                self.janusProcess.stdin.write("q".encode()+b"\n")
                self.janusProcess.stdin.flush()
                print("q")
            else:
                print("new x y",self.currXIndex,self.currYIndex)

        self.triggerNextUpdate()


####################################################################################################
# Graphing window — behaviour lives in graphing_window.py
# Instantiated once here so the same window object is reused across calls.
_graphing_window = None

def open_window_graphing():
    global _graphing_window
    if _graphing_window is None:
        _graphing_window = GraphingWindow(parent=frm)
    _graphing_window.open()
####################################################################################################
# This section of code is for calibrating the pixels to millimeters ratio 
def pixel_img():

    print("Taking Image...")
    print("sat",cap.get(cv2.CAP_PROP_SATURATION))
    print("exposure",cap.get(cv2.CAP_PROP_EXPOSURE))
    print("contrast",cap.get(cv2.CAP_PROP_CONTRAST))
    print("gain",cap.get(cv2.CAP_PROP_GAIN))

    print(cap.get(cv2.CAP_PROP_BRIGHTNESS))

    cap.set(cv2.CAP_PROP_BUFFERSIZE,1) #How many images to store in the queue

    #Set brightness 0 for dark image
    cap.set(cv2.CAP_PROP_BRIGHTNESS, 0) #Brightness from 0 to 127
    #Take 10 photos before we take the real one so the camera has a chance to calibrate
    for i in range(10):
        ret, img = cap.read()

    ret, img = cap.read()
    if not ret:
        print("Failed to grab frame")
        return None
    
    return img


#global points 
points = []

#function that does the actual computation
def click_event(event, x, y, flags, params):

    img = params
    if event == cv2.EVENT_LBUTTONDOWN:
        points.append((x, y))
        cv2.circle(img, (x, y), 3, (0, 0, 255), -1)
        cv2.imshow("Image", img)
        
        if len(points) == 8:
            calibration.calibrate_plain(points)
            print("calibration complete")

    return

def update_calibration(ratio, err):
    master_doc_path = Path(local_path.get_local_path()) / "master_doc.json"
    with open(master_doc_path, "r") as f:
        data = json.load(f)
    data["px to mm ratio"] = ratio
    data["px to mm err"] = err
    with open(master_doc_path, "w") as f:
        json.dump(data, f, indent=2)
    
def pixel_calibration():
    points.clear()
    goToPos(CAMERAX, CAMERAY, CAMERAZ)
    state = {'answer': '', 'answer2': ''}

    pixel_window = Toplevel(frm)
    pixel_window.geometry("700x400")
    pixel_window.title("Pixel_Calibration_Terminal")

    output_frame = tk.Frame(pixel_window)
    output_frame.grid(row=1, column=0, columnspan=15, pady=20, sticky="nsew")

    output_scrollbar = tk.Scrollbar(output_frame)
    output_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    output_text = tk.Text(output_frame, wrap="word", yscrollcommand=output_scrollbar.set, height=15, width=80, bg="white", fg="black")
    output_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)


    class TextRedirector:
        def __init__(self, widget):
            self.widget = widget
        def write(self, message):
            self.widget.insert(tk.END, message)
            self.widget.see(tk.END)  # auto-scroll
        def flush(self):
            pass  # required for Python 3 compatibility

    output_scrollbar.config(command=output_text.yview)

    def on_yes_click():
        if state['answer'] == '':
            state['answer'] = 'y'
            takingImg()
        elif state['answer'] != '':
            state['answer2'] = 'y'
            takingTile()

    sys.stdout = TextRedirector(output_text)
    sys.stderr = TextRedirector(output_text)

    # YES and KILL buttons for pixel calibration 
    yes_button = ttk.Button(pixel_window, text="Yes", command=on_yes_click)
    yes_button.grid(column=2, row=10, padx=10,sticky='w') 

    kill_button = tk.Button(pixel_window, text="Kill", bg="red", command=kill)
    kill_button.grid(column=2, row=10, padx=10, sticky='e')

    print('\nPlease place the measuring tile on the suction cup\n')
    relayOn()

    print('Are you ready? (y)\n')


    def takingImg():
        if state['answer'].lower() == 'y':
            # Build save path using local_path so images always land in the right place
            directory = local_path.get_local_path() + "/images/00000000_run0"
            for i in range(10):
                ret, img = cap.read()
            ret, img_main = cap.read()
            # Set camera properties
            cap.set(cv2.CAP_PROP_BRIGHTNESS, 1)  # Brightness from 0 to 127
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # image queue size
            
            # Throw away 10 images while camera calibrates
            for i in range(10):
                ret, img = cap.read()
            
            # Take dark image
            ret, img = cap.read()
            ret, img = cap.read()  # do it twice to make sure buffer is clear
            timestr = time.strftime("%Y%m%d-%H:%M:%S")
            
            im_name = "run0000_box0_tile0_00000000-00_00_00_dark.png"
            imwrite((directory + im_name), img)

            print('\nPlease select the 8 points in order)')

            # Show image and set callback
            cv2.imshow("Image", img)
            cv2.setMouseCallback("Image", click_event, img)

            while True:
                key = cv2.waitKey(20) & 0xFF
                if len(points) == 8:
                    break

            cv2.destroyWindow("Image")
            print('Ready to take tile? (y)\n')

    def takingTile():
        if state['answer2'].lower() == 'y':
            relayOff() 
            pixel_window.destroy()



####################################################################################################

#Function to open a new window for the 200 tile scan
def open_window_scan():

    new_window = Toplevel(frm)
    new_window.geometry("800x800")
    new_window.title("Tile Holder Setup")

    for col in range(15): 
        new_window.grid_columnconfigure(col, weight=1)
    
    ttk.Label(new_window,text="Tile Setup Configuration",font='Helvetica 18 bold').grid(column=0,row=0,columnspan=15, pady=10, sticky="n")
    ttk.Separator(new_window, orient=HORIZONTAL).grid(column=0, row=3, columnspan=15, rowspan=1, sticky='ew',pady=30)

    entries = []  # reset in case used earlier

    box_number = 1
    c = 10  
    for i in range(4): 
        row_entries = []
        c -= 2
        r = 10  # top row
        for j in range(2): 
            # Create blank input spaces for bins
            e = Entry(new_window, width=10, bg='white')
            e.grid(row=r, column=c, padx=10, pady=10, sticky="nsew")
            e.insert(0, "0")
            row_entries.append(e)

            # Create label for the bin
            label = ttk.Label(new_window, text=str(box_number), font='Helvetica 12 bold')
            label.grid(row=r, column=c - 1, padx=5, pady=10, sticky="e")

            box_number += 1
            r += 4  
        entries.append(row_entries)

    label_bin = ttk.Label(new_window,text="Input Bin",font='Helvetica 18 bold')
    label_bin.grid(column=5,row=5,pady=10,columnspan=5,sticky='nesw')


    #label_stage = ttk.Label(new_window,text="Stage",font='Helvetica 18 bold')
    #label_stage.grid(column=10,row=10,columnspan=5,pady=5)
    
    all_in_one_btn = ttk.Label(new_window, text = "All Bins with # Tiles (make sure rest empty):")
    all_in_one_btn.grid(column = 2, row = 17, pady = 5, columnspan = 2, sticky = 'nesw')

    one_entry = Entry(new_window, width = 10, bg = 'white')
    one_entry.grid(column = 5, row = 17, padx= 10, pady = 10, sticky = "e")
    one_entry.insert(0, "0")
    # Create a global variable to store the BigScan instance
    global big_scan_instance
    
    def start_big_scan():
        print("zero")
        run_num = log_run("run_logs.json")

        big_scan_instance = BigScan(entries, progress)
    
        today = date.today().strftime("%Y%m%d")
        ent_int = [[entry.get() for entry in row] for row in entries]
        analyzer.save_entries(ent_int, today, run_num )
    
    def start_big_scan2():
        global big_scan_instance
        run_num = log_run("run_logs.json")
        
        new_entries = [[one_entry, one_entry], [one_entry, one_entry], [one_entry, one_entry], [one_entry, one_entry]]
        big_scan_instance = BigScan(new_entries, progress)
    
        today = date.today().strftime("%Y%m%d")
        ent_int = [[entry.get() for entry in row] for row in new_entries]
        analyzer.save_entries(ent_int, today, run_num )
        


    
    run_button = ttk.Button(new_window,text="Run with Manual Entry", command=start_big_scan)
    run_button.grid(column=5,row=17,pady=10,columnspan=5,sticky='new')


    all_in_one = ttk.Label(new_window, text = "All Bins with # Tiles :")
    all_in_one.grid(column = 2, row = 18, pady = 5, columnspan = 2, sticky = 'nesw')

    one_entry = Entry(new_window, width = 10, bg = 'white')
    one_entry.grid(column = 5, row = 18, padx= 10, pady = 10, sticky = "e")
    one_entry.insert(0, "0")

    run_all_i1 = ttk.Button(new_window, text = "Run with all # Tiles", command = start_big_scan2)
    run_all_i1.grid(column = 5, row = 19, pady = 10, columnspan=5, sticky = 'nesw' )

    # Scrollable text box for logs/output
    output_frame = tk.Frame(new_window)
    output_frame.grid(row=20, column=0, columnspan=15, pady=20, sticky="nsew")

    output_scrollbar = tk.Scrollbar(output_frame)
    output_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    output_text = tk.Text(output_frame, wrap="word", yscrollcommand=output_scrollbar.set, height=15, width=90, bg="white", fg="black")
    output_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    class TextRedirector:
        def __init__(self, widget):
            self.widget = widget
        def write(self, message):
            self.widget.insert(tk.END, message)
            self.widget.see(tk.END)  # auto-scroll
        def flush(self):
            pass  # required for Python 3 compatibility

    sys.stdout = TextRedirector(output_text)
    sys.stderr = TextRedirector(output_text)

    output_scrollbar.config(command=output_text.yview)

    progress = Progressbar(new_window, orient=tk.HORIZONTAL, length=400, mode='determinate')
    progress.grid(column=0,row=21,sticky='ew',columnspan=15,pady=10)

    Button(new_window,text="Kill", command = kill,bg="red",height=1,font="Helvetica 12 bold").grid(column=0,row=23,sticky='nesw',columnspan=15,pady=10)



def log_run(filename="run_logs.json"):
    today = date.today().strftime("%Y%m%d")

    # Anchor both JSON files to the project root via local_path
    base = Path(local_path.get_local_path())
    log_path    = base / filename
    titles_path = base / "run_titles.json"

    # ── 1. Load (or initialise) run_logs.json ──────────────────────────────
    if log_path.exists():
        with open(log_path, "r") as f:
            try:
                log_data = json.load(f)
            except json.JSONDecodeError:
                log_data = []
    else:
        log_data = []

    today_runs = [entry["run"] for entry in log_data
                  if isinstance(entry, dict) and entry.get("date") == today]
    next_run = max(today_runs, default=0) + 1

    log_data.append({"date": today, "run": next_run})
    with open(log_path, "w") as f:
        json.dump(log_data, f, indent=2)

    new_title = f"{today}_run{next_run}"

    if titles_path.exists():
        with open(titles_path, "r") as f:
            try:
                titles_data = json.load(f)
            except json.JSONDecodeError:
                titles_data = {"runs": []}
    else:
        titles_data = {"runs": []}

    if "runs" not in titles_data or not isinstance(titles_data["runs"], list):
        titles_data["runs"] = []

    if new_title not in titles_data["runs"]:
        run_dict = {"runs": [new_title] + titles_data["runs"]}

    with open(titles_path, "w") as f:
        json.dump(run_dict, f, indent=2)

    print(f"Run logged: {new_title}")
    return next_run




#######################################################################################
#class to perform the 200 tile scan
class BigScan:
    def __init__(self, entries, progress_bar):
        self.after_id = None
        self.entries = entries
        self.progress_bar = progress_bar
        self.values = [[entry.get() for entry in row] for row in entries]
        
        # Input box positions - [x, y] coordinates
        self.input_box_positions = {
            1: [-4.00, 6.35],
            2: [-4.00, 12.70],
            3: [1.50, 6.20],
            4: [1.50, 12.70],
            5: [6.80, 6.20],
            6: [6.80, 12.70],
            7: [12.30, 6.20],
            8: [12.30, 12.70]
        }

        # Output box positions - [x, y] 
        self.output_box_positions = {
            1: [-3.70, -11.10],
            2: [-3.70, -5.15],  
            3: [1.85, -11.50],
            4: [1.85, -5.15],
            5: [7.25, -11.50],
            6: [7.10, -5.25],
            7: [12.60, -11.50],
            8: [12.60, -5.25]
        }
        
        # Camera settings
        self.cameraY = .93
        self.cameraX = -12.60
        self.cameraZ = 6
        self.cameraXTempOffset = 0
        self.cameraYTempOffset = 0
        self.numCameraAdjustments = 0
        self.tileHeight = 812/2000  # height of a tile in cm
        
        # State management
        self.currentStep = ""
        self.positionGoal = (None, None, None)
        self.waitUntil = datetime.datetime.now()
        self.current_box = 1
        self.current_tile = 1
        self.current_tile_in_box_number = 0
        self.tiles_in_current_box = 0
        
        # Image saving
        self.runNumber = -1
        self.dateStamp = ""
        
        # Process boxes to scan
        self.boxes_to_scan = []
        self.total_boxes = 0
        for i, box_data in enumerate(self.values):
            for j, tile_count in enumerate(box_data):
                box_num = i * 2 + j + 1
                if int(tile_count) > 0:
                    self.boxes_to_scan.append((box_num, int(tile_count)))
                    self.total_boxes += 1

        # Use the total amount of boxes to initialize the progress bar
        self.progress_bar['maximum'] = self.total_boxes
        self.progress_bar['value'] = 0

        print(f"Boxes to scan: {self.boxes_to_scan}")
        
        if self.boxes_to_scan:
            self.start()
    
    def start(self):
        self.currentStep = "start"
        self.current_box_index = 0
        self.current_tile_in_box = 1
        self.current_tile_in_box_number = 0
        self.current_tile_in_output_box = 0
        
        # Setup run number and date using local_path
        self.dateStamp = time.strftime("%Y%m%d")
        images_root = Path(local_path.get_local_path()) / "images"
        i = 1
        while (images_root / f"{self.dateStamp}_run{i}").exists():
            i += 1
        self.runNumber = i
        
        # Start the update loop
        self.triggerNextUpdate()
    
    def kill(self):
        self.currentStep = ""
        self.positionGoal = (None, None, None)
    
    def goToPos(self, x, y, z, order=("z", "x", "y")):
        x = round(x * 2000) / 2000
        y = round(y * 2000) / 2000
        z = round(z * 2000) / 2000
        
        self.positionGoal = (x, y, z)
        goToPos(x, y, z, order)
    
    def triggerNextUpdate(self):
        root.after(250, lambda: self.updateLoop())
    
    def updateLoop(self):
        global motor1Pos, motor2Pos, motor3Pos
        
        # Don't do anything if motor is busy
        motorSerPort.write("V".encode())
        status = motorSerPort.read(1).decode()
        if status != "R":
            self.triggerNextUpdate()
            return
        
        # Don't do anything if we're not on a step
        if self.currentStep == "":
            self.triggerNextUpdate()
            return
        
        # If we haven't reached our target position don't do anything
        if self.positionGoal != (None, None, None) and (
            abs(motor1Pos - self.positionGoal[0]) > 0.05 or 
            abs(motor2Pos - self.positionGoal[1]) > 0.05 or 
            abs(motor3Pos - self.positionGoal[2]) > 0.05
        ):
            self.triggerNextUpdate()
            return
        
        # If we are waiting
        if datetime.datetime.now() < self.waitUntil:
            self.triggerNextUpdate()
            return
        
        # Main state machine
        if self.currentStep == "start":
            if self.current_box_index >= len(self.boxes_to_scan):
                print("All boxes completed!")
                self.progress_bar['value'] = self.total_boxes
                self.progress_bar.update()
                self.currentStep = ""
                goToPos(CAMERAX, CAMERAY, 0)
                return
            
            box_num, tile_count = self.boxes_to_scan[self.current_box_index]

            if tile_count > 25:
                print('Error: Bin can only hold 25 tiles. Over 25 tiles have been entered.')
                return
            
            self.tiles_in_current_box = tile_count
            print(f"Starting box {box_num} with {tile_count} tiles")
            self.current_tile_in_box = self.tiles_in_current_box
            
            # Move to safe height first
            self.currentStep = "move_to_safe_height"
            self.goToPos(0, 0, 1)
        
        elif self.currentStep == "move_to_safe_height":
            box_num, _ = self.boxes_to_scan[self.current_box_index]
            x, y = self.input_box_positions[box_num]
            
            self.currentStep = "move_to_box"
            self.goToPos(x, y, 0)
        
        elif self.currentStep == "move_to_box":
            box_num, tile_count = self.boxes_to_scan[self.current_box_index]
            x, y = self.input_box_positions[box_num]
            
            # Calculate Z position based on tile number (assuming tiles stack)
            pickup_z = 12.250 - (self.current_tile_in_box - 1) * self.tileHeight
            self.current_tile_in_box -= 1
            self.current_tile_in_box_number += 1
            
            self.currentStep = "pickup_tile"
            relayOn()  # Turn on suction
            self.goToPos(x, y, pickup_z)

        elif self.currentStep == "pickup_tile":
            self.pause_z = 12.250 - (self.current_tile_in_box) * self.tileHeight - 1
            box_num, tile_count = self.boxes_to_scan[self.current_box_index]
            x, y = self.input_box_positions[box_num]
            self.currentStep = "pause_above_pickup"
            self.goToPos(x, y, self.pause_z)

        elif self.currentStep == "pause_above_pickup":
            self.waitUntil = datetime.datetime.now() + datetime.timedelta(seconds=3)
            self.currentStep = "wait_after_pickup"

        elif self.currentStep == "wait_after_pickup":
            self.currentStep = "move_to_camera"
            self.goToPos(self.cameraX, self.cameraY, 1)  # Safe height before camera
        
        elif self.currentStep == "move_to_camera":
            self.currentStep = "align_camera"
            self.goToPos(
                self.cameraX + self.cameraXTempOffset,
                self.cameraY + self.cameraYTempOffset,
                self.cameraZ
            )
        
        elif self.currentStep == "align_camera":
            self.currentStep = "take_image"
            self.take_image()
        
        elif self.currentStep == "take_image":
            self.currentStep = "move_to_output_box"

        elif self.currentStep == "move_to_output_box":
            box_num, _ = self.boxes_to_scan[self.current_box_index]
            x, y = self.output_box_positions[box_num]
            self.currentStep = "drop_tile"
            self.goToPos(x, y, 1)  # move above output box at safe height

        elif self.currentStep == "drop_tile":
            box_num, _ = self.boxes_to_scan[self.current_box_index]
            x, y = self.output_box_positions[box_num]
            drop_z = pickup_z = 12.250 - (self.current_tile_in_output_box) * self.tileHeight
            self.currentStep = "lift_after_drop"
            self.current_tile_in_output_box += 1
            self.goToPos(x, y, drop_z)

        elif self.currentStep == "lift_after_drop":
            relayOff()  # Release the tile
            self.waitUntil = datetime.datetime.now() + datetime.timedelta(seconds=1)
            box_num, _ = self.boxes_to_scan[self.current_box_index]
            x, y = self.output_box_positions[box_num] 
            time.sleep(2) 
            self.goToPos(x, y, 1)
            if self.current_tile_in_box <= 0:
                self.current_tile_in_output_box = 0
                self.progress_bar['value'] += 1
                self.progress_bar.update()
                self.current_box_index += 1
                self.currentStep = "start"
            else:
                self.currentStep = "move_to_safe_height"
        
        print(f"Current step: {self.currentStep}")
        self.triggerNextUpdate()
    
    def take_image(self):
        """Take images of the current tile"""
        try:
            # Build save path using local_path so images always land in the right place
            thisPath = Path(local_path.get_local_path()) / "images" / f"{self.dateStamp}_run{self.runNumber}"
            thisPath.mkdir(parents=True, exist_ok=True)
            print(f"Saving Images in {thisPath}")
            
            # Set camera properties
            cap.set(cv2.CAP_PROP_BRIGHTNESS, 1)  # Brightness from 0 to 127
            
            # Throw away 10 images while camera calibrates
            for i in range(10):
                ret, img = cap.read()
            
            # Take dark image
            ret, img = cap.read()
            ret, img = cap.read()  # do it twice to make sure buffer is clear
            timestr = time.strftime("%Y%m%d-%H:%M:%S")
            
            box_num, _ = self.boxes_to_scan[self.current_box_index]
            im_name = f'run{self.runNumber:04d}_box{box_num}_tile{self.current_tile_in_box_number}_dark.png'
            imwrite(str(thisPath / im_name), img)
            offset = round(analyzer.check_in_frame(img), 2)
            if offset != 0:
                if SAVE_PRE_GO:
                    imwrite(str(thisPath /im_name).replace(".png", "_pre-go.png"), img)
                new_y = round(self.cameraY + offset, 2)
                self.goToPos(self.cameraX, new_y, self.cameraZ)
                print(f"moved to y coordinate: {new_y}")
                for i in range(10):
                    ret, img = cap.read()
                ret, img = cap.read()
                #new_path = str(thisPath /im_name).replace(".png", "_new.png")
                """ offset2 = round(analyzer.check_in_frame(img),2)
                new_y2 = self.cameraY - offset2
                if offset2 != 0:
                    self.goToPos(self.cameraX, new_y2, self.cameraZ)
                    print(f"moved to y coordinate: {self.cameraY - offset2}")
                    for i in range(10):
                        ret, img = cap.read()
                    ret, img = cap.read()
                    offset3 = round(analyzer.check_in_frame(img), 2)
                    new_y3 = self.cameraY - offset3
                    if offset3 != 0:
                        self.goToPos(self.cameraX, new_y3, self.cameraZ)
                        for i in range(10):
                            ret, img = cap.read()
                        print(f"tile {self.current_tile_in_box_number} moved 3 times: {new_y}, {new_y2}, {new_y3}")"""
                imwrite(str(thisPath / im_name), img)



            # Take bright image for dimple detection
            cap.set(cv2.CAP_PROP_BRIGHTNESS, BRIGHT_IMAGE)
            for i in range(10):
                ret, img = cap.read()
            ret, img = cap.read()
            
            im_name_bright = f'run{self.runNumber:04d}_box{box_num}_tile{self.current_tile_in_box_number}_bright.png'
            imwrite(str(thisPath / im_name_bright), img)
            
            print(f"Images saved for box {box_num}, tile {self.current_tile_in_box_number}")
            
        except Exception as e:
            print(f"ERROR WITH PICTURE: {e}")


######################################################################################################


#Class to keep track of the multitile scan routine
class Culmination:
    def __init__(self):

        self._after_id = None
        ################################ INPUT TUBE COORDS (close to door)
        self.inputX=INPUTX
        self.inputY=INPUTY

        #z height so that the suction cup is touching the base of the pickup box
        self.pickupZ=11.785

        ################################### OUTPUT TUBE COORDS (away from door)
        self.outputX=OUTPUTX
        self.outputY=OUTPUTY
        self.outputZ=12.6

        #The z height we should be at when moving around
        self.travelZ=0

        #x, y, and z to go to take the picture
        self.cameraY=CAMERAY
        self.cameraX=CAMERAX
        self.cameraZ=CAMERAZ

        #Small changes to the camera position if the image is not taken properly
        self.cameraXTempOffset=0
        self.cameraYTempOffset=0
        self.numCameraAdjustments=0

        self.tileHeight=812/2000#height of a tile in cm

        #how many times to loop through
        self.numTiles=1

        #Tiles already in output  (to modify drop height)
        self.tilesInOutput=0

        #for keeping track of program
        self.currentStep=""
        self.positionGoal=(None,None,None)
        self.waitUntil=datetime.datetime.now()

        #for saving images
        self.runNumber=-1
        self.dateStamp=""

        #for recording seen widths and heights
        self.widths=[]
        self.heights=[]
        self.widthsStd=[]
        self.heightsStd=[]

        self.startTime=None

    def kill(self):
        self.currentStep=""
        self.positionGoal=(None,None,None)

    def start(self,numTiles,tilesInOutput):
        print("Tile scan running",numTiles,"times")
        self.numTiles=numTiles
        self.tilesInOutput=tilesInOutput
        self.tileNum=1
        self.currentStep="start"
        self.startTime=datetime.datetime.now()


    def goToPos(self,x,y,z,order=("z","x","y")):
        x=round(x*2000)/2000
        y=round(y*2000)/2000
        z=round(z*2000)/2000

        self.positionGoal=(x,y,z)
        goToPos(x,y,z,order)

    #Keep calling this function to keep looping
    def triggerNextUpdate(self):
        root.after(250,lambda: self.updateLoop())

    def updateLoop(self):
        global motor1Pos, motor2Pos, motor3Pos

        #Don't do anything if motor is busy
        motorSerPort.write("V".encode())
        status=motorSerPort.read(1).decode()
        if status!="R":
            self.triggerNextUpdate()
            return

        #Don't do anything if we're not on a step
        if self.currentStep=="":
            self.triggerNextUpdate()
            return

        #If we haven't reached our target position don't do anything
        if self.positionGoal != (None,None,None) and (abs(motor1Pos-self.positionGoal[0])>0.5 or abs(motor2Pos-self.positionGoal[1])>0.5 or abs(motor3Pos-self.positionGoal[2])>0.5 ):
            self.triggerNextUpdate()
            return
        
        #if we are waiting 
        if datetime.datetime.now()<self.waitUntil:
            self.triggerNextUpdate()
            return
        
        #########################################################steps in routine

        #go above the input stack
        if self.currentStep=="start":
            self.currentStep="align input"
            self.goToPos(self.inputX,self.inputY,self.travelZ)

            # Figure out run number using local_path
            self.dateStamp=time.strftime("%Y%m%d")
            images_root = Path(local_path.get_local_path()) / "images"
            i=1
            while (images_root / f"{self.dateStamp}_run{i}").exists():
                i+=1
            self.runNumber=i

            #allow camera to adjust to lighting
            for i in range(25):
                ret,img=cap.read()
                
        elif self.currentStep=="align input":
            self.currentStep="lift input"
            relayOn()
            self.goToPos(self.inputX,self.inputY,self.pickupZ-(self.numTiles-self.tileNum)*self.tileHeight)

        elif self.currentStep=="lift input":
            self.currentStep="to camera"
            self.goToPos(self.cameraX,self.cameraY,self.travelZ)

        elif self.currentStep=="to camera":
            self.currentStep="align camera"
            print("temporary camera offset:",self.cameraXTempOffset,self.cameraYTempOffset," change #"+str(self.numCameraAdjustments))
            self.goToPos(self.cameraX+self.cameraXTempOffset,self.cameraY+self.cameraYTempOffset,self.cameraZ)

        elif self.currentStep=="align camera":
            self.currentStep="take image"

            """# Build save path using local_path
            thisPath = Path(local_path.get_local_path()) / "images" / f"{self.dateStamp}_run{self.runNumber}"
            thisPath.mkdir(parents=True, exist_ok=True)
            print(f"Saving Images in {thisPath}")

            cap.set(cv2.CAP_PROP_BRIGHTNESS, 1)#Brightness from 0 to 127
            cap.set(cv2.CAP_PROP_BUFFERSIZE,1)#image queue size

            #throw away 10 images while camera calibrates
            for i in range(10):
                ret, img = cap.read()

            ret, img = cap.read()
            ret, img = cap.read()#do it twice to make sure buffer is clear 
            timestr = time.strftime("%Y%m%d-%H:%M:%S")
            im_name = f'run{str(self.runNumber).zfill(4)}_tile{self.tileNum}_{timestr}_dark.png'
            imwrite(str(thisPath / im_name), img)

            #If our processing failed because the tile was off the edge
            ret= extract.checkTileOnEdge(str(thisPath / im_name))
            if ret in ("off top","off bottom","off left","off right") and self.numCameraAdjustments<5:
                if ret=="off top":
                    self.cameraYTempOffset+=0.1
                elif ret=="off bottom":
                    self.cameraYTempOffset-=0.1
                elif ret=="off left":
                    self.cameraXTempOffset+=0.1
                elif ret=="off right":
                    self.cameraXTempOffset-=0.1
                self.numCameraAdjustments+=1
                self.currentStep="to camera"
            else:
                self.numCameraAdjustments=0

                try:
                    pass
                except Exception:
                    print("ERROR WITH PICTURE")

                #Take a high brightness pic for tile dimple
                cap.set(cv2.CAP_PROP_BRIGHTNESS, BRIGHT_IMAGE)
                for i in range(10):
                    ret, img = cap.read()
                ret, img = cap.read()
                im_name = f'run{str(self.runNumber).zfill(4)}_tile{self.tileNum}_{timestr}_bright.png'
                imwrite(str(thisPath / im_name), img)"""

        elif self.currentStep=="take image":
            self.currentStep="align output"
            self.goToPos(self.outputX,self.outputY,self.travelZ)

        elif self.currentStep=="align output":
            self.currentStep="place output"
            self.goToPos(self.outputX,self.outputY,self.outputZ-(self.tilesInOutput+self.tileNum)*self.tileHeight)

        elif self.currentStep=="place output":
            self.currentStep="place output pause"
            relayOff()
            self.waitUntil=datetime.datetime.now()+datetime.timedelta(seconds=2)
        
        elif self.currentStep=="place output pause":
            print(self.tileNum," tiles finished in ",str(datetime.datetime.now()-self.startTime))

            self.tileNum+=1
            if(self.tileNum>self.numTiles):
                self.currentStep=""
                self.goToPos(self.outputX,self.outputY,self.travelZ)
                
            else:
                self.currentStep="align input"
                self.goToPos(self.inputX,self.inputY,self.travelZ)

        print("Current step:",self.currentStep)
        self.triggerNextUpdate()


root=Tk()
root.geometry("650x1300")
root.title('ePIC Tile Scan GUI')

frm = ttk.Frame(root,padding=10)
frm.grid()



ttk.Label(frm,text="Manual Control",font='Helvetica 18 bold').grid(column=0,row=0,columnspan=5)

Button(frm,text="Image", command = takeImage).grid(column=0,row=1,pady=50)

Label(frm,text="Number of Images:").grid(column=1, row=1)
nImages=Entry(frm)
nImages.insert(0,"1")
nImages.grid(column=2, row=1)

label_widget = Label(frm).grid(column=10,row=1) 


Button(frm,text="-x",command = lambda: move(-0.5,0,0)).grid(row=2,column=0)
xScale = Scale(frm, from_=-12.60,to=12.80,length=200, orient=HORIZONTAL,resolution=50/2000)
xScale.bind("<ButtonRelease-1>", goToScale)
xScale.grid(row=2,column=1)
Button(frm,text="+x (forward)",command = lambda: move(0.5,0,0)).grid(row=2,column=2)



Button(frm,text="-y",command = lambda: move(0,-0.5,0)).grid(row=3,column=0)
yScale = Scale(frm, from_=-12.65,to=12.70,length=200, orient=HORIZONTAL,resolution=50/2000)
yScale.bind("<ButtonRelease-1>", goToScale)
yScale.grid(row=3,column=1)
Button(frm,text="+y (left)",command = lambda: move(0,0.5,0)).grid(row=3,column=2)


Button(frm,text="-z",command = lambda: move(0,0,-0.5)).grid(row=4,column=0)
zScale = Scale(frm, from_=0,to=12.60,length=200, orient=HORIZONTAL,resolution=50/2000)
zScale.bind("<ButtonRelease-1>", goToScale)
zScale.grid(row=4,column=1)
Button(frm,text="+z(down)",command = lambda: move(0,0,0.5)).grid(row=4,column=2)




relayButton = Button(frm,text="Unknown", command = toggleRelay)
relayButton.grid(column=0,row=5,pady=50)


ttk.Separator(frm, orient=HORIZONTAL).grid(column=0, row=6, columnspan=5, rowspan=1, sticky='nesw')
ttk.Label(frm,text="Location Presets",font='Helvetica 18 bold').grid(column=0,row=8,columnspan=5,pady=10)

Button(frm,text="Origin", command = lambda: goToPos(0,0,0,order=("y","x","z"))).grid(column=0,row=9)
Button(frm,text="Camera", command = lambda: goToPos(CAMERAX,CAMERAY,CAMERAZ,order=("y","x","z"))).grid(column=1,row=9)

def checkStatus():
    print(status)


#Button(frm, text = "Box 2", command = lambda: goToPos(-4.00, 12.70,0, order = ("y", "x", "z"))).grid(column = 2, row = 9)
Button(frm, text = "tester", command = lambda: checkStatus()).grid(column = 2, row = 9, sticky = 'ew')

ttk.Separator(frm, orient=HORIZONTAL).grid(column=0, row=15, columnspan=5, rowspan=1, sticky='ew',pady=30)

#######################################################################################################################

ttk.Label(frm,text="Calibration and Graphing",font='Helvetica 18 bold').grid(column=0,row=17,columnspan=5,pady=10)

Button(frm,text="Home (recalibrate)", command = home).grid(column=0,row=18)

Button(frm,text="Pixel Calibration", command=pixel_calibration).grid(column=1,row=18)

Button(frm,text="Extraction and Graphing", command=open_window_graphing).grid(column=2,row=18)

#########################################################################################################################################


ttk.Separator(frm, orient=HORIZONTAL).grid(column=0, row=19, columnspan=5, rowspan=1, sticky='nesw',pady=30)

ttk.Label(frm,text="200 Tile Scan",font='Helvetica 18 bold').grid(column=0,row=20,columnspan=5,pady=10)

btn = Button(frm,text="Start", command=open_window_scan)
btn.grid(column=0,row=21,pady=10,columnspan=5,sticky='ew')

##########################################################################################################################################


ttk.Separator(frm, orient=HORIZONTAL).grid(column=0, row=22, columnspan=5, rowspan=1, sticky='nesw',pady=30)

ttk.Label(frm,text="Janus Scan",font='Helvetica 18 bold').grid(column=0,row=23,columnspan=5,pady=10)

Button(frm,text="Start", command=lambda: t.start()).grid(column=0,row=24,pady=10,columnspan=5,sticky='ew')


ttk.Separator(frm, orient=HORIZONTAL).grid(column=0, row=25, columnspan=5, rowspan=1, sticky='nesw',pady=30)


Button(frm,text="Quit", command=quit).grid(column=3,row=26)
Button(frm,text="Kill", command = kill,bg="red",height=1,font="Helvetica 12 bold").grid(column=0,row=26,sticky='nesw',columnspan=3,pady=10)


yaleImg=ImageTk.PhotoImage(Image.open("/home/lfhcal24/package/yaleLogo.png").resize((180,100),Image.Resampling.BILINEAR),master=root)
panel = Label(root, image=yaleImg)
panel.grid(row=29,column=0,columnspan=4)


checkRelayLoop()
checkMotorLoop()

c=Culmination()
c.updateLoop()

t=TileScan()
t.updateLoop()

root.mainloop()