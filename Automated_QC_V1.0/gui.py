# gui.py

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from PIL import Image, ImageTk
import time
import os
import queue
import threading
import traceback

import multiprocessing as mp
import time

from julia_setup import julia_worker
from qc_worker import QCWorker
from lens_correction import LensCorrection

class QCApp(ttk.Frame):
    def __init__(self, root, motor, camera):
        super().__init__(root)

        self.start = 0
        self.end = 0
        self.motor = motor
        self.camera = camera
        self.worker = None
        self.calib = None
        self.winfo_toplevel().protocol("WM_DELETE_WINDOW", self._on_close)

        self.photos = []
        self.corrected_photos = []
        self.analysed_photos = []
        ctx = mp.get_context("spawn")
        self._analysis_q = ctx.Queue()
        self._result_q = ctx.Queue()
        self._proc = ctx.Process(target=julia_worker,
                                args=(self._analysis_q, self._result_q),
                                daemon=True)
        self._proc.start()
        # ...after self._build_layout():
        self._poll_results()

        self.pack(fill="both", expand=True)
        self._build_layout()

    # ==========================================================
    # Layout
    # ==========================================================
    def _build_layout(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=3)

        self._build_top_panel()
        self._build_bottom_panel()

    # ==========================================================
    # Top panel (¼ height)
    # ==========================================================
    def _build_top_panel(self):
        top = ttk.Frame(self, padding=5)
        top.grid(row=0, column=0, sticky="nsew")
        top.columnconfigure((0, 1), weight=1)

        # ---------- Upper left ----------
        left = ttk.LabelFrame(top, text="QC Information", padding=10)
        left.grid(row=0, column=0, sticky="nsew", padx=5)

        ttk.Label(left, text="Operator").grid(row=0, column=0, sticky="w")
        self.operator_entry = ttk.Entry(left)
        self.operator_entry.grid(row=0, column=1, sticky="ew")

        ttk.Label(left, text="Component ID").grid(row=1, column=0, sticky="w")
        self.component_entry = ttk.Entry(left)
        self.component_entry.grid(row=1, column=1, sticky="ew")

        ttk.Label(left, text="Output directory").grid(row=2, column=0, sticky="w")
        self.output_dir_var = tk.StringVar()
        ttk.Entry(left, textvariable=self.output_dir_var).grid(
            row=2, column=1, sticky="ew"
        )
        ttk.Button(left, text="Browse", command=self._select_directory).grid(
            row=2, column=2, padx=5
        )

        left.columnconfigure(1, weight=1)

        # ---------- Upper right ----------
        right = ttk.LabelFrame(top, text="System Control", padding=10)
        right.grid(row=0, column=1, sticky="nsew", padx=5)

        # ---------- Initialise motors ----------
        self.motor_led_canvas = tk.Canvas(right, width=18, height=18, highlightthickness=0)
        self.motor_led_canvas.grid(row=0, column=0, padx=(0, 5))
        self.motor_led = self.motor_led_canvas.create_oval(2, 2, 16, 16, fill="red")

        ttk.Button(right, text="Initialise motors",
                   command=self._init_motors).grid(row=0, column=1, sticky="ew", pady=2)

        # ---------- Connect camera ----------
        self.camera_led_canvas = tk.Canvas(right, width=18, height=18, highlightthickness=0)
        self.camera_led_canvas.grid(row=1, column=0, padx=(0, 5))
        self.camera_led = self.camera_led_canvas.create_oval(2, 2, 16, 16, fill="red")

        ttk.Button(right, text="Connect camera",
                   command=self._connect_camera).grid(row=1, column=1, sticky="ew", pady=2)

        # ---------- Separator ----------
        ttk.Separator(right, orient="horizontal").grid(row=2, column=0, columnspan=2, sticky="ew", pady=6)

        # ---------- QC Control Buttons ----------
        ttk.Button(right, text="Start QC", command=self._start_qc).grid(row=3, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Button(right, text="Start calibration", command=self._start_calibration).grid(row=3, column=5, columnspan=2, sticky="ew", pady=2)
        ttk.Button(right, text="Pause", command=self._pause_qc).grid(row=4, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Button(right, text="Stop", command=self._stop_qc).grid(row=5, column=0, columnspan=2, sticky="ew", pady=2)

    # ==========================================================
    # Bottom panel (¾ height)
    # ==========================================================
    def _build_bottom_panel(self):
        bottom = ttk.Frame(self, padding=5)
        bottom.grid(row=1, column=0, sticky="nsew")
        bottom.columnconfigure((0, 1), weight=1)
        bottom.rowconfigure(0, weight=1)

        # ---------- Last image ----------
        left = ttk.LabelFrame(bottom, text="Last image saved", padding=10)
        left.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)

        self.last_image_label = tk.Label(left)
        self.last_image_label.pack(fill="both", expand=True)

        self.last_image_name = tk.Label(left, text="")
        self.last_image_name.pack(fill="both", expand=True)

        # ---------- Analysis ----------
        right = ttk.LabelFrame(bottom, text="Image analysis", padding=10)
        right.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)

        self.analysed_image_label = tk.Label(right)
        self.analysed_image_label.pack(fill="both", expand=True)

        self.analysed_image_name = tk.Label(right, text="")
        self.analysed_image_name.pack(fill="both", expand=True)

        #self.analysis_text = tk.Text(right, height=10)
        #self.analysis_text.insert("end", "Analysis results will appear here")
        #self.analysis_text.pack(fill="both", expand=True)

    # ==========================================================
    # Callbacks
    # ==========================================================
    def _select_directory(self):
        path = filedialog.askdirectory()
        if path:
            self.output_dir_var.set(path)

    def _init_motors(self):
        try:
            self.motor.initialise()
            self.motor.home()
            self.motor_led_canvas.itemconfig(self.motor_led, fill="green")
        except Exception as e:
            print("Motor init error:", e)
            self.motor_led_canvas.itemconfig(self.motor_led, fill="red")

    def _connect_camera(self):
        try:
            self.camera.connect()
            if hasattr(self.camera, 'cam') and self.camera.cam.IsConnected():
                self.camera_led_canvas.itemconfig(self.camera_led, fill="green")
            else:
                self.camera_led_canvas.itemconfig(self.camera_led, fill="red")
                print("Camera connect error")
        except Exception as e:
            print("Camera connect error:", e)
            self.camera_led_canvas.itemconfig(self.camera_led, fill="red")

    def _start_qc(self):
        outdir = self.output_dir_var.get()
        self.start = time.time()
        if not outdir:
            messagebox.showerror(
                "Missing output directory",
                "Please select an existing output directory."
            )
            return

        if not Path(outdir).is_dir():
            messagebox.showerror(
                "Invalid directory",
                "Selected output directory does not exist."
            )
            return

        # --- SAVING THE INFORMATION RELEVANT TO THE PERFORMED SCAN ---
        metadata_name = Path(outdir) / Path(f"QC_information_{time.localtime().tm_hour}{time.localtime().tm_min}{time.localtime().tm_sec}" + \
                                            f"_{time.localtime().tm_mday}{time.localtime().tm_mon}{time.localtime().tm_year}.txt")
        metadata = open(metadata_name, "w")
        metadata_lines = [f"Operator: {str(self.operator_entry.get())}\n", f"Component: {str(self.component_entry.get())}\n"]
        metadata.writelines(metadata_lines)
        metadata.close()
        # ---

        self.calib = self._ensure_calib(outdir)

        if self.worker is None:
            self.worker = QCWorker(
                motor=self.motor,
                camera=self.camera,
                output_dir=outdir,
                update_cb=self._thread_safe_update,
                update_analysis=self._thread_safe_analysis_update,
                component_id=self.component_entry.get()
            )
            self.worker.start()
        
        self.worker.resume()

    def _pause_qc(self):
        if self.worker:
            self.worker.pause()

    def _stop_qc(self):
        # Stop the QCWorker thread
        if hasattr(self, 'worker') and self.worker:
            self.worker.stop()  # tells the thread to stop
            self.worker.join(timeout=3)  # wait for it to finish cleanly
            self.worker = None
        if self.calib:
            try:
                self.calib.stop()      # the join(timeout=2) version
            except Exception as e:
                print("Error stopping lens correction:", e)
            self.calib = None

        # Close motors
        try:
            if hasattr(self.motor, 'MDX') and self.motor.MDX.is_open:
                self.motor.MDX.close()
            if hasattr(self.motor, 'MDY') and self.motor.MDY.is_open:
                self.motor.MDY.close()
        except Exception as e:
            print("Error closing motors:", e)

        # Disconnect camera
        try:
            if hasattr(self.camera, 'disconnect'):
                self.camera.disconnect()
        except Exception as e:
            print("Error disconnecting camera:", e)

        # Reset LEDs
        self.motor_led_canvas.itemconfig(self.motor_led, fill="red")
        self.camera_led_canvas.itemconfig(self.camera_led, fill="red")

        print("QC stopped safely.")

    def _start_calibration(self):
        outdir = self.output_dir_var.get()

        if not outdir:
            messagebox.showerror(
                "Missing output directory",
                "Please select an existing output directory."
            )
            return

        if not Path(outdir).is_dir():
            messagebox.showerror(
                "Invalid directory",
                "Selected output directory does not exist."
            )
            return

        calib = self._ensure_calib(outdir)
        threading.Thread(target=self._calibrate_bg, args=(calib,), daemon=True).start()

    def _update_last_image(self, path: Path):
        try:
            self.photos.append(Path(path))
            img = Image.open(path)
            img.thumbnail((600, 600))  # resize for display
            self._last_img_tk = ImageTk.PhotoImage(img)
            self.last_image_label.configure(image=self._last_img_tk)
            self.last_image_name.config(text=str(path))
            self.end = time.time()
            print(self.end-self.start)
        except Exception as e:
            print(f"GUI WARNING: cannot open image {path}: {e}")

    def _thread_safe_update(self, path: Path):
        self.after(150, self._update_last_image, Path(path))

    def _thread_safe_analysis_update(self, path: Path):
        print("Applying lens-correction")
        self.calib.submit(path)

    def _on_corrected(self, path_corr, path_uncorr):
        self.corrected_photos.append(Path(path_corr))
        self._analysis_q.put(str(path_corr))

        # Removing the uncorrected photo preceding the last corrected photo
        self._delete_previous_image(path_uncorr, False)


    def _ensure_calib(self, outdir):
        if self.calib is None:
            self.calib = LensCorrection(camera=self.camera, output_dir=outdir,
                                        on_done=self._on_corrected)
        return self.calib

    def _calibrate_bg(self, calib):
        try:
            img = calib._dots_calibration()
        except Exception:
            traceback.print_exc()
            self.root.after(0, lambda: messagebox.showerror(
                "Calibration failed", "See console for details."))
            return
        self._thread_safe_analysis_update(img)

    def _poll_results(self):
        try:
            while True:
                status, payload = self._result_q.get_nowait()
                if status == "ok":
                    self._update_analysed_image(Path(payload))
                else:
                    print(f"Analysis failed for {payload}")
        except queue.Empty:
            pass
        self.after(100, self._poll_results)

    def _on_close(self):
        #print("on_close called")
        print("Closing QCapp")
        try:
            self._stop_qc()
        except Exception as e:
            print("Error during shutdown:", e)
        finally:
            if self._proc.is_alive():
                self._proc.kill()
            self.winfo_toplevel().destroy()

    def _delete_previous_image(self, path: Path, analysis: bool):
        previous_image = None
        current_index = 0
        
        if analysis == True:
            current_index = self.analysed_photos.index(path)
            if current_index == 0:
                print("No previous photos")
            else:
                previous_image = self.analysed_photos[current_index-1]
        else:
            current_index = self.photos.index(path)
            if current_index == 0:
                print("No previous photos")
            else:
                previous_image = self.photos[current_index-1] 

        if current_index != 0 and current_index != 1:
            if os.path.exists(previous_image):
                #print(f"File exists, can be removed: {previous_image}")
                print(f"Removing {previous_image}")
                os.remove(previous_image)
            else:
                print("File does not exist, cannot be removed")

    def _update_analysed_image(self, path: Path):
        self.analysed_photos.append(path)
        img = Image.open(path)
        img.thumbnail((600, 600))
        self._analysed_img_tk = ImageTk.PhotoImage(img)
        self.analysed_image_label.configure(image=self._analysed_img_tk)
        self.analysed_image_name.config(text=str(path))

        self._delete_previous_image(path, True)
