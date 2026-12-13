// 用本机 Google Chrome 无头渲染并截图，用于自检。
// 用法：NODE_PATH=$(npm root -g) node research/shot.cjs <url> <out.png> [width] [height] [fullPage=0|1] [waitMs] [clipY] [clipH]
const { chromium } = require("playwright");
(async () => {
  const [url, out, w = "1440", h = "900", full = "0", wait = "600", clipY, clipH] = process.argv.slice(2);
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  const page = await browser.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: 1 });
  const errors = [];
  page.on("pageerror", (err) => errors.push("pageerror: " + err.message));
  page.on("console", (msg) => { if (msg.type() === "error") errors.push("console: " + msg.text()); });
  await page.goto(url, { waitUntil: "networkidle" });
  await page.waitForTimeout(+wait);
  const opts = { path: out, fullPage: full === "1" };
  if (clipY !== undefined) opts.clip = { x: 0, y: +clipY, width: +w, height: +clipH };
  await page.screenshot(opts);
  const metrics = await page.evaluate(() => ({
    scrollHeight: document.documentElement.scrollHeight,
    overflowX: document.documentElement.scrollWidth > window.innerWidth,
  }));
  console.log(out.split("/").pop(), JSON.stringify({ metrics, errors }));
  await browser.close();
})();
