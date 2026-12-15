import sys
import neoapi
print("neoapi imported successfully")
import os
import csv
from IPython.display import Image, display
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
import numpy as np
from datetime import datetime

camera = neoapi.Cam()
camera.Connect() 
print("Camera connected:", camera.IsConnected())

# Camera info
model = camera.GetFeature("DeviceModelName").GetValue()
serial = camera.GetFeature("DeviceSerialNumber").GetValue()
print("Model:", model)
print("Serial:", serial)

# Manual exposure
camera.GetFeature("ExposureAuto").SetValue("Off")
camera.GetFeature("ExposureMode").SetValue("Timed")
if camera.GetFeature("SequencerMode").GetValue() == "On":
    camera.GetFeature("SequencerMode").SetValue("Off")
camera.GetFeature("ExposureTime").SetValue(80000)  # 10 ms

# Capture and save image
image = camera.GetImage()
image.Save("getting_started.bmp")
print("Saved getting_started.bmp")

# Plot using saved file
img = mpimg.imread("getting_started.bmp")
plt.imshow(img, cmap='gray')
plt.title("Captured Image")
plt.axis('off')
plt.show()

# Disconnect
camera.Disconnect()
print("Camera disconnected successfully.")
