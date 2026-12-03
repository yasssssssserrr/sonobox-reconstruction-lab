"""Build the website's browser assets for three showcase recordings: CIRS, small and large forearm phantom.

For each recording and each calibration (Matrix 1, Matrix 2): 64 display frames (lossless PNG of the raw frame),
a per-pixel target probability for them (bone cortex from the nnU-Net, or the dark tube lumens of the CIRS phantom),
the full-resolution surface (STL) and cropped uint8 slice volumes (ultrasound, mask, CT placed by its rigid fit).
Everything is read from finished research outputs; nothing is fitted here.

    python tools/build_showcase_assets.py --project PATH/TO/robotic_us_reconstruction --site .

Needs the research package (robotic_us_reconstruction) and its outputs on this machine.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

import numpy as np

DATE = "20261203"
FRAMES_SHOWN = 64
CIRS_DARK = (15.0, 40.0)  # grey levels: tube lumen fully below the first, tissue above the second
CIRS_ROWS = (55, 340)  # image rows between the near-field echoes and the deep dark band
CIRS_VOLUME_THRESHOLD = 28  # grey level of the smoothed volume taken as lumen for the surface
CIRS_MIN_VOXELS = 2000  # smaller dark pieces are speckle or support edges, not tubes


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cases(project: Path):
    out = project / "outputs"
    return [
        {"id": "164526", "kind": "cirs", "title": "CIRS phantom", "subtitle": "Tube targets checked against CT",
         "mhd": Path(r"C:\Users\Ibourk\source\repos\sonobox_student\robotic_us_reconstruction\outputs\cirs_164526_20261202\input\PhilipsEpiq7_ROS2_Transform_20260805_164526.mhd"),
         "frames": [[28, 489]], "lag_ms": -125.0, "grey": out / "cirs_164526_20261202/final/164526", "cortex": None,
         "ct": out / "cirs_164526_20261202/ct_check/ref/series_1904/ct_lps.mha", "ct_window": [-30.0, 150.0],
         "ct_label": "CT 1904",
         "text": {
             "target": "Tube lumen", "viewer_title": "Tube and sphere surfaces", "mask_label": "Tube mask",
             "surface_caption": ("The dark tube and sphere lumens of the CIRS phantom, segmented by an intensity "
                                 "threshold in the reconstructed volume (0.25 mm voxels, pose lag -125 ms)."),
             "source_note": ("Original frames with their robot poses. The overlay marks the dark tube lumens by an "
                             "intensity threshold; it is not a learned prediction."),
             "result": ("Held-out tube distance to CT 1904 after a leave-one-tube-out rigid fit: 0.20 mm RMS with "
                        "Matrix 1 and 1.02 mm with Matrix 2 (this reconstruction)."),
             "button": "462 frames · tubes vs CT"}},
        {"id": "192447", "kind": "forearm", "title": "Small forearm phantom", "subtitle": "Bone surface, never annotated",
         "mhd": Path(r"C:\Users\Ibourk\Downloads\Data_for_Vol_Rec_3\Data_for_Vol_Rec_3\PhilipsEpiq7_ROS2_Transform_20260918_192447.mhd"),
         "frames": [[0, 319]], "lag_ms": 0.0, "grey": out / "site_20261203/grey/192447",
         "cortex": out / "site_20261203/cortex_192447/192447",
         "ct": out / "forearm_ct_registration_20261103/ct/CT1301_bone_mask.mha", "ct_hu": out / "forearm_ct_registration_20261103/ct/CT1301_small_forearm_LPS.mha",
         "ct_window": [-500.0, 100.0], "ct_label": "CT 1301",
         "ct_from_local": {k: Path(rf"D:\USRecon_Results_20261109\outputs\cortex_volumes_mhd_20261108\192447\{k}\manifest.json")
                           for k in ("matrix_1", "matrix_2")},
         "text": {
             "target": "Bone cortex", "viewer_title": "Bone surface", "mask_label": "Bone mask",
             "surface_caption": ("Visible bone cortex predicted by the 2D nnU-Net in every frame and fused at 0.3 mm. "
                                 "It shows the probe-facing bone surface, not a filled bone."),
             "source_note": ("Overlay: bone cortex predicted by the nnU-Net. This sweep was never annotated; it nearly "
                             "repeats annotated sweeps of the same phantom."),
             "result": ("97 % of the bone voxels lie within 2 mm of the CT 1301 bone and none more than 5 mm away "
                        "(Matrix 1, rigid placement without landmarks)."),
             "button": "320 frames · never annotated"}},
        {"id": "155423", "kind": "forearm", "title": "Large forearm phantom", "subtitle": "19 line scans, never in training",
         "mhd": Path(r"C:\Users\Ibourk\Downloads\big_forearm_trial1\big_forearm_trial1\PhilipsEpiq7_ROS2_Transform_20261117_155423.mhd"),
         "frames": [[87, 1345]], "lag_ms": -100.0, "grey": out / "site_20261203/grey/155423",
         "cortex": out / "site_20261203/cortex_155423/155423",
         "ct": out / "forearm_ct_registration_20261103/ct/CT1601_bone_mask.mha", "ct_hu": out / "forearm_ct_registration_20261103/ct/CT1601_big_forearm_LPS.mha",
         "ct_window": [-500.0, 100.0], "ct_label": "CT 1601",
         "alignments": out / "big_forearm_trial1_20261117/ct_registration/alignments.json",
         "text": {
             "target": "Bone cortex", "viewer_title": "Bone surface", "mask_label": "Bone mask",
             "surface_caption": ("Visible bone cortex predicted by the 2D nnU-Net and fused at 0.35 mm, with a pose lag "
                                 "of -100 ms and 1.5 mm blur along the fast line scans."),
             "source_note": ("Overlay: bone cortex predicted by the nnU-Net. This recording was never used in "
                             "training; the arm stands in water and the probe images it from the side."),
             "result": ("87 % of the bone voxels lie within 2 mm of the CT 1601 bone and 0.5 % more than 5 mm away "
                        "(Matrix 1, rigid placement without landmarks)."),
             "button": "1,259 frames · never in training"}},
    ]


def png_bytes(image):
    from PIL import Image

    buffer = io.BytesIO()
    Image.fromarray(image).save(buffer, format="PNG", optimize=True)
    data = buffer.getvalue()
    with Image.open(io.BytesIO(data)) as readback:
        if not np.array_equal(np.asarray(readback), image):
            raise ValueError("PNG and raw pixels differ")
    return data


def cirs_probability(image):
    from scipy.ndimage import gaussian_filter

    smooth = gaussian_filter(image.astype(np.float32), 1.5)
    low, high = CIRS_DARK
    probability = np.clip((high - smooth) / (high - low), 0, 1).astype("<f4")
    keep = np.zeros_like(probability, dtype=bool)
    keep[CIRS_ROWS[0]:CIRS_ROWS[1]] = True
    keep[:, np.all(image == 0, axis=0)] = False  # export border column
    probability[~keep] = 0
    return probability


def cirs_lumen(grey, supported, origin_z, voxel, calibration_z0, spacing_row):
    """Tube and sphere lumen mask of the reconstructed CIRS volume (z, y, x)."""
    from scipy import ndimage

    smooth = ndimage.gaussian_filter(grey.astype(np.float32), 1.0)
    inside = ndimage.binary_erosion(supported > 0, iterations=3)
    z_mm = origin_z + np.arange(grey.shape[0]) * voxel
    rows = (z_mm - calibration_z0) / spacing_row  # Matrix 1 maps image rows onto tool z
    band = (rows >= CIRS_ROWS[0]) & (rows <= CIRS_ROWS[1])
    lumen = (smooth < CIRS_VOLUME_THRESHOLD) & inside & band[:, None, None]
    labels, count = ndimage.label(lumen)
    sizes = np.bincount(labels.ravel())
    keep = np.flatnonzero(sizes >= CIRS_MIN_VOXELS)
    keep = keep[keep > 0]
    return np.isin(labels, keep)


def resample_ct(ct_path, reference, local_to_ct, nearest):
    import SimpleITK as sitk

    image = sitk.ReadImage(str(ct_path), sitk.sitkFloat32)
    transform = sitk.AffineTransform(3)
    transform.SetMatrix(tuple(np.asarray(local_to_ct)[:3, :3].ravel()))
    transform.SetTranslation(tuple(np.asarray(local_to_ct)[:3, 3]))
    method = sitk.sitkNearestNeighbor if nearest else sitk.sitkLinear
    return sitk.GetArrayFromImage(sitk.Resample(image, reference, transform, method, -1024.0))


def write_gz(path: Path, array: np.ndarray, public: str):
    raw = np.ascontiguousarray(array, dtype=np.uint8).tobytes()
    data = gzip.compress(raw, compresslevel=9, mtime=0)
    path.write_bytes(data)
    return {"file": public, "sha256": sha(data), "uncompressed_sha256": sha(raw), "bytes": len(data)}


def build(project: Path, site: Path):
    sys.path[:0] = [str(project), str(project / "src")]
    import SimpleITK as sitk

    from robotic_us_reconstruction.io.mhd import parse_mhd
    from robotic_us_reconstruction.reconstruction import sweep_volume as sv
    from scripts.export_tracked_cortex_stl import write_mesh

    assets = site / "dist/assets"
    root = assets / DATE
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    calibrations = {}
    for key, spec in (("matrix_1", "1"), ("matrix_2", "2")):
        matrix = sv.load_matrix(spec)
        metres = json.loads(matrix.path.read_text("utf-8"))["matrix_us_to_ee_m"]
        calibrations[key] = {"matrix_mm": matrix.matrix_mm.tolist(), "supplied_matrix_metres": metres,
                             "calibration_source_sha256": matrix.sha256}
    out_cases, slices = [], []
    for case in cases(project):
        sweep, folder = case["id"], root / case["id"]
        (folder / "frames").mkdir(parents=True)
        public = f"assets/{DATE}/{sweep}"
        sequence = parse_mhd(case["mhd"])
        frames = sv.select_frames(sequence, case["frames"])
        if case["lag_ms"]:
            frames = sv.retimed(sequence, frames, case["lag_ms"])
        indices = [f.index for f in frames]
        reference_inverse = np.linalg.inv(frames[0].transform)
        raw = sequence.memmap()
        shown = [frames[i] for i in np.linspace(0, len(frames) - 1, FRAMES_SHOWN).round().astype(int)]
        cortex_manifest = None
        if case["cortex"]:
            cortex_manifest = json.loads((case["cortex"] / "manifest.json").read_text("utf-8"))
            if cortex_manifest["original_frame_indices"] != indices:
                raise ValueError(f"{sweep}: cortex frames differ from the selection")
        metadata, probabilities = [], []
        for frame in shown:
            image = np.asarray(raw[frame.index])
            data = png_bytes(image)
            (folder / "frames" / f"{frame.index:06d}.png").write_bytes(data)
            if cortex_manifest:
                record = next(r for r in cortex_manifest["frames"] if r["index"] == frame.index)
                if record["raw_frame_sha256"] != sha(image.tobytes()):
                    raise ValueError(f"{sweep} frame {frame.index}: prediction belongs to other pixels")
                with np.load(case["cortex"] / "probabilities" / f"frame_{frame.index:06d}.npz") as stored:
                    probability = stored["cortex_probability"].astype("<f4")
            else:
                probability = cirs_probability(image)
            metadata.append({"index": frame.index, "timestamp_s": frame.timestamp,
                             "image": f"{public}/frames/{frame.index:06d}.png", "png_sha256": sha(data),
                             "source_frame_bytes_sha256": sha(image.tobytes()), "spacing_xy_mm": list(frame.spacing_mm),
                             "pose_local_from_tool_mm": (reference_inverse @ frame.transform).tolist(),
                             "target_pixels_at_0_5": int((probability > .5).sum()),
                             "probability_bytes_sha256": sha(probability.tobytes())})
            probabilities.append(probability)
        chunks = []
        for start in range(0, FRAMES_SHOWN, 16):
            raw_bytes = np.stack(probabilities[start:start + 16]).astype("<f4").tobytes()
            data = gzip.compress(raw_bytes, compresslevel=6, mtime=0)
            name = f"probabilities_{start:02d}.f32.gz"
            (folder / name).write_bytes(data)
            chunks.append({"file": f"{public}/{name}", "start": start, "frames": 16, "sha256": sha(data),
                           "uncompressed_sha256": sha(raw_bytes), "uncompressed_bytes": len(raw_bytes)})
        meshes, grids = {}, []
        for key in ("matrix_1", "matrix_2"):
            grey_dir = case["grey"] / key
            grey_manifest = json.loads((grey_dir / "manifest.json").read_text("utf-8"))
            grey_image = sitk.ReadImage(str(grey_dir / "ultrasound_volume.mha"))
            grey = sitk.GetArrayFromImage(grey_image)
            supported = sitk.GetArrayFromImage(sitk.ReadImage(str(grey_dir / "supported_mask.mha")))
            if not np.allclose(grey_manifest["tracker_from_local_mm"], frames[0].transform, atol=1e-6):
                raise ValueError(f"{sweep} {key}: grey volume uses another reference pose")
            voxel = grey_image.GetSpacing()[0]
            if case["cortex"]:
                cortex_dir = case["cortex"] / "reconstruction" / key
                result = json.loads((cortex_dir / "manifest.json").read_text("utf-8"))
                mask_image = sitk.ReadImage(str(cortex_dir / "visible_cortex_binary.mha"))
                if (mask_image.GetSize() != grey_image.GetSize()
                        or not np.allclose(mask_image.GetOrigin(), grey_image.GetOrigin(), atol=1e-4)
                        or not np.allclose(result["tracker_from_local_mm"], frames[0].transform, atol=1e-6)):
                    raise ValueError(f"{sweep} {key}: bone and grey volumes are not on one grid")
                mask = sitk.GetArrayFromImage(mask_image) > 0
                shutil.copy2(cortex_dir / "visible_cortex_preview.stl", folder / f"{key}.stl")
                mesh_info = {"voxel_mm": result["voxel_mm"], "sigma_mm": result["gaussian_sigma_mm"],
                             "threshold": result["cortex_probability_threshold"]}
                bounds = result["mesh"]["bounds_xyz_mm"]
            else:
                calibration = sv.load_matrix(key[-1]).matrix_mm
                # tool z of image row r is about t_z + r * spacing * C[2, 1] (C[2, 1] = 1 for Matrix 1, cos 14.5° for Matrix 2)
                mask = cirs_lumen(grey, supported, grey_image.GetOrigin()[2], voxel, calibration[2, 3],
                                  frames[0].spacing_mm[1] * calibration[2, 1])
                mesh = write_mesh(mask.astype(np.uint8), grey_image, folder / f"{key}.stl")
                mesh_info = {"voxel_mm": voxel, "sigma_mm": grey_manifest["gaussian_sigma_mm"],
                             "threshold": CIRS_VOLUME_THRESHOLD}
                bounds = mesh["bounds_xyz_mm"]
            stl = (folder / f"{key}.stl").read_bytes()
            triangles = int.from_bytes(stl[80:84], "little")
            if len(stl) != 84 + 50 * triangles:
                raise ValueError(f"{sweep} {key}: STL size check failed")
            meshes[key] = {"file": f"{public}/{key}.stl", "sha256": sha(stl), "triangles": triangles,
                           "bounds_mm": bounds, "frames_fused": len(frames), **mesh_info}
            grids.append((grey_image.GetSize(), grey_image.GetOrigin()))
            # Slice volumes, cropped to the supported region
            pose = np.asarray(frames[0].transform)
            if case["kind"] == "cirs":
                result_path = next((project / "outputs/cirs_164526_20261202/ct_check/out").rglob("validation_results.json"))
                local_to_ct = json.loads(result_path.read_text("utf-8"))["scans"][f"final_{key}"]["ct_from_us"]
                ct_hu = resample_ct(case["ct"], grey_image, local_to_ct, nearest=False)
            elif "ct_from_local" in case:
                local_to_ct = json.loads(case["ct_from_local"][key].read_text("utf-8"))["ct_from_local_mm"]
                ct_hu = resample_ct(case["ct_hu"], grey_image, local_to_ct, nearest=False)
            else:
                rows = json.loads(case["alignments"].read_text("utf-8"))
                row = next(r for r in rows if r["sweep"] == sweep and r["matrix"] == key and r["series"] == "1601"
                           and float(r["lag_ms"]) == case["lag_ms"])
                rotation, translation = np.asarray(row["rotation"]), np.asarray(row["translation"])
                local_to_ct = np.eye(4)
                local_to_ct[:3, :3] = rotation @ pose[:3, :3]
                local_to_ct[:3, 3] = rotation @ pose[:3, 3] + translation
                ct_hu = resample_ct(case["ct_hu"], grey_image, local_to_ct, nearest=False)
            low, high = case["ct_window"]
            ct = np.clip((ct_hu - low) / (high - low) * 255, 0, 255).round().astype(np.uint8)
            zyx = np.argwhere(supported > 0)
            lo = np.maximum(zyx.min(0) - 2, 0)
            hi = np.minimum(zyx.max(0) + 3, supported.shape)
            crop = tuple(slice(a, b) for a, b in zip(lo, hi))
            target = root / "slices" / sweep / key
            target.mkdir(parents=True, exist_ok=True)
            spub = f"assets/{DATE}/slices/{sweep}/{key}"
            files = {"ultrasound": write_gz(target / "ultrasound.u8.gz", grey[crop], f"{spub}/ultrasound.u8.gz"),
                     "mask": write_gz(target / "mask.u8.gz", mask[crop].astype(np.uint8), f"{spub}/mask.u8.gz"),
                     "ct": write_gz(target / "ct.u8.gz", ct[crop], f"{spub}/ct.u8.gz")}
            slices.append({"sweep": sweep, "matrix": key, "kind": case["kind"], "title": case["title"],
                           "mask_label": case["text"]["mask_label"], "ct_label": case["ct_label"],
                           "shape_depth_across_along": [int(b - a) for a, b in zip(lo, hi)], "voxel_mm": voxel,
                           "crop_start_zyx": [int(v) for v in lo], "mask_voxels": int(mask[crop].sum()),
                           "ct_window_hu": case["ct_window"], "files": files})
        if grids[0] != grids[1]:
            raise ValueError(f"{sweep}: the two matrices are not on one grid")
        out_cases.append({
            "id": sweep, "kind": case["kind"], "name": case["title"], "title": case["title"],
            "subtitle": case["subtitle"], "text": case["text"],
            "source_frames": sequence.n_frames, "eligible_frames": len(frames),
            "first_eligible_index": indices[0], "last_eligible_index": indices[-1], "retained_ranges": case["frames"],
            "display_frames": FRAMES_SHOWN, "pose_lag_ms": case["lag_ms"],
            "shape_hw": [sequence.height, sequence.width], "spacing_xy_mm": list(frames[0].spacing_mm),
            "source_mhd_sha256": sv.sha256(sequence.path), "source_raw_sha256": sv.sha256(sequence.raw_path),
            "checkpoint_sha256": cortex_manifest["checkpoint_sha256"] if cortex_manifest else None,
            "meshes": meshes, "calibrations": calibrations, "frames": metadata, "probability_chunks": chunks})
        print(f"{sweep}: {len(frames)} frames, triangles " + ", ".join(f"{k} {m['triangles']}" for k, m in meshes.items()), flush=True)
    manifest = {
        "version": 3, "title": "Tracked Ultrasound Reconstruction Lab", "date": "2026-12-03", "cases": out_cases,
        "coordinate_system": ("First used end-effector frame within each recording, in millimetres. Recordings with a "
                              "pose lag use the pose at timestamp + lag. Anatomical directions are not verified."),
        "equation": "local = inverse(pose_first) * pose_i * calibration_mm * [column*sx,row*sy,0,1]",
        "model": ("2D nnU-Net (tone-curve trainer) on 1019 annotated frames from seven sweeps; held-out micro Dice "
                  "0.80-0.85. Bone predictions are model output, not human annotations."),
        "browser_preview": ("Trilinear accumulation and Gaussian-normalized compounding of 16/32/64 sampled frames on "
                            "a coarse grid; the full-resolution surfaces are separate.")}
    (assets / "datasets.json").write_text(json.dumps(manifest, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    index = {"date": DATE, "axes": {"depth": "away from the probe", "across": "across the image width",
                                    "along": "along the sweep (image-plane normal)"},
             "scope": "Rigid placement without landmarks; distances are residuals, not target errors.",
             "volumes": slices}
    (root / "slices.json").write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--site", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    build(args.project.resolve(), args.site.resolve())


if __name__ == "__main__":
    main()
