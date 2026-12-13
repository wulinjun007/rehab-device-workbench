// 真实运行数据：用本机 Chrome 载入每个页面，记录导航计时、LCP、CLS 和每个资源的字节数。
// 用法：NODE_PATH=$(npm root -g) node research/measure.cjs <siteRoot> <out.json> [baseURL]
// 不传 baseURL 时，脚本自己起一个本地静态服务。
const { chromium } = require("playwright");
const http = require("http"), fs = require("fs"), path = require("path");
const PAGES = (process.env.MEASURE_PAGES || "index.html,workflows.html,trials.html,strategy.html,risks.html,performance.html,design.html").split(",");
const TYPES = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png", ".svg": "image/svg+xml", ".json": "application/json" };
(async () => {
  const root = path.resolve(process.argv[2]), outFile = process.argv[3];
  let base = process.argv[4], server;
  if (!base) {
    server = http.createServer((req, res) => {
      let f = path.join(root, decodeURIComponent(req.url.split("?")[0]));
      if (f.endsWith("/")) f += "index.html";
      if (f.endsWith("index.html") && !req.url.includes("index.html")) f = path.join(root, "index.html");
      fs.readFile(f, (err, data) => {
        if (err) { res.writeHead(404); res.end(); return; }
        const stat = fs.statSync(f), h = { "Content-Type": TYPES[path.extname(f)] || "application/octet-stream", "Content-Length": data.length };
        if (req.headers.range) { // 视频拖动进度条需要 Range
          const m = /bytes=(\d+)-(\d*)/.exec(req.headers.range), a = +m[1], b = m[2] ? +m[2] : data.length - 1;
          res.writeHead(206, { ...h, "Content-Range": `bytes ${a}-${b}/${data.length}`, "Accept-Ranges": "bytes", "Content-Length": b - a + 1 });
          res.end(data.subarray(a, b + 1)); return;
        }
        res.writeHead(200, { ...h, "Accept-Ranges": "bytes" }); res.end(data);
      });
    });
    await new Promise(r => server.listen(0, "127.0.0.1", r));
    base = `http://127.0.0.1:${server.address().port}/`;
  }
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  const out = { measured_at: new Date().toISOString(), base, pages: {}, conditions: { network: "1.6 Mbps 下行，150 ms 往返，每秒 150 个新连接", cpu: "4 倍降速" } };
  for (const name of PAGES) {
    if (!fs.existsSync(path.join(root, name))) continue;
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await ctx.newPage();
    const cdp = await ctx.newCDPSession(page);
    await page.addInitScript(() => {
      window.__perf = { lcp: 0, cls: 0, longtasks: [] };
      new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.lcp = e.startTime; }).observe({ type: "largest-contentful-paint", buffered: true });
      new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__perf.cls += e.value; }).observe({ type: "layout-shift", buffered: true });
      new PerformanceObserver(l => { for (const e of l.getEntries()) window.__perf.longtasks.push(Math.round(e.duration)); }).observe({ type: "longtask", buffered: true });
    });
    await cdp.send("Network.enable"); await cdp.send("Network.emulateNetworkConditions", { offline: false, latency: 150, downloadThroughput: 200 * 1024, uploadThroughput: 93 * 1024 });
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    const t0 = Date.now();
    await page.goto(base + name, { waitUntil: "load" });
    await page.waitForTimeout(2500); // 等 LCP 候选稳定
    const r = await page.evaluate(() => {
      const nav = performance.getEntriesByType("navigation")[0] || {};
      const res = performance.getEntriesByType("resource").map(x => ({ name: x.name.split("/").pop().split("?")[0], type: x.initiatorType, bytes: x.encodedBodySize, transfer: x.transferSize, ms: Math.round(x.duration) }));
      const fcp = (performance.getEntriesByName("first-contentful-paint")[0] || {}).startTime;
      return { ttfb_ms: Math.round(nav.responseStart || 0), fcp_ms: Math.round(fcp || 0), dcl_ms: Math.round(nav.domContentLoadedEventEnd || 0), load_ms: Math.round(nav.loadEventEnd || 0),
        lcp_ms: Math.round(window.__perf.lcp), cls: +window.__perf.cls.toFixed(4), longtasks: window.__perf.longtasks,
        html_bytes: nav.encodedBodySize || 0, html_transfer: nav.transferSize || 0, dom_nodes: document.querySelectorAll("*").length,
        resources: res, requests: res.length + 1, js_bytes: res.filter(x => x.type === "script").reduce((a, x) => a + x.bytes, 0),
        css_bytes: res.filter(x => x.type === "link" || x.name.endsWith(".css")).reduce((a, x) => a + x.bytes, 0) };
    });
    r.wall_ms = Date.now() - t0;
    out.pages[name] = r;
    await ctx.close();
  }
  await browser.close(); if (server) server.close();
  fs.writeFileSync(outFile, JSON.stringify(out, null, 2));
  for (const [n, r] of Object.entries(out.pages)) console.log(`${n.padEnd(16)} ttfb ${String(r.ttfb_ms).padStart(4)}  fcp ${String(r.fcp_ms).padStart(4)}  lcp ${String(r.lcp_ms).padStart(4)}  cls ${r.cls}  html ${(r.html_bytes / 1024).toFixed(0)}KB  req ${r.requests}  nodes ${r.dom_nodes}  longtasks ${JSON.stringify(r.longtasks)}`);
})();
