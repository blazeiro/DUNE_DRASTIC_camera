import numpy as np
import discorpy.losa.loadersaver as losa
import discorpy.prep.preprocessing as prep
import discorpy.proc.processing as proc
import discorpy.post.postprocessing as post
import discorpy.prep.linepattern as lprep
import discorpy.util.utility as util
import matplotlib.pyplot as plt
from scipy import ndimage as ndi
from scipy.fftpack import fft2, ifft2
from scipy.ndimage.measurements import center_of_mass
from skimage.filters import threshold_otsu
from skimage.segmentation import clear_border
import skimage.morphology as morph
import skimage.measure as meas
from skimage.transform import radon
from pathlib import Path
import traceback

import threading
import queue

class LensCorrection:

    def __init__(self, camera, output_dir, on_done=None):
        self.output_dir = Path(output_dir)
        self.camera = camera 
        self.on_done = on_done
        self.task_queue = queue.Queue()
        self.results = []
        self._stop = False
        self._worker = threading.Thread(target=self._run, daemon=True)
        self._worker.start()

    def submit(self, filepath):
        self.task_queue.put(Path(filepath))

    def stop(self):
        self._stop = True
        if threading.current_thread() is not self._worker:
            self._worker.join(timeout=2)

    def _run(self):
        while not self._stop:
            try:
                filepath = self.task_queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                path_corr = self._apply_correction(filepath)
                #path_corr = filepath
                self.results.append(path_corr)
                if self.on_done:
                    self.on_done(path_corr, filepath) # Including uncorrected-file path for removal
            except Exception:
                traceback.print_exc()
            finally:
                self.task_queue.task_done()

    def calc_centroid_distance(self, mat, ratio=1):
        """
        Slightly edited version of the prep.calc_size_distance() Discorpy function.
        Instead of the median size and distance, this function returns the raw centroid position, 
        NN-distance, and diameter data for each identified dot. 
        This can then be plotted as a heatmap to confirm the efficacy of the distortion correction.

        Parameters
        ----------
        mat : array_like
            2D binary array.
        ratio : float
            Used to select the ROI around the middle of an image. For the purposes of the function, the ratio should be 1.

        Returns
        -------
        list_cent : array
            Centroid positions [px] of the identified dots.
        list_dist : array
            Distance [px] between two nearest (NN) dots.
        dot_diam : array
            Diameter [px] calculated from the approximate-area array, list_sum.
        """
        mat = prep._select_roi(mat, ratio)
        mat = np.int16(clear_border(mat))
        mat_label, num_dots = ndi.label(mat)
        list_index = np.arange(1, num_dots + 1)
        list_sum = ndi.sum(mat, labels=mat_label, index=list_index)

        # Calculating diameters
        dot_diam = 2*np.sqrt(list_sum/np.pi) 

        list_cent = np.asarray(
            center_of_mass(mat, labels=mat_label, index=list_index))

        list_dist = [np.sort(np.sqrt((dot[0] - list_cent[:, 0]) ** 2
                                    + (dot[1] - list_cent[:, 1]) ** 2))[1]
                    for dot in list_cent]
        return list_cent, list_dist, dot_diam

    def plot_distance_diameter_heatmap(self, mat1_params, corrected_mat1_params, output_base : str):

        mat1_centroids = mat1_params[0]
        mat1_dist = mat1_params[1]
        mat1_diam = mat1_params[2]

        corrected_mat1_centroids = corrected_mat1_params[0]
        corrected_mat1_dist = corrected_mat1_params[1]
        corrected_mat1_diam = corrected_mat1_params[2]

        # Plotting a NN-distance heatmap to check the correction

        all_dist = np.concatenate([mat1_dist, corrected_mat1_dist])
        vmin, vmax = min(all_dist) - 5, max(all_dist) + 5

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6), dpi=100, sharex=True, sharey=True)

        sc1 = ax1.scatter(mat1_centroids[:, 1], mat1_centroids[:, 0], c=mat1_dist,
                            cmap='hot', vmin=vmin, vmax=vmax)
        ax1.set_title("Before correction")
        ax1.set_aspect('equal')

        sc2 = ax2.scatter(corrected_mat1_centroids[:, 1], corrected_mat1_centroids[:, 0],
                            c=corrected_mat1_dist, cmap='hot', vmin=vmin, vmax=vmax)
        ax2.invert_yaxis()
        ax2.set_title("After correction")
        ax2.set_aspect('equal')

        fig.colorbar(sc2, ax=[ax1, ax2], shrink=0.8, label="Distance to nearest neighbor")
        fig.suptitle("Distance to NN [px]")
        plt.savefig(output_base + "/dist_before_after_corr.png")
        plt.close()
        
        # Plotting a diameter heatmap to check the correction

        all_diam = np.concatenate([mat1_diam, corrected_mat1_diam])
        vmin, vmax = min(all_diam) - 0.3, max(all_diam) + 0.3

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6), dpi=100, sharex=True, sharey=True)

        sc1 = ax1.scatter(mat1_centroids[:, 1], mat1_centroids[:, 0], c=mat1_diam,
                            cmap='cool', vmin=vmin, vmax=vmax)
        ax1.set_title("Before correction")
        ax1.set_aspect('equal')

        sc2 = ax2.scatter(corrected_mat1_centroids[:, 1], corrected_mat1_centroids[:, 0],
                            c=corrected_mat1_diam, cmap='cool', vmin=vmin, vmax=vmax)
        ax2.invert_yaxis()
        ax2.set_title("After correction")
        ax2.set_aspect('equal')

        fig.colorbar(sc2, ax=[ax1, ax2], shrink=0.8, label="Diameter")
        fig.suptitle("Diameter [px]")
        plt.savefig(output_base + "/diam_before_after_corr.png")
        plt.close()

    def make_calibration_image(self, output_base : str, height : int, width : int, lines : bool, dots : bool):

        """
        Function taken from the Discorpy documentation, chapter 4.1.2. Used to generate a calibration-image pdf.
        """

        #height = 4496
        #width = 4480
        if dots:
            dot_pattern = util.make_dot_pattern(
                height=height,
                width=width,
                dot_distance=100,   # ~3.45 mm center-to-center
                dot_size=24,        # ~0.41 mm diameter (<-- for 12, originally)
                margin=100          # ~3.45 mm
            )
            losa.save_image(output_base + "/dots_s24.pdf", dot_pattern)

        elif lines:
            line_pattern = util.make_line_pattern(height=height, width=width,
                                                line_distance=100, line_size=9, margin=50)
            losa.save_image(output_base + "/lines_1.pdf", line_pattern)

            line_pattern = util.make_line_pattern(height=height, width=width,
                                                        line_distance=50, line_size=9, margin=50)
            losa.save_image(output_base + "/lines_2.pdf", line_pattern)
            
            line_pattern = util.make_line_pattern(height=height, width=width,
                                                        line_distance=19, line_size=3, margin=25)
            losa.save_image(output_base + "/lines_3.pdf", line_pattern)

        else:
            chessboard = util.make_chessboard(height=height, width=width, size=100, margin=50)
            losa.save_image(output_base + "/chessboard.jpg", chessboard)

    def _dots_calibration(self):

        """Have to update this to save the corrected image; then add self.new_result_event.set() after saving, then read that in the gui script with 
        LensCorrection.new_result_event.wait()
        LensCorrection.new_result_event.clear()
        path = LensCorrection.last_saved_path"""

        """
        Function assembled from the Discorpy documentation, chapter 3.3.1. 
        The calibration image is binarized and segmented into distinct white dots and black background.
        Horizontal and vertical lines are fitted to the dot grid, with the assumption that they should be completely flat.
        The algorithm then calculates the fit residuals and approximates the transformation matrix necessary to turn a flat grid into the given disortion.
        Furthermore, the algorithm finds the relative centre of distortion. The aforementioned parameters are stored within the variables:
        
        - xcenter (of distortion);
        - ycenter;
        - list_fact.

        These can be applied to any image afterwards, provided the disortion (camera parameters and position) stays the same.
        """

        print('Calibration started \n')

        file_path = self.output_dir / "calib_img.bmp"

        img = self.camera.capture(file_path)

        # Initial parameters
        num_coef = 5  # Number of polynomial coefficients
        mat0 = losa.load_image(img) # Load image
        (height, width) = mat0.shape

        mat1 = prep.binarization(mat0)
        # Calculate the median dot size and distance between them.
        (dot_size, dot_dist) = prep.calc_size_distance(mat1)

        # Remove non-dot objects
        mat1 = prep.select_dots_based_size(mat1, dot_size)
        # Remove non-elliptical objects
        mat1 = prep.select_dots_based_ratio(mat1)
        losa.save_image(self.output_dir / "segmented_dots.jpg", mat1) # Save image for checking

        (mat1_centroids, mat1_dist, mat1_diam) = self.calc_centroid_distance(mat1)

        
        # Calculate the slopes of horizontal lines and vertical lines.
        hor_slope = prep.calc_hor_slope(mat1)
        ver_slope = prep.calc_ver_slope(mat1)
        print("Horizontal slope: {0}. Vertical slope {1}".format(hor_slope, ver_slope))

        # Group points to horizontal lines
        list_hor_lines = prep.group_dots_hor_lines(mat1, hor_slope, dot_dist)
        # Group points to vertical lines
        list_ver_lines = prep.group_dots_ver_lines(mat1, ver_slope, dot_dist)
        # Optional: remove horizontal outliers
        list_hor_lines = prep.remove_residual_dots_hor(list_hor_lines, hor_slope)
        # Optional: remove vertical outliers
        list_ver_lines = prep.remove_residual_dots_ver(list_ver_lines, ver_slope)

        list_hor_data = post.calc_residual_hor(list_hor_lines, 0.0, 0.0)
        list_ver_data = post.calc_residual_ver(list_ver_lines, 0.0, 0.0)


        # Calculate the center of distortion
        (xcenter, ycenter) = proc.find_cod_coarse(list_hor_lines, list_ver_lines)
        # Calculate coefficients of the correction model
        list_fact = proc.calc_coef_backward(list_hor_lines, list_ver_lines,
                                            xcenter, ycenter, num_coef)
        # Save the results for later use.
        losa.save_metadata_txt(self.output_dir / "coefficients_radial_distortion.txt",
                            xcenter, ycenter, list_fact)
        print("X-center: {0}. Y-center: {1}".format(xcenter, ycenter))
        print("Coefficients: {0}".format(list_fact))
        print("Calibration complete")


        self._coeffs = None   # force reload of the new coefficients and map rebuild
        return img

    def _apply_correction(self, file_path):

        mat0 = losa.load_image(file_path, average=False) # Load image
        #mat0 = losa.load_image(r"C:\Users\CRP-HERO\Documents\AnodeQC\1-pre-production\calib\img_x00_y00.bmp", average=False) # Load image

        # Load coefficients from previous calculation if need to
        (xcenter, ycenter, list_fact) = losa.load_metadata_txt(self.output_dir / "coefficients_radial_distortion.txt")
        # Correct the image
        corrected_mat = util.unwarp_color_image_backward(mat0, xcenter, ycenter, list_fact)

        # Save results. Note that the output is 32-bit numpy array. Convert to lower-bit if need to.
        result_path = self.output_dir / Path("corrected_"+str(Path(file_path).stem)+".png")
        losa.save_image(result_path, corrected_mat)

        return result_path