// 按选择器截某个元素，用于审图。用法：node shot_el.cjs <url> <selector> <out.png>
const { chromium } = require("playwright");
(async () => {
  const [url, sel, out, nth] = process.argv.slice(2);
  const b = await chromium.launch({ channel: "chrome", headless: true });
  const p = await b.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 2 });
  await p.goto(url, { waitUntil: "networkidle" });
  await p.waitForTimeout(400);
  const el = p.locator(sel).nth(+(nth || 0));
  await el.scrollIntoViewIfNeeded();
  await p.waitForTimeout(250);
  const box = await el.boundingBox();
  await p.screenshot({ path: out, clip: { x: Math.max(0, box.x - 8), y: Math.max(0, box.y - 8), width: Math.min(1440, box.width + 16), height: Math.min(1400, box.height + 16) } });
  console.log(sel, Math.round(box.width), "x", Math.round(box.height));
  await b.close();
})();
