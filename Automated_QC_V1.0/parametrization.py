import h5py
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from scipy.ndimage import label, binary_erosion
from scipy.optimize import least_squares
import time
from pathlib import Path

result = h5py.File(r"C:\Users\CRP-HERO\Documents\AnodeQC\lastimagetests\corrected_img_x07_y07_results.h5", "r")

result_set = result["Pitch"]
calib = 29.93

x = np.array(result_set[0])
y = np.array(result_set[1])
centroids = np.array((x,y)).T

im = plt.imread(r"C:\Users\CRP-HERO\Documents\Motors\Manual_Control\binarized_img.png")
im_original = plt.imread(r"C:\Users\CRP-HERO\Documents\AnodeQC\lastimagetests\corrected_img_x07_y07.png")
#implot = plt.imshow(im, origin="lower")#(np.flip(im, (0)),origin='lower')
#plt.scatter(x,y)
#plt.gca().invert_yaxis()

#plt.show()

def merge_data(loaddir, n_photos_x = 24, n_photos_y = 11, calib = 29.98):

    photo_size = 4480 / calib
    photo_names = []
    for i in range(n_photos_x):
        for j in range(n_photos_y):
            if i<10 and j<10:
                #photo_names.append(r"C:\Users\CRP-HERO\Documents\AnodeQC\021126_full_anode_test\corrected_img_x07_y07_results.h5")
                photo_names.append(Path(fr"{loaddir}\corrected_img_x0{i}_y0{j}_results.h5"))
            elif i<10 and j==10:
                photo_names.append(Path(fr"{loaddir}\corrected_img_x0{i}_y{j}_results.h5"))
            elif i>10 and j<10:
                photo_names.append(Path(fr"{loaddir}\corrected_img_x{i}_y0{j}_results.h5"))
            elif i>10 and j==10:
                photo_names.append(Path(fr"{loaddir}\corrected_img_x{i}_y{j}_results.h5"))

    x_cut_low = 150.
    x_cut_high = 4480. - 150.
    rot_angle = 30.
    counter_x = 0
    min_pitch = 2.98 - 1.9
    max_pitch = 2.98 + 0.9

    #print(photo_names[0])

    x = np.empty
    y = np.empty
    p = np.empty
    #file_1 = h5py.File(str(photo_names[0]), "r")
    #print(file_1)
    for k in range(len(photo_names)):
        file = h5py.File(photo_names[k], "r")
        x = np.append(x, np.array(file["Pitch"])[0].ravel().T)
        y = np.append(y, np.array(file["Pitch"])[1].ravel().T)
        p = np.append(p, np.array(file["Pitch"])[2].ravel().T)

    x = np.delete(x, 0)
    y = np.delete(y, 0)
    p = np.delete(p, 0)

    plt.scatter(x,y)
    plt.show()
    print("done")
    
    return


merge_data(r"C:\Users\CRP-HERO\Documents\AnodeQC\161126_full_anode_test")

def kasa(P):
    """Closed-form least-squares circle fit. P: (n,2) of (x,y)."""
    x, y = P[:, 0], P[:, 1]
    A = np.column_stack([x, y, np.ones(len(x))])
    s = np.linalg.lstsq(A, x**2 + y**2, rcond=None)[0]
    cx, cy = s[0] / 2, s[1] / 2
    return cx, cy, np.sqrt(max(s[2] + cx**2 + cy**2, 0))

def kasa_trimmed(P, k=2.5):
    cx, cy, r = kasa(P)
    res = np.abs(np.hypot(P[:, 0] - cx, P[:, 1] - cy) - r)
    keep = res < max(k * 1.4826 * np.median(res), 0.5)
    if keep.sum() >= 8 and not keep.all():
        cx, cy, r = kasa(P[keep])
        res = np.abs(np.hypot(P[keep, 0] - cx, P[keep, 1] - cy) - r)
    return cx, cy, r, np.sqrt(np.mean(res**2))

def fit_refined(P):
    cx, cy, r = kasa(P)                       # fast initial guess
    x, y = P[:, 0], P[:, 1]

    def f(p):
        return np.hypot(x - p[0], y - p[1]) - p[2]

    def jac(p):
        d = np.hypot(x - p[0], y - p[1]) + 1e-12
        return np.column_stack([-(x - p[0]) / d, -(y - p[1]) / d, -np.ones(len(x))])

    sol = least_squares(f, [cx, cy, r], jac=jac, loss="soft_l1",
                        f_scale=1.0, max_nfev=20)
    res_all = f(sol.x)                        # residuals over ALL edge pixels
    return (*sol.x, np.sqrt(np.mean(res_all**2)))

def fit_circles_fast(binary, centroids, min_edge=8, refine_iters=3):
    function_time_s = time.time()

    binary = binary.astype(bool)
    H, W = binary.shape
    cen = np.asarray(centroids, float)
    N = len(cen)

    lab, _ = label(binary, structure=np.ones((3, 3)))
    edge = binary & ~binary_erosion(binary, structure=np.ones((3, 3)))

    # group edge pixels by component label in one pass
    ey, ex = np.nonzero(edge)
    el = lab[ey, ex]
    order = np.argsort(el, kind="stable")
    ex, ey, el = ex[order], ey[order], el[order]
    labels_present = np.unique(el)
    starts = np.searchsorted(el, labels_present)
    ends = np.searchsorted(el, labels_present, side="right")
    groups = {l: np.column_stack([ex[s:e], ey[s:e]]).astype(float)
              for l, s, e in zip(labels_present, starts, ends)}

    ix = np.clip(np.round(cen[:, 0]).astype(int), 0, W - 1)
    iy = np.clip(np.round(cen[:, 1]).astype(int), 0, H - 1)
    comp = lab[iy, ix]

    out = {k: np.full(N, np.nan) for k in ("cx", "cy", "r", "rms")}
    n_shared = np.zeros(N, int)

    # members per component
    for c in np.unique(comp[comp > 0]):
        members = np.flatnonzero(comp == c)
        k = len(members)
        n_shared[members] = k
        P = groups.get(c)
        if P is None or len(P) < min_edge:
            continue

        if k == 1:
            out["cx"][members[0]], out["cy"][members[0]], out["r"][members[0]], out["rms"][members[0]] = fit_refined(P) #kasa_trimmed(P)
            continue

        # overlapping holes: alternate ownership <-> fit
        owner = np.linalg.norm(P[:, None] - cen[members][None], axis=2).argmin(1)
        params = [None] * k
        for _ in range(refine_iters):
            for j in range(k):
                pts = P[owner == j]
                if len(pts) >= min_edge:
                    params[j] = fit_refined(pts) #kasa_trimmed(pts)
            if any(p is None for p in params):
                break
            res = np.stack([np.abs(np.hypot(P[:, 0] - p[0], P[:, 1] - p[1]) - p[2])
                            for p in params], axis=1)
            owner = res.argmin(1)
        for j, m in enumerate(members):
            if params[j] is not None:
                out["cx"][m], out["cy"][m], out["r"][m], out["rms"][m] = params[j]

    med_r = np.nanmedian(out["r"])
    mad = np.nanmedian(np.abs(out["r"] - med_r)) * 1.4826 + 1e-9
    flag = (~np.isfinite(out["r"]) | (np.abs(out["r"] - med_r) / mad > 3.5)
            | (out["rms"] > 3 * np.nanmedian(out["rms"])))
    orphan_mask = binary & ~np.isin(lab, np.unique(comp[comp > 0]))

    function_time_e = time.time()
    print("Function time = " + str(function_time_e-function_time_s))

    return dict(**out, n_shared=n_shared, flag=flag, orphan_mask=orphan_mask)

def radial_correct(res, cx0, cy0, k, k_r=0.0, p=1.0):
    """
    Move centres along the radial direction by s = k * (rho/rho_max)**p pixels,
    and grow radii by dr = k_r * (rho/rho_max)**p pixels.
    k > 0 moves centres outwards, k < 0 inwards.
    """
    dx, dy = res["cx"] - cx0, res["cy"] - cy0
    rho = np.hypot(dx, dy)
    w = (rho / np.nanmax(rho)) ** p          # 0 at the axis, 1 at the edge
    ux, uy = dx / (rho + 1e-12), dy / (rho + 1e-12)

    res = dict(res)                           # don't overwrite the raw fit
    res["cx_corr"] = res["cx"] + k * w * ux
    res["cy_corr"] = res["cy"] + k * w * uy
    res["r_corr"]  = res["r"]  + k_r * w
    return res

cx0, cy0 = 2240, 2248

res = fit_circles_fast(im, centroids, 15, 5)
res2 = radial_correct(res, cx0, cy0, k=6.0, k_r=6.0, p=1.0)

"""fig, ax = plt.subplots(figsize=(8, 8))

ax.imshow(np.flip(im_original, (0)))
ax.imshow(im, cmap="gray", alpha=0.5)
ax.imshow(np.ma.masked_where(~res["orphan_mask"], res["orphan_mask"]),
          cmap="autumn", alpha=0.5)                       # blobs with no centroid
for x, y, r, bad, n in zip(res["cx"], res["cy"], res["r"], res["flag"], res["n_shared"]):
    if np.isfinite(r):
        ax.add_patch(Circle((x, y), r, fill=False, lw=1,
                            ec="red" if bad else ("cyan" if n > 1 else "lime")))
plt.show()"""


rho = np.hypot(res["cx"] - cx0, res["cy"] - cy0)
ok = ~res["flag"] & (res["n_shared"] == 1)

coef = np.polyfit(rho[ok], res["r"][ok], deg=2)          # robust: refit after dropping 3-sigma outliers
r_trend = np.polyval(coef, rho)
r_ref = np.polyval(coef, 0.0)                            # or the median r of holes with small rho

scale = r_ref / r_trend                                  # >1 where holes were shrunk
res["r_corr"] = res["r"] * scale


fig, ax = plt.subplots(figsize=(8, 8))

ax.imshow(np.flip(im_original, (0)))
ax.imshow(im, cmap="gray", alpha=0.5)
ax.imshow(np.ma.masked_where(~res["orphan_mask"], res["orphan_mask"]),
          cmap="autumn", alpha=0.5)                       # blobs with no centroid
for x, y, r, bad, n in zip(res2["cx_corr"], res2["cy_corr"], res2["r_corr"], res2["flag"], res2["n_shared"]):
    if np.isfinite(r):
        ax.add_patch(Circle((x, y), r, fill=False, lw=1,
                            ec="red" if bad else ("cyan" if n > 1 else "lime")))
plt.show()

"""plt.scatter(rho[ok], res["r"][ok], s=4)
plt.xlabel("distance from optical centre (px)"); plt.ylabel("fitted r (px)")
plt.show()"""

