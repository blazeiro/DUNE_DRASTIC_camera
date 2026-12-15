# main.py

import tkinter as tk
from pathlib import Path 
from tkinter import ttk

from motor import MotorController
from camera import Camera
from gui import QCApp

def main():
    root = tk.Tk()
    root.title("QC Scan Application")
    root.geometry("1200x700")

    motor = MotorController()
    camera = Camera()

    app = QCApp(root, motor, camera)
    app.pack(fill="both", expand=True)
    root.mainloop()


if __name__ == "__main__":
    main()