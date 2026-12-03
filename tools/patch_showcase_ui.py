"""One-off: point the page at the three showcase recordings (run after build_showcase_assets.py)."""

import html
import json
import re
from pathlib import Path

DIST = Path(__file__).resolve().parents[1] / "dist"
manifest = json.loads((DIST / "assets/datasets.json").read_text("utf-8"))
cases = manifest["cases"]
first = cases[0]


def patch(name, pairs, regex=()):
    path = DIST / name
    text = path.read_text("utf-8")
    for old, new in pairs:
        if text.count(old) != 1:
            raise SystemExit(f"{name}: expected one '{old[:70]}', found {text.count(old)}")
        text = text.replace(old, new)
    for pattern, new in regex:
        text, n = re.subn(pattern, new, text, flags=re.S)
        if n != 1:
            raise SystemExit(f"{name}: pattern {pattern[:60]} matched {n} times")
    path.write_text(text, "utf-8", newline="\n")


def button(case, selected):
    preview = case["frames"][31]["image"]
    return (f'<button class="sweep-option{" selected" if selected else ""}" data-case="{case["id"]}" '
            f'aria-pressed="{str(selected).lower()}"><span class="sweep-preview"><img src="{preview}" alt="" width="254" '
            f'height="512"></span><span><strong>{html.escape(case["title"])}</strong><small>{html.escape(case["text"]["button"])}'
            f'</small></span><span class="radio-dot"></span></button>')


buttons = "\n     ".join(button(c, i == 0) for i, c in enumerate(cases))
patch("index.html", [
    ("Explore tracked ultrasound, reconstruct visible cortical echoes, compare two supplied calibrations, and inspect STL",
     "Explore tracked ultrasound reconstructions of a CIRS phantom and two forearm phantoms, compare two calibrations, and inspect STL"),
    ("slice-viewer.css?v=20261109", "slice-viewer.css?v=20261203"),
    ("app.js?v=20261108", "app.js?v=20261203"),
    ("slice-viewer.js?v=20261109", "slice-viewer.js?v=20261203"),
    ("Nine recorded sweeps of two forearm phantoms, cortex predictions from the final model fitted on 685 human masks, and two fixed calibrations.",
     "Three robot-tracked recordings: a CIRS tube phantom checked against CT, and a small and a large forearm phantom with bone surfaces from a 2D nnU-Net. Two fixed calibrations."),
    ("Updated 8 November", "Updated 3 December"),
    ("<strong>09</strong> sweeps", "<strong>03</strong> recordings"),
    ("<strong>18</strong> full-sweep surfaces", "<strong>06</strong> full-resolution surfaces"),
    ('<span id="settings-context">Sweep 192514</span>', f'<span id="settings-context">{html.escape(first["title"])}</span>'),
    ("<h2>Choose a sweep</h2>", "<h2>Choose a recording</h2>"),
    ("Cortex probability", "Target probability"),
    ("Accumulating cortex points", "Accumulating target points"),
    ('<h2 id="viewer-title">Cortical surface</h2>', f'<h2 id="viewer-title">{html.escape(first["text"]["viewer_title"])}</h2>'),
    ("A reconstruction of predicted visible cortical echoes. It represents observed surfaces, not a filled anatomical bone.",
     html.escape(first["text"]["surface_caption"])),
    ('href="assets/20261108/192514/matrix_1.stl" download="SonoBox_192514_Matrix1.stl"',
     f'href="{first["meshes"]["matrix_1"]["file"]}" download="SonoBox_{first["id"]}_matrix_1.stl"'),
    ("Original ultrasound image with optional predicted cortical echo overlay", "Original ultrasound image with an optional overlay of the reconstruction target"),
    ("Predicted cortex overlay", "Target overlay"),
    ("64 display frames · sweep 192514", f"64 display frames · {html.escape(first['title'])}"),
    ('<h2 id="slice-title">Bone mask in three planes</h2>', '<h2 id="slice-title">Masks in three planes</h2>'),
    ("The final model's bone mask (orange) on the compounded ultrasound or on the aligned CT, on the sweep's own 0.3&nbsp;mm grid.",
     "The tube or bone mask (orange) on the compounded ultrasound or on the CT placed by its rigid fit, on each recording's own grid."),
    ('<i class="legend-dot slice-orange"></i>Bone mask</span>', '<i class="legend-dot slice-orange"></i>Mask</span>'),
    ('aria-label="Bone mask opacity"', 'aria-label="Mask opacity"'),
    ("The CT is placed with the landmark-free rigid fit, so its position along the bone is known only to a few millimetres. The mask is unreviewed model output.",
     "The CT is placed with a landmark-free rigid fit (for the CIRS phantom, the tube fit), so positions along tubes and bones are known only to a few millimetres. Bone masks are model output, not annotations."),
    ("<span><i>02</i> nnU-Net cortex</span>", "<span><i>02</i> Segmentation</span>"),
    ("Final model · 685 human masks · usable frames, 8 November 2026", "nnU-Net on 1019 annotated frames · updated 3 December 2026"),
], regex=[(r'<button class="sweep-option selected" data-case="192514".*?data-case="194903".*?</button>', buttons)])
# The text of the "usable frames" note under the source image mentions the final model.
patch("index.html", [], regex=[(r"are preserved\. The overlay shows cached predictions of the final model\.",
                                 "are preserved. The overlay marks the reconstruction target in each frame.")])

patch("app.js", [
    ("3D cortical reconstruction.", "3D reconstruction."),
    ("$('source-note').textContent=state.dataset.model_training_role.startsWith('Not used')?'No human masks exist for this sweep, so the overlay is an unreviewed, unscored prediction of the final model. Only the usable frames are shown.':'Source pixels and tracking are preserved. The overlay shows cached predictions of the final model, which was fitted on this sweep’s human masks. Only the usable frames are shown.';",
     "$('source-note').textContent=state.dataset.text.source_note;"),
    ("$('viewer-title').textContent='Cortical surface';$('surface-kind').textContent='FULL SWEEP';$('surface-caption').textContent='A reconstruction of predicted visible cortical echoes. It represents observed surfaces, not a filled anatomical bone.';updateSceneLabel();updateDownload();}catch",
     "$('viewer-title').textContent=state.dataset.text.viewer_title;$('surface-kind').textContent='FULL SWEEP';$('surface-caption').textContent=state.dataset.text.surface_caption;updateSceneLabel();updateDownload();}catch"),
    ("$('surface-kind').textContent='FULL SWEEP';$('surface-caption').textContent='A reconstruction of predicted visible cortical echoes. It represents observed surfaces, not a filled anatomical bone.';updateVisibility();",
     "$('surface-kind').textContent='FULL SWEEP';$('surface-caption').textContent=state.dataset.text.surface_caption;updateVisibility();"),
    ("$('timeline-description').textContent=`64 display frames · ${state.dataset.eligible_frames} source frames · sweep ${id}`;",
     "$('timeline-description').textContent=`64 display frames · ${state.dataset.eligible_frames} source frames · ${state.dataset.title}`;"),
    ("$('settings-context').textContent=state.mode==='custom'?'Local STL':`Sweep ${state.dataset.id}`;", "$('settings-context').textContent=state.mode==='custom'?'Local STL':state.dataset.title;"),
    ("./assets/datasets.json?v=20261108", "./assets/datasets.json?v=20261203"),
    (":'0.3 mm voxels';", ":`${state.dataset.meshes[state.matrix==='both'?'matrix_1':state.matrix].voxel_mm} mm voxels`;"),
    ("overlay?'ORIGINAL + PREDICTION':'ORIGINAL B-MODE'", "overlay?`ORIGINAL + ${state.dataset.text.target.toUpperCase()}`:'ORIGINAL B-MODE'"),
], regex=[
    (r"<h3>2 · Predicted visible cortex</h3><p>.*?</p>",
     "<h3>2 · The target in each frame</h3><p>For the forearm phantoms a 2D nnU-Net (tone-curve trainer, 1019 annotated frames from seven sweeps, held-out micro Dice 0.80–0.85) predicts a bone-cortex probability for every pixel. For the CIRS phantom the target is the dark tube lumen, marked by an intensity threshold. These maps were computed offline; the page does not run the network. Points are sampled every second row and column for rendering.</p>"),
    (r"<h3>4 · Full-sweep result</h3><p>.*?</p>",
     "<h3>4 · Full-resolution result</h3><p>The bundled STLs use all ${d.eligible_frames} frames of the recording at ${d.meshes.matrix_1.voxel_mm} mm voxels. ${d.text.result} The surfaces show the probe-facing echoes or tube walls; they do not fill bone interiors and do not establish absolute calibration accuracy.</p>"),
    (r"else html=`<h2>Data with a traceable source\.</h2>.*?<code>\$\{d\.checkpoint_sha256\}</code>`;",
     "else html=`<h2>Data with a traceable source.</h2><p>${d.title}: ${d.source_frames} recorded frames, ${d.eligible_frames} used (original indices ${d.retained_ranges.map(([a,b])=>a+'–'+b).join(' and ')})${d.pose_lag_ms?`, pose lag ${d.pose_lag_ms} ms`:''}. 64 of them are available for display and browser reconstruction.</p><p>${d.text.result}</p><p>The STLs keep their physical coordinates in millimetres and are not decimated or recentred.</p><div class=\"dialog-downloads\">${['matrix_1','matrix_2'].map(key=>`<a href=\"${d.meshes[key].file}\" download=\"SonoBox_${d.id}_${key}.stl\">${matrixName(key)} STL · ${d.meshes[key].triangles.toLocaleString('en-US')} triangles</a>`).join('')}<a href=\"assets/datasets.json\" download=\"SonoBox_web_demo_manifest.json\">Source &amp; calibration manifest</a></div><h3>Scope</h3><p>Distances to CT come from rigid fits without landmarks: they describe local agreement, not absolute target error. Bone masks are model output, not human annotations.</p>${d.checkpoint_sha256?`<h3>Model checkpoint</h3><code>${d.checkpoint_sha256}</code>`:''}`;"),
])
patch("app.js", [("'192514'", "manifest.cases[0].id")])  # the case shown first

patch("slice-viewer.js", [
    ("// Slicer-style 2D views of the bone mask: three orthogonal planes on the sweep's own 0.3 mm grid.",
     "// Slicer-style 2D views of the tube or bone mask: three orthogonal planes on each recording's own grid."),
    ("./assets/20261108/slices.json?v=20261108", "./assets/20261203/slices.json?v=20261203"),
    ("${maskPixels} bone-mask pixels shown", "${maskPixels} mask pixels shown"),
    ("const mask = await fetchVolume(volume.files.mask, 'bone mask', voxels);", "const mask = await fetchVolume(volume.files.mask, volume.mask_label.toLowerCase(), voxels);"),
    ("state.background === 'ct' ? `CT ${volume.ct_series}` : 'ultrasound volume', voxels);", "state.background === 'ct' ? volume.ct_label : 'ultrasound volume', voxels);"),
    ("const phantom = volume.phantom === 'big' ? 'big phantom' : 'small phantom';", "const phantom = volume.title;"),
    ("`${state.background === 'ct' ? `CT ${volume.ct_series} after the rigid fit` : 'compounded ultrasound'} · `",
     "`${state.background === 'ct' ? `${volume.ct_label} after the rigid fit` : 'compounded ultrasound'} · `"),
    ("?.dataset.case || '192514';", "?.dataset.case || null;"),
])
print("patched index.html, app.js, slice-viewer.js")
