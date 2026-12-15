# qc_worker.py

import threading
from pathlib import Path
import config
from time import sleep
import neoapi
from IPython.display import Image


class QCWorker(threading.Thread):
    def __init__(self, motor, camera, output_dir, update_cb):
        super().__init__(daemon=True)
        self.motor = motor
        self.camera = camera
        self.output_dir = Path(output_dir)
        self.update_cb = update_cb

        self._pause = threading.Event()
        self._stop = threading.Event()
        self._pause.set()


    def run(self):
        self.output_dir.mkdir(parents=True, exist_ok=True)


        img_id = 0

        # Always start from HOME
        self.motor.home()

        for ix in range(config.X_ITERATIONS):
            if self._stop.is_set():
                break

            for iy in range(config.Y_ITERATIONS):
                self._pause.wait()
                if self._stop.is_set():
                    break

                filename = self.output_dir / f"img_x{ix:02d}_y{iy:02d}.bmp"

                #self.camera.f.TriggerSoftware.Execute()

                # Capture image to disk
                img = self.camera.capture(filename)
                if not img:
                    print("Warning: image capture failed at {filename}")
                else:
                    self.update_cb(img)


                sleep(1)
                self.motor.move_y(config.Y_STEP_UNITS)
                print(f"Move X: {config.Y_STEP_UNITS} steps")

                sleep(1)

            # Return Y to home (absolute)
            self.motor.move_y(-config.Y_STEP_UNITS * config.Y_ITERATIONS)

            # Step X (except after last column)
            if ix < config.X_ITERATIONS - 1:
                self.motor.move_x(config.X_STEP_UNITS)
                sleep(5)

        # Final return home
        self.motor.home()

    def pause(self):
        self._pause.clear()

    def resume(self):
        self._pause.set()

    def stop(self):
        self._stop.set()
        self._pause.set()
