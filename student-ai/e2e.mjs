import { chromium } from 'playwright';
import assert from 'node:assert/strict';
const browser = await chromium.launch({headless:true});
const base = process.env.SITE_URL || 'http://127.0.0.1:8080/student-ai/';
for (const [name, viewport, dark] of [
  ['desktop',{width:1440,height:960},'light'],
  ['mobile',{width:390,height:844},'dark']
]) {
  const context = await browser.newContext({viewport,colorScheme:dark,permissions:['clipboard-read','clipboard-write']});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e=>errors.push(e.message));
  await page.goto(base);
  await page.locator('#local').click();
  assert.equal(await page.locator('#local').getAttribute('aria-pressed'),'true');
  assert.ok(await page.locator('.step').count()>=12);
  const commands = await page.locator('.step pre').allTextContents();
  assert.ok(commands.some(c=>c.includes('wsl --install -d Ubuntu')));
  assert.ok(commands.some(c=>c.includes('ollama pull deepseek-r1:8b')));
  assert.ok(commands.some(c=>c.includes('python mcp_check.py')));
  await page.locator('.copy').first().click();
  await page.waitForFunction(()=>document.querySelector('.copy').textContent==='Copied');
  assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),commands[0]);
  await page.locator('.complete input').first().check();
  assert.match(await page.locator('#progress-label').textContent(),/^1 of /);
  await page.reload();
  assert.equal(await page.locator('.complete input').first().isChecked(),true);
  await page.locator('#cloud').click();
  assert.equal(await page.locator('#cloud').getAttribute('aria-pressed'),'true');
  assert.match(await page.locator('#progress-label').textContent(),/^0 of /);
  const cloud = await page.locator('.step pre').allTextContents();
  assert.ok(cloud.some(c=>c.includes('kaggle kernels push')));
  assert.ok(cloud.some(c=>c.includes('kaggle kernels output')));
  assert.ok(cloud.some(c=>c.includes("'is_private': True")));
  assert.ok(cloud.some(c=>c.includes('REMOTE_AI_MCP_SUCCESS')));
  assert.ok(!cloud.some(c=>c.includes('ollama pull')));
  await page.locator('.complete input').first().check();
  await page.locator('#local').click();
  assert.equal(await page.locator('.complete input').first().isChecked(),true);
  await page.locator('#cloud').click();
  assert.equal(await page.locator('.complete input').first().isChecked(),true);
  page.once('dialog',d=>d.accept());
  await page.locator('#reset').click();
  assert.match(await page.locator('#progress-label').textContent(),/^0 of /);
  await page.locator('#local').click();
  assert.match(await page.locator('#progress-label').textContent(),/^1 of /);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth),true);
  assert.deepEqual(errors,[]);
  await page.screenshot({path:'test-results/'+name+'.png',fullPage:false});
  await context.close();
  console.log('PASS '+name+': both routes, clipboard, persistence, reset, responsive layout, no JS errors');
}
await browser.close();
