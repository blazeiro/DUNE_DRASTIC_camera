import tkinter as tk
from tkinter import ttk
import serial
import time
import sys
import neoapi
print("neoapi imported successfully")
import os
import csv
import cv2
from IPython.display import Image, display
from PIL import Image, ImageTk
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
import numpy as np
from datetime import datetime

# Define input parameters
PORTX = "COM5"
PORTY = "COM4"
BAUD = 9600
result = 0


class ControlGUI(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Motor & Camera Control")
        self.geometry("1100x650")
        self.minsize(1000, 550)

        self.system_initialized = False
        self.estop_active = False

        self._configure_layout()
        self._create_left_panel()
        self._create_camera_panel()

        self.x_position = 0
        self.y_position = 0

    # ---------------------------------
    # Layout
    # ---------------------------------
    def _configure_layout(self):
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)

    # ---------------------------------
    # Left panel
    # ---------------------------------
    def _create_left_panel(self):
        left = ttk.Frame(self, padding=10)
        left.grid(row=0, column=0, sticky="nsew")

        left.columnconfigure(0, weight=1)

        self._create_initialisation_section(left)
        self._create_manual_control_section(left)

    # ---------------------------------
    # Initialisation
    # ---------------------------------
    def _create_initialisation_section(self, parent):
        frame = ttk.LabelFrame(parent, text="Initialisation", padding=10)
        frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        frame.columnconfigure(2, weight=1)

        self.motor_x = self._device_row(frame, "Motor X", 0)
        self.motor_y = self._device_row(frame, "Motor Y", 1)
        self.camera_status  = self._device_row(frame, "Camera", 2)

        ttk.Button(frame, text="Initiate", command=self._initiate).grid(
            row=3, column=0, columnspan=3, sticky="ew", pady=(10, 0)
        )

    def _device_row(self, parent, name, row):
        ttk.Label(parent, text=name).grid(row=row, column=0, sticky="w")

        canvas = tk.Canvas(parent, width=18, height=18, highlightthickness=0)
        canvas.grid(row=row, column=1, padx=6)
        led = canvas.create_oval(2, 2, 16, 16, fill="red")

        status = ttk.Entry(parent)
        status.grid(row=row, column=2, sticky="ew")
        status.insert(0, "Not initialized")
        status.config(state="readonly")

        return {"canvas": canvas, "led": led, "status": status}

    # ---------------------------------
    # Manual Control
    # ---------------------------------
    def _create_manual_control_section(self, parent):
        frame = ttk.LabelFrame(parent, text="Manual Control", padding=10)
        frame.grid(row=1, column=0, sticky="nsew")

        self.manual_widgets = []

        # Emergency stop
        estop = tk.Button(
            frame,
            text="STOP",
            bg="red",
            fg="white",
            font=("Arial", 12, "bold"),
            command=self._emergency_stop
        )
        estop.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        self.manual_widgets.append(estop)

        # Position display
        ttk.Label(frame, text="X Position:").grid(row=1, column=0, sticky="w")
        self.x_pos = ttk.Entry(frame, width=12, state="readonly")
        self.x_pos.grid(row=1, column=1, sticky="w")

        ttk.Label(frame, text="Y Position:").grid(row=2, column=0, sticky="w")
        self.y_pos = ttk.Entry(frame, width=12, state="readonly")
        self.y_pos.grid(row=2, column=1, sticky="w")

        # Go home
        btn = ttk.Button(frame, text="Go Home", command=self._go_home)
        btn.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(10, 5))
        self.manual_widgets.append(btn)

        # Step size
        ttk.Label(frame, text="Step size:").grid(row=4, column=0, sticky="w")
        self.step_entry = ttk.Entry(frame, width=10)
        self.step_entry.insert(0, "10000")
        self.step_entry.grid(row=4, column=1, sticky="w")

        # Motor X
        ttk.Label(frame, text="Motor X").grid(row=5, column=0, sticky="w", pady=5)
        self._add_manual_button(frame, "+↑", lambda: self._moveX(-1), 5, 1)
        self._add_manual_button(frame, "-↓", lambda: self._moveX(+1), 5, 2)

        # Motor Y
        ttk.Label(frame, text="Motor Y").grid(row=6, column=0, sticky="w", pady=5)
        self._add_manual_button(frame, "-←", lambda: self._moveY(+1), 6, 1)
        self._add_manual_button(frame, "+→", lambda: self._moveY(-1), 6, 2)

        # Set new home
        btn = ttk.Button(frame, text="Set New Home", command=self._set_new_home)
        btn.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(15, 0))
        self.manual_widgets.append(btn)

        self._set_manual_state("disabled")

    def _add_manual_button(self, parent, text, cmd, r, c):
        b = ttk.Button(parent, text=text, command=cmd)
        b.grid(row=r, column=c, sticky="w")
        self.manual_widgets.append(b)

    def _set_manual_state(self, state):
        for w in self.manual_widgets:
            w.config(state=state)

    # ---------------------------------
    # Camera panel
    # ---------------------------------
    def _create_camera_panel(self):
        frame = ttk.LabelFrame(self, text="Camera View", padding=10)
        frame.grid(row=0, column=1, sticky="nsew", padx=(5, 10), pady=10)

        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        self.cam = tk.Canvas(frame, bg="black")
        self.cam.grid(row=0, column=0, sticky="nsew")

        self.cam.bind("<Configure>", self._draw_crosshair)

        self.camera = None
        self.camera_running = False
        self._cam_image_tk = None

    def _draw_crosshair(self, event):
        self.cam.delete("cross")
        w, h = event.width, event.height
        self.cam.create_line(w//2, 0, w//2, h, fill="red", width=2, tags="cross")
        self.cam.create_line(0, h//2, w, h//2, fill="red", width=2, tags="cross")

    def _update_camera_frame(self):
        if not self.camera_running or self.camera is None:
            return

        try:
            img = self.camera.GetImage()
            if not img.IsEmpty():
                frame = img.GetNPArray()

                # Convert to RGB
                # frame = cv2.cvtColor(frame, cv2.COLOR_BAYER_BGR2RGB)
                if len(frame.shape) == 2:
                    frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2RGB)

                # Resize to canvas size
                w = self.cam.winfo_width()
                h = self.cam.winfo_height()
                if w > 1 and h > 1:
                    frame = cv2.resize(frame, (w, h))

                # Convert to Tk image
                image = Image.fromarray(frame)
                self._cam_image_tk = ImageTk.PhotoImage(image=image)

                # Draw on canvas
                self.cam.delete("image")
                self.cam.create_image(
                    w // 2,
                    h // 2,
                    image=self._cam_image_tk,
                    anchor="center",
                    tags="image"
                )

                self.cam.tag_raise("cross")

        except Exception as e:
            print("Camera error:", e)

        # Schedule next frame (~30 FPS)
        self.after(33, self._update_camera_frame)

    # ---------------------------------
    # Logic
    # ---------------------------------
    def _initiate(self):

        try:
            self.MDX = serial.Serial(PORTX, BAUD, timeout=1)
            if self.MDX.is_open:
                # Initialise MDX settings
                self.MDX.write(b"DE=1\r")
                self.MDX.write(b"EE=0\r")
                self.MDX.write(b"RC=20\r")
                self.MDX.write(b"HC=5\r")
                self.MDX.write(b"A=1000000\r")
                self.MDX.write(b"D=A\r")
                self.MDX.write(b"VM=300000\r")


                self.MDX.write(b"PR SN\r")
                # response = self.MDX.readline()
                # strResponse = str(response)
                # self._set_ok(self.motor_x, strResponse)
                self._set_ok(self.motor_x, "Connected")

            else:
                self._set_ok(self.motor_x, "Failed to open")

        except Exception as e:
            self._set_device_error(self.motor_x, str(e))

        try:
            self.MDY = serial.Serial(PORTY, BAUD, timeout=1)
            if self.MDY.is_open:
                # Initialise MDY settings
                self.MDY.write(b"DE=1\r")
                self.MDY.write(b"EE=0\r")
                self.MDY.write(b"RC=20\r")
                self.MDY.write(b"HC=5\r")
                self.MDY.write(b"A=1000000\r")
                self.MDY.write(b"D=A\r")
                self.MDY.write(b"VM=300000\r")

                self.MDY.write(b"PR SN\r")
                self.MDY.write(b"PR VM\r")
                response = self.MDY.readline()
                strResponse = str(response)
                # self._set_ok(self.motor_y, strResponse)
                self._set_ok(self.motor_y, "Connected")

            else:
                self._set_ok(self.motor_y, "Failed to open")

        except Exception as e:
            self._set_device_error(self.motor_y, str(e))

        try:
            self.camera = neoapi.Cam()
            self.camera.Connect()
            print("Camera connected:", self.camera.IsConnected())
            self.camera.f.ExposureTime.Set(340000) # changed 100000 to 240000 for test

            self.camera_running = True
            self._update_camera_frame()
            self._set_ok(self.camera_status, "Connected")


        except (neoapi.NeoException, Exception) as exc:
            print('error: ', exc)
            result = 1

        # sys.exit(result)


        self.system_initialized = True
        self.estop_active = False

        self._set_manual_state("normal")

        self._update_position(0, 0)

    def _emergency_stop(self):

        self.MDX.close()
        self.MDY.close()

        self._set_device_error(self.motor_x, "Not initialized")
        self._set_device_error(self.motor_y, "Not initialized")
        self._set_device_error(self.camera_status, "Not initialized")

        self.camera_running = False

        self.estop_active = True
        self._set_manual_state("disabled")


    def _update_position_display(self):
        self.x_pos.config(state="normal")
        self.x_pos.delete(0, tk.END)
        self.x_pos.insert(0, str(self.x_position))
        self.x_pos.config(state="readonly")

        self.y_pos.config(state="normal")
        self.y_pos.delete(0, tk.END)
        self.y_pos.insert(0, str(self.y_position))
        self.y_pos.config(state="readonly")

    def _moveX(self, direction):
        if not self.system_initialized or self.estop_active:
            return
        steps = int(self.step_entry.get())
        print(f"Move X: {steps * direction} steps")

        move = steps * direction
        self.MDX.write(f"MR {move}\r".encode("ascii"))
        self.x_position += move
        self._update_position_display()

        time.sleep(0.1)

    def _moveY(self, direction):
        if not self.system_initialized or self.estop_active:
            return
        steps = int(self.step_entry.get())
        print(f"Move Y: {steps * direction} steps")

        move = steps * direction
        self.MDY.write(f"MR {move}\r".encode("ascii"))

        self.y_position += move
        self._update_position_display()

        time.sleep(0.1)

    def _go_home(self):
        print("Go home")
        self.MDX.write(f"MA 0\r".encode("ascii"))
        self.MDY.write(f"MA 0\r".encode("ascii"))

        self.x_position = 0
        self.y_position = 0
        self._update_position_display()

    def _set_new_home(self):
        print("Set new home")
        self.MDX.write(f"C1=0\r".encode("ascii"))
        self.MDY.write(f"C1=0\r".encode("ascii"))

        self.x_position = 0
        self.y_position = 0
        self._update_position_display()

    def _update_position(self, x, y):
        self._set_entry(self.x_pos, x)
        self._set_entry(self.y_pos, y)

    def _set_ok(self, dev, msg):
        dev["canvas"].itemconfig(dev["led"], fill="green")
        self._set_entry(dev["status"], msg)

    def _set_device_error(self, dev, msg):
        dev["canvas"].itemconfig(dev["led"], fill="red")
        self._set_entry(dev["status"], msg)

    def _set_entry(self, entry, text):
        entry.config(state="normal")
        entry.delete(0, tk.END)
        entry.insert(0, str(text))
        entry.config(state="readonly")


if __name__ == "__main__":
    ControlGUI().mainloop()
