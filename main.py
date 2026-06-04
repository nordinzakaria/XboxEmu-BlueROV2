import time
import keyboard
import vgamepad as vg

import sys
import cv2
import csv
import datetime
from pathlib import Path
import threading

VIDEO_SRC     = 'rtsp://192.168.2.2:8554/video_rtsp_stream_0'
#VIDEO_SRC     ="rtsp://localhost:8554/video_rtsp_stream_0"

# tested on https://hardwaretester.com/gamepad
gamepad = vg.VX360Gamepad()


class FrameSaverThread(threading.Thread):
    """A background thread dedicated to saving frames to disk without blocking the video stream."""

    def __init__(self, video_folder):
        super().__init__()
        self.running = True
        self.daemon = True  # Allows program to exit if main thread dies

        cap = cv2.VideoCapture(VIDEO_SRC)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.cap = cap
        self.video_folder = video_folder

        if not cap.isOpened():
            print("Video open failed")
            sys.exit(1)
        print("Video opened")

    def run(self):
        cap = self.cap
        video_folder = self.video_folder
        index = 0
        while self.running:
            ret, frame = cap.read()

            if ret:
                #ok, frame = cap.retrieve()  # retrieve actual frame
                if True: #ok and frame is not None:
                    print('saving frame')
                    timestamp = getMillisecond() #datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                    fname = video_folder+"/frame-" + timestamp + ".jpg"
                    index += 1
                    cv2.imwrite(fname, frame)
                    if cv2.waitKey(1) & 0xFF == 27:
                        gamepad.press_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_BACK)
                        print("final disarm")
                        break
                else:
                    print('failed')

    def stop(self):
        self.running = False



# Maximum stick value
MAX_AXIS = 1.0

# Rate of change per second
RAMP_RATE = 2.5

# Current stick positions
lx = 0.0
ly = 0.0
rx = 0.0
ry = 0.0

def getMillisecond():
    now = datetime.datetime.now()
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # Total milliseconds since 12 AM
    ms_since_midnight = int((now - midnight).total_seconds() * 1000)
    return str(ms_since_midnight)

def saveSession():
    timestamp = getMillisecond() #datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"output_{timestamp}.csv"
    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        # optional header:
        writer.writerow(["lx", "ly", "rx", "ry", "frame"])
        # write rows
        writer.writerows(data)

def target_axis(negative_key, positive_key):
    if keyboard.is_pressed(negative_key):
        return -MAX_AXIS
    elif keyboard.is_pressed(positive_key):
        return MAX_AXIS
    return 0.0

def ramp(current, target, rate, dt):
    step = rate * dt

    if current < target:
        return min(current + step, target)

    if current > target:
        return max(current - step, target)

    return current

timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
video_folder = "./Frames"+timestamp
video_path = Path(video_folder)
video_path.mkdir(parents=True, exist_ok=True)
vid = FrameSaverThread(video_folder)
vid.start()


data=[]
last_time = time.time()
index = 0

while True:

    now = time.time()
    dt = now - last_time
    last_time = now

    # Emergency stop
    if keyboard.is_pressed('esc'):
        lx = ly = rx = ry = 0.0

    target_lx, target_ly, target_rx, target_ry = 0.0, 0.0, 0.0, 0.0

    if keyboard.is_pressed('w'):
        target_ly = MAX_AXIS
    elif keyboard.is_pressed('s'):
        target_ly = -MAX_AXIS


    if keyboard.is_pressed('a'):
        target_lx = -MAX_AXIS
    elif keyboard.is_pressed('d'):
        target_lx = MAX_AXIS


    '''
    # Targets
    target_lx = target_axis('a', 'd')      # sway
    target_ly = target_axis('s', 'w')      # surge
    '''

    target_rx = target_axis('left', 'right')  # yaw
    target_ry = target_axis('down', 'up')     # heave

    target_lx *= 0.3
    target_ly *= 0.3
    target_rx *= 0.3
    target_ry *= 0.3

    print('target: ', target_lx,',', target_ly,',', target_rx,',', target_ry)

    # Smooth ramp
    #lx, ly, rx, ry = target_lx, target_ly, target_rx, target_ry

    lx = ramp(lx, target_lx, RAMP_RATE, dt)
    ly = ramp(ly, target_ly, RAMP_RATE, dt)

    rx = ramp(rx, target_rx, RAMP_RATE, dt)
    ry = ramp(ry, target_ry, RAMP_RATE, dt)


    steering =  (lx, ly, rx, ry)
    print(steering)

    if any(v != 0 for v in steering):
        timestamp = getMillisecond() #datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        data.append((lx, ly, rx, ry, timestamp))

        if len(data) >= 200:
            print('saving data')
            saveSession()
            data.clear()


    gamepad.left_joystick_float(
        x_value_float=lx,
        y_value_float=ly
    )

    gamepad.right_joystick_float(
        x_value_float=rx,
        y_value_float=ry
    )

    if keyboard.is_pressed('esc'):
        gamepad.press_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_BACK)
        print("final disarm")
        break

    # Buttons
    if keyboard.is_pressed('shift+1'):
        gamepad.press_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_Y)
        print('stabilize mode')
    else:
        gamepad.release_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_Y)

    if keyboard.is_pressed('shift+2'):
        gamepad.press_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_X)
        print('depth hold mode')
    else:
        gamepad.release_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_X)


    if keyboard.is_pressed('shift+9'):
        gamepad.press_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_START)
        print('arm')
    else:
        gamepad.release_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_START)

    if keyboard.is_pressed('shift+0'):
        gamepad.press_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_BACK)
        print('disarm')
    else:
        gamepad.release_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_BACK)


    if keyboard.is_pressed('shift+3'):
        gamepad.press_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_SHOULDER)
        print('cam down')
    else:
        gamepad.release_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_SHOULDER)

    if keyboard.is_pressed('shift+4'):
        gamepad.press_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER)
        print('cam up')
    else:
        gamepad.release_button(vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER)


    gamepad.update()

    time.sleep(0.02)

saveSession()