import {test,expect} from '@playwright/test';
import {readFile} from 'node:fs/promises';
const datasets=JSON.parse(await readFile(new URL('../dist/assets/datasets.json',import.meta.url),'utf8'));
async function ready(page){await page.goto('./');await expect(page.locator('body')).toHaveAttribute('data-ready','true',{timeout:90000});await expect(page.locator('#viewer-loading')).toBeHidden();}

test('each showcase recording loads its surfaces, frames and own description',async({page})=>{
 const errors=[];page.on('pageerror',e=>errors.push(e.message));await ready(page);
 await expect(page.locator('[data-case]')).toHaveCount(datasets.cases.length);
 for(const c of datasets.cases){
  await page.locator(`[data-case="${c.id}"]`).click();
  await expect(page.locator('#triangle-count')).toHaveText(c.meshes.matrix_1.triangles.toLocaleString('en-US'),{timeout:90000});
  await expect(page.locator('#viewer-title')).toHaveText(c.text.viewer_title);
  await expect(page.locator('#surface-caption')).toHaveText(c.text.surface_caption);
  await expect(page.locator('#source-note')).toHaveText(c.text.source_note);
  await expect(page.locator('#original-frame')).toHaveText(String(c.frames[31].index).padStart(6,'0'));
  await expect(page.locator('#settings-context')).toHaveText(c.title);
  await expect(page.locator('#reconstruct')).toBeEnabled({timeout:90000});
  await page.screenshot({path:`.artifacts/showcase-${c.id}.png`,fullPage:false});
 }
 expect(errors).toEqual([]);
});

test('the recording list fits a phone screen',async({page})=>{
 await page.setViewportSize({width:375,height:812});await ready(page);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth)).toBe(true);
});
