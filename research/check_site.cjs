// 第三、五轮的检查：手机宽度溢出、减弱动效、播放器步骤延迟、基础无障碍。
// 用法：NODE_PATH=$(npm root -g) node research/check_site.cjs <baseUrl> <out.json>
const { chromium } = require("playwright"); const fs = require("fs");
const PAGES = ["index.html", "workflows.html", "trials.html", "strategy.html", "risks.html", "performance.html", "design.html"];
(async () => {
  const base = process.argv[2], out = { mobile: {}, reduced: {}, a11y: {}, player_ms: null };
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  // 手机宽度
  const m = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  for (const p of PAGES) {
    const page = await m.newPage(); const errs = [];
    page.on("pageerror", e => errs.push(e.message));
    await page.goto(base + p, { waitUntil: "networkidle" });
    out.mobile[p] = await page.evaluate((errs) => ({
      overflow_x: document.documentElement.scrollWidth > window.innerWidth,
      wide: [...document.querySelectorAll("body *")].filter(el => el.getBoundingClientRect().right > window.innerWidth + 1 && getComputedStyle(el).position !== "fixed").slice(0, 4).map(el => el.tagName + "." + (el.className || "").toString().split(" ")[0]),
      small_targets: [...document.querySelectorAll("a, button")].filter(el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && (r.height < 44 || r.width < 44) && getComputedStyle(el).display !== "inline"; }).length,
      errors: errs }), errs);
    await page.close();
  }
  await m.close();
  // 减弱动效
  const r = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" });
  for (const p of ["index.html"]) {
    const page = await r.newPage(); await page.goto(base + p, { waitUntil: "networkidle" });
    await page.click('[data-path="return"]'); await page.waitForTimeout(120);
    out.reduced[p] = await page.evaluate(() => ({
      logs_visible: [...document.querySelectorAll(".player__log li")].every(li => li.dataset.on === "1"),
      video_has_controls: !!document.querySelector("[data-scrub] video[controls]"),
      scrub_is_plain: document.querySelector("[data-scrub]").classList.contains("scrub--plain"),
      hero_anim_ms: getComputedStyle(document.querySelector(".hero-illo .draw")).animationDuration }));
    await page.close();
  }
  await r.close();
  // 播放器延迟与无障碍
  const d = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  for (const p of PAGES) {
    const page = await d.newPage(); await page.goto(base + p, { waitUntil: "networkidle" });
    if (p === "index.html") {
      await page.click('[data-path="timeout"]');
      out.player_ms = await page.evaluate(() => new Promise(res => { const t0 = performance.now(); document.querySelector('[data-act="next"]').click(); requestAnimationFrame(() => requestAnimationFrame(() => res(Math.round(performance.now() - t0)))); }));
    }
    out.a11y[p] = await page.evaluate(() => ({
      h1: document.querySelectorAll("h1").length,
      heading_skips: [...document.querySelectorAll("h1,h2,h3,h4")].map(h => +h.tagName[1]).filter((l, i, a) => i && l - a[i - 1] > 1).length,
      img_no_alt: [...document.querySelectorAll("img")].filter(i => !i.alt).length,
      button_no_name: [...document.querySelectorAll("button")].filter(b => !(b.textContent.trim() || b.getAttribute("aria-label"))).length,
      main_landmark: !!document.querySelector("main#main"), nav_landmark: !!document.querySelector("nav[aria-label]"),
      skip_link: !!document.querySelector("a.skip[href='#main']"),
      lang: document.documentElement.lang,
      inline_links_target: document.querySelectorAll('a[target="_blank"]:not([rel~="noopener"])').length }));
    await page.close();
  }
  await d.close(); await browser.close();
  fs.writeFileSync(process.argv[3], JSON.stringify(out, null, 2));
  console.log(JSON.stringify(out, null, 1).slice(0, 3800));
})();
