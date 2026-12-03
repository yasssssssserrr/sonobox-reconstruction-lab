import assert from 'node:assert/strict';
import {readFile,readdir,stat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {multiply4,transformPoint,splatPixel,gaussianInPlace} from '../dist/reconstruction-core.js';
const site=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..'),dist=path.join(site,'dist');
const hash=b=>createHash('sha256').update(b).digest('hex');
const manifest=JSON.parse(await readFile(path.join(dist,'assets/datasets.json'),'utf8'));
// Three showcase recordings: CIRS phantom, small and large forearm phantom (tools/build_showcase_assets.py).
assert.equal(manifest.version,3);
assert.deepEqual(manifest.cases.map(c=>c.id),['164526','192447','155423']);
assert.deepEqual(manifest.cases.map(c=>c.kind),['cirs','forearm','forearm']);
assert.doesNotMatch(JSON.stringify(manifest),/(?:[A-Z]:[\\/]|glpat-|ghp_|gho_)/);
const prefix='assets/20261203/';
let images=0,stls=0;
for(const c of manifest.cases){
 for(const key of ['target','viewer_title','mask_label','surface_caption','source_note','result','button'])assert.ok(c.text[key],`${c.id}: missing text.${key}`);
 assert.equal(c.eligible_frames,c.retained_ranges.reduce((n,[a,b])=>n+b-a+1,0));
 assert.equal(c.first_eligible_index,c.retained_ranges[0][0]);assert.equal(c.last_eligible_index,c.retained_ranges.at(-1)[1]);
 assert.equal(c.checkpoint_sha256===null,c.kind==='cirs');
 assert.equal(c.frames.length,64);assert.equal(new Set(c.frames.map(f=>f.index)).size,64);
 assert.equal(c.frames[0].index,c.first_eligible_index);assert.equal(c.frames.at(-1).index,c.last_eligible_index);
 assert.ok(c.frames.every(f=>c.retained_ranges.some(([a,b])=>f.index>=a&&f.index<=b)),'a displayed frame lies outside the used range');
 const all=Buffer.alloc(64*512*254*4);
 for(const chunk of c.probability_chunks){assert.ok(chunk.file.startsWith(prefix));const bytes=await readFile(path.join(dist,chunk.file));assert.equal(hash(bytes),chunk.sha256);const raw=gunzipSync(bytes);assert.equal(raw.byteLength,chunk.uncompressed_bytes);assert.equal(hash(raw),chunk.uncompressed_sha256);raw.copy(all,chunk.start*512*254*4);}
 for(let i=0;i<64;i++){
  const f=c.frames[i],png=await readFile(path.join(dist,f.image));assert.ok(f.image.startsWith(prefix));assert.equal(hash(png),f.png_sha256);assert.equal(png.readUInt32BE(16),254);assert.equal(png.readUInt32BE(20),512);
  const p=all.subarray(i*512*254*4,(i+1)*512*254*4);assert.equal(hash(p),f.probability_bytes_sha256);
  let positive=0;for(let q=0;q<p.length;q+=4){const v=p.readFloatLE(q);assert.ok(Number.isFinite(v)&&v>=0&&v<=1);if(v>.5)positive++;}
  assert.equal(positive,f.target_pixels_at_0_5);images++;
 }
 for(const key of ['matrix_1','matrix_2']){
  const info=c.meshes[key],bytes=await readFile(path.join(dist,info.file));assert.ok(info.file.startsWith(prefix));assert.equal(info.frames_fused,c.eligible_frames);assert.equal(hash(bytes),info.sha256);assert.equal(bytes.readUInt32LE(80),info.triangles);assert.equal(bytes.length,84+50*info.triangles);assert.ok(info.triangles>1000);
  const mm=c.calibrations[key].matrix_mm,metres=c.calibrations[key].supplied_matrix_metres;
  for(let row=0;row<4;row++)for(let col=0;col<4;col++)assert.ok(Math.abs(mm[row][col]-metres[row][col]*(row<3&&col===3?1000:1))<1e-9);
  const first=multiply4(c.frames[0].pose_local_from_tool_mm.flat(),mm.flat()),origin=transformPoint(first,0,0);
  for(let a=0;a<3;a++)assert.ok(Math.abs(origin[a]-mm[a][3])<1e-6);
  stls++;
 }
}
const n=6,sum=new Float32Array(n**3),weights=new Float32Array(n**3);splatPixel(sum,weights,n,1.25,2.5,1.75,.8);
const total=a=>Array.from(a).reduce((a,b)=>a+b,0);
assert.ok(Math.abs(total(weights)-1)<1e-7);assert.ok(Math.abs(total(sum)-.8)<1e-7);
assert.equal(weights[1+n*(2+n*1)],.09375);assert.equal(weights[2+n*(3+n*2)],.09375);
const impulse=new Float32Array(11**3);impulse[5+11*(5+11*5)]=1;gaussianInPlace(impulse,11,.7);assert.ok(Math.abs(total(impulse)-1)<1e-6);
assert.equal(impulse[4+11*(5+11*5)],impulse[6+11*(5+11*5)]);assert.ok(impulse[5+11*(5+11*5)]>impulse[4+11*(5+11*5)]);
// Slice views: six cropped volumes (three recordings x two matrices) of ultrasound, mask and CT.
const slices=JSON.parse(await readFile(path.join(dist,'assets/20261203/slices.json'),'utf8'));
assert.equal(slices.volumes.length,6);
assert.deepEqual([...new Set(slices.volumes.map(v=>v.sweep))],manifest.cases.map(c=>c.id));
let sliceFiles=0;
for(const v of slices.volumes){
 const voxels=v.shape_depth_across_along.reduce((a,b)=>a*b,1);
 assert.deepEqual(Object.keys(v.files).sort(),['ct','mask','ultrasound']);
 for(const [name,info] of Object.entries(v.files)){
  assert.ok(info.file.startsWith(`${prefix}slices/${v.sweep}/${v.matrix}/`));
  const bytes=await readFile(path.join(dist,info.file));assert.equal(hash(bytes),info.sha256);
  const raw=gunzipSync(bytes);assert.equal(raw.length,voxels);assert.equal(hash(raw),info.uncompressed_sha256);
  if(name==='mask'){let ones=0;for(let i=0;i<raw.length;i++){assert.ok(raw[i]<=1);ones+=raw[i];}assert.equal(ones,v.mask_voxels);assert.ok(ones>0);}
  sliceFiles++;
 }
}
async function walk(dir){for(const entry of await readdir(dir,{withFileTypes:true})){const p=path.join(dir,entry.name);if(entry.isDirectory())await walk(p);else assert.ok((await stat(p)).size<25*1024**2,`Asset exceeds hosting limit: ${p}`);}}
await walk(dist);
for(const name of ['index.html','app.js','reconstruction-worker.js','vendor/three.module.js','vendor/three.core.js','vendor/addons/objects/MarchingCubes.js','slice-viewer.js','slice-viewer.css'])await stat(path.join(dist,name));
console.log(JSON.stringify({status:'passed',recordings:manifest.cases.length,png_hashes_checked:images,float32_probability_arrays_checked:images,stl_hashes_and_triangle_counts_checked:stls,calibration_units_and_first_frame_transforms_checked:true,trilinear_support_mass_conserved:true,gaussian_mass_and_symmetry_checked:true,slice_view_files_checked:sliceFiles,all_assets_below_25_MiB:true},null,2));
