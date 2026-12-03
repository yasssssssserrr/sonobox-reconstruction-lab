# Tracked Ultrasound Reconstruction Lab

**Live demo: <https://yasssssssserrr.github.io/sonobox-reconstruction-lab/>**

An interactive website for exploring 3D reconstructions of robot-tracked 2D ultrasound. Scrub through
the original frames, see each image plane placed in 3D by the robot pose, compare two probe
calibrations, rebuild a surface in the browser, and inspect the volumes against CT in Slicer-style
slice views. The reconstructions come from the research code in the
3dVolumeRec repository (private for now).

## The three recordings

| Recording | What it shows | Check against CT |
| --- | --- | --- |
| **CIRS phantom** (164526) | Tube and sphere targets of a commercial ultrasound phantom, 462 frames with yaw and forward and return passes | Held-out tube 0.20 mm RMS from its CT centerline with Matrix 1, 1.02 mm with Matrix 2 (leave-one-tube-out rigid fit) |
| **Small forearm phantom** (192447) | Radius and ulna surfaces predicted by a 2D nnU-Net in every frame, 320 frames | 97 % of bone voxels within 2 mm of the CT bone, none beyond 5 mm (sweep never annotated) |
| **Large forearm phantom** (155423) | 19 fast line scans of an arm standing in water, imaged from the side, 1,259 frames | 87 % of bone voxels within 2 mm of the CT bone, 0.5 % beyond 5 mm (never used in training) |

CT placement uses rigid fits without landmarks, so the distances describe local agreement, not
absolute target error. Bone masks are model output, not human annotations.

## What you can do

- **Explore the sequence:** 64 original frames per recording with their timestamps and source indices;
  the image plane moves through the 3D scene as you scrub or play.
- **Compare calibrations:** Matrix 1, Matrix 2 or both surfaces in one shared coordinate frame.
- **Reconstruct in the browser:** a web worker splats every pixel of 16–64 frames into a voxel grid,
  applies normalized Gaussian compounding and extracts a marching-cubes surface.
- **Slice views:** red, yellow and green planes through the reconstructed volume with the tube or
  bone mask, on the ultrasound or on the CT placed by its rigid fit.
- **Download** the full-resolution STL surfaces, or open your own STL locally (nothing is uploaded).

## How the data was made

`tools/build_showcase_assets.py` packages finished research outputs:

- **Frames:** lossless PNGs of the raw frames.
- **Per-pixel targets:** the forearm frames carry the nnU-Net bone-cortex probability. The CIRS frames
  carry a dark-lumen map from an intensity threshold, since that phantom has no bone.
- **Surfaces:** marching cubes on the full-resolution volumes. These are 0.25 mm for CIRS with a pose
  lag of −125 ms, 0.3 mm for the small phantom, and 0.35 mm with −100 ms lag and 1.5 mm sweep blur
  for the large phantom.
- **Slice volumes:** cropped uint8 ultrasound, mask and CT.

`dist/assets/datasets.json` records the source hashes, frame indices, poses, calibrations and file
hashes. Coordinates are millimetres in the first used tool frame of each recording:

```
p_local = inverse(pose_first) * pose_i * calibration_mm * [column*sx, row*sy, 0, 1]
```

## Run locally

Node.js 24 or newer:

```sh
npm ci
npm run build      # vendors the pinned Three.js modules into dist/vendor
npm start          # http://127.0.0.1:4317
npm test           # data integrity: hashes, probabilities, STLs, calibrations, slice volumes
npm run test:browser   # Playwright, with the server running
```

GitHub Actions (`.github/workflows/pages.yml`) builds, verifies and deploys `dist/` to GitHub Pages
on every push to `main`.

Built with Three.js 0.180.0 (MIT, shipped as `dist/vendor/THREE-LICENSE.txt`). The interaction was
inspired by the [RecON demo](http://apps.myluo.cn/RecON); its code, branding and data are not used.
Research demonstration only, not for clinical use.
