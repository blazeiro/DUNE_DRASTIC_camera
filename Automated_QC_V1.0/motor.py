# motor.py

import serial
import time
import config


class MotorController:
    def __init__(self):
        self.MDX = None
        self.MDY = None
        self.x_position = 0
        self.y_position = 0

    def initialise(self):
        # --- Motor X ---
        self.MDX = serial.Serial(config.PORTX, config.BAUD, timeout=1)
        self.MDX.write(b"DE=1\r")
        self.MDX.write(b"EE=0\r")
        self.MDX.write(b"RC=20\r")
        self.MDX.write(b"HC=5\r")
        self.MDX.write(b"A=1000000\r")
        self.MDX.write(b"D=A\r")
        self.MDX.write(b"VM=500000\r")
        self.MDX.write(b"PR SN\r")
        self.MDX.write(b"PR VM\r")

        # --- Motor Y ---
        self.MDY = serial.Serial(config.PORTY, config.BAUD, timeout=1)
        self.MDY.write(b"DE=1\r")
        self.MDY.write(b"EE=0\r")
        self.MDY.write(b"RC=20\r")
        self.MDY.write(b"HC=5\r")
        self.MDY.write(b"A=1000000\r")
        self.MDY.write(b"D=A\r")
        self.MDY.write(b"VM=300000\r")
        self.MDY.write(b"PR SN\r")
        self.MDY.write(b"PR VM\r")

        self.x_position = 0
        self.y_position = 0

    def home(self):
        self.MDX.write(b"MA 0\r")
        self.MDY.write(b"MA 0\r")
        self.x_position = 0
        self.y_position = 0
        time.sleep(1.0)

    def move_x(self, delta_units: int):
        self.MDX.write(f"MR {delta_units}\r".encode("ascii"))
        self.x_position += delta_units
        time.sleep(config.MOVE_DELAY)

    def move_y(self, delta_units: int):
        self.MDY.write(f"MR {delta_units}\r".encode("ascii"))
        self.y_position += delta_units
        time.sleep(config.MOVE_DELAY)

    def close(self):
        if self.MDX:
            self.MDX.close()
        if self.MDY:
            self.MDY.close()
