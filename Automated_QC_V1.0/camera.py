# camera.py
from time import sleep

import neoapi
from pathlib import Path
import time


class Camera:
    def __init__(self):
        self.cam = None

    def connect(self):
        self.cam = neoapi.Cam()
        self.cam.Connect()
        # 1. Disable Auto Gain
        self.cam.f.GainAuto.value = neoapi.GainAuto_Off
        self.cam.f.Gain.value = 1
        self.cam.f.ExposureTime.Set(1500000) # changed exposure time 120000 to 240000 for test 2550182
        #self.cam.f.BrightnessAutoNominalValue.Set(0.6)
        self.cam.f.TriggerMode.value = neoapi.TriggerMode_Off
        self.cam.f.AcquisitionMode.value = neoapi.AcquisitionMode_Continuous

    def capture(self, filepath: Path):

        if not self.cam.IsConnected():
            print("Camera not connected")
            return False

        img = None

        # wait up to 2 seconds for a valid frame
        t0 = time.time()

        while time.time() - t0 < 2.0:

            img = self.cam.GetImage()

            if img is not None and not img.IsEmpty():
                break

            time.sleep(0.02)

        if img is None or img.IsEmpty():
            print("WARNING: Empty image received")
            return False

        img.Save(str(filepath))
        del img  # release buffer immediately

        #print(f"Saved:{filepath}")
        print("Saved path:",str(filepath))
        path=str(filepath)
        #time.sleep(2)
        return path



    def disconnect(self):
        if self.cam:
            self.cam.Disconnect()
