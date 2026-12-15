# qc_worker.py

import threading
from pathlib import Path
import config
from time import sleep
import neoapi
from IPython.display import Image


class QCWorker(threading.Thread):
    def __init__(self, motor, camera, output_dir, update_cb, update_analysis, component_id):
        super().__init__(daemon=True)
        self.motor = motor
        self.camera = camera
        self.output_dir = Path(output_dir)
        self.update_cb = update_cb
        self.update_analysis = update_analysis
        self.component_id = str(component_id)

        self._pause_event = threading.Event()
        self._stop_event = threading.Event()
        self._pause_event.set()


    def run(self):
        self.output_dir.mkdir(parents=True, exist_ok=True)
        how_many_moves_y = 0
        img_id = 0

        # Always start from HOME
        self.motor.home()

        for ix in range(config.X_ITERATIONS):
            print(f"IX: {ix}")
            if self._stop_event.is_set():
                break

            # Save the first photo before moving Y
            filename = self.output_dir / f"{self.component_id}img_x{ix:02d}_y00.bmp"
            img = self.camera.capture(filename)

            if not img:
                print(f"Warning: image capture failed at {filename}")
            else:
                self.update_cb(img)
                self.update_analysis(img)

            # Move Y 10 times and save a photo after each movement
            for iy in range(1, config.Y_ITERATIONS + 1):
                print(f"IY: {iy}")
                self._pause_event.wait()

                if self._stop_event.is_set():
                    break

                sleep(1)

                self.motor.move_y(config.Y_STEP_UNITS)
                how_many_moves_y += 1
                print(f"Move Y: {config.Y_STEP_UNITS} steps")

                sleep(1)

                filename = self.output_dir / f"{self.component_id}img_x{ix:02d}_y{iy:02d}.bmp"

                img = self.camera.capture(filename)

                if not img:
                    print(f"Warning: image capture failed at {filename}")
                else:
                    print("UPDATE IMG")
                    self.update_cb(img)
                    self.update_analysis(img)

            # Return Y to home (absolute)
            #self.motor.move_y(-config.Y_STEP_UNITS * config.Y_ITERATIONS)
            self.motor.move_y(-config.Y_STEP_UNITS * how_many_moves_y)
            print("RESET Y")
            # Reset number of y moves recorded
            how_many_moves_y = 0

            # Step X (except after last column)
            if ix < config.X_ITERATIONS - 1:
                print("MOVE X")
                self.motor.move_x(config.X_STEP_UNITS)
                sleep(5)

        # Final return home
        print("RETURN HOME")
        self.motor.home()

    def pause(self):
        print("Scan PAUSED")
        self._pause_event.clear()

    def resume(self):
        print("Scan RESUMED")
        self._pause_event.set()

    def stop(self):
        self._stop_event.set()
        self._pause_event.set()
