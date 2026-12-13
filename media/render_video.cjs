// 自制视频：用本机 Chrome 逐帧渲染 media/video/index.html，再用 ffmpeg 合成 MP4。
// 用法：NODE_PATH=$(npm root -g) node media/render_video.cjs [fps]
const { chromium } = require("playwright");
const { execSync } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
(async () => {
  const fps = +(process.argv[2] || 30);
  const srcDir = process.argv[3] || "video";
  const outName = process.argv[4] || "handbook.mp4";
  const root = path.resolve(__dirname, "..");
  const frames = fs.mkdtempSync(path.join(os.tmpdir(), "rehab-frames-"));
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  await page.goto("file://" + path.join(__dirname, srcDir, "index.html"));
  const dur = await page.evaluate(() => window.DURATION);
  const n = Math.round(dur * fps);
  const t0 = Date.now();
  for (let i = 0; i < n; i++) {
    await page.evaluate((t) => window.render(t), i / fps);
    await page.screenshot({ path: path.join(frames, String(i).padStart(5, "0") + ".png"), clip: { x: 0, y: 0, width: 1280, height: 720 } });
  }
  await browser.close();
  fs.mkdirSync(path.join(root, "assets"), { recursive: true });
  const out = path.join(root, "assets", outName);
  execSync(`ffmpeg -y -loglevel error -framerate ${fps} -i "${frames}/%05d.png" -c:v libx264 -pix_fmt yuv420p -crf 25 -preset slow -tune animation -g ${fps} -keyint_min ${fps} -movflags +faststart "${out}"`);
  fs.rmSync(frames, { recursive: true, force: true });
  const kb = Math.round(fs.statSync(out).size / 1024);
  console.log(JSON.stringify({ frames: n, seconds: dur, fps, size_kb: kb, render_seconds: Math.round((Date.now() - t0) / 1000), errors }));
})();
