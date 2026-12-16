import { chromium } from 'playwright';
import assert from 'node:assert/strict';
const browser = await chromium.launch({headless:true});
for(const [name,viewport] of [['desktop',{width:1440,height:900}],['mobile',{width:390,height:844}]]){
  const context=await browser.newContext({viewport,permissions:['clipboard-read','clipboard-write']});
  const page=await context.newPage(),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  const res=await page.goto('http://127.0.0.1:8080/student-ai/rtx4070.html');
  assert.equal(res.status(),200);
  assert.match(await page.title(),/RTX 4070 Super/);
  assert.equal(await page.locator('[data-step]').count(),14);
  assert.equal(await page.locator('.copy').count(),15);
  assert.match(await page.locator('#step-6 pre').textContent(),/ollama pull mimo-v2.6:9b/);
  for(let i=0;i<15;i++){
    const button=page.locator('.copy').nth(i);
    const expected=await button.locator('xpath=ancestor::*[contains(concat(" ",normalize-space(@class)," ")," terminal ")][1]').locator('pre code').textContent();
    await button.click();
    assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),expected);
  }
  await page.locator('[data-step]').first().check();
  assert.match(await page.locator('#progress').textContent(),/^1 of 14/);
  await page.reload();
  assert.equal(await page.locator('[data-step]').first().isChecked(),true);
  page.once('dialog',d=>d.accept());
  await page.locator('#reset').click();
  assert.match(await page.locator('#progress').textContent(),/^0 of 14/);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  assert.deepEqual(errors,[]);
  await page.screenshot({path:'test-results/rtx-'+name+'.png'});
  await context.close();
  console.log('PASS '+name+': commands, clipboard, progress, responsive layout');
}
await browser.close();
