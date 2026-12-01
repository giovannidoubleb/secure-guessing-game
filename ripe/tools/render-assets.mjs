// Renders app icons + store screenshots + marketing images.
//   node tools/render-assets.mjs        (server.js must NOT need a key – runs in demo mode)
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import { readFile, mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const ICONS = path.join(ROOT, "public/icons");
const STORE = path.join(ROOT, "store");
const PORT = 8799;

await mkdir(STORE, { recursive: true });
const svg = await readFile(path.join(ICONS, "icon.svg"), "utf8");
const browser = await chromium.launch();

// ---------- icons ----------
async function icon(file, size, { maskable = false, bleed = false } = {}) {
  const page = await browser.newPage({ viewport: { width: size, height: size }, deviceScaleFactor: 1 });
  // App stores apply their own corner mask, so store/maskable icons are full-bleed squares.
  const inner = bleed || maskable ? svg.replace(/rx="230"/, 'rx="0"') : svg;
  const scale = maskable ? 0.8 : 1;
  await page.setContent(`<html><body style="margin:0;background:${maskable || bleed ? "#0d150f" : "transparent"};display:grid;place-items:center;width:${size}px;height:${size}px">
    <div style="width:${size * scale}px;height:${size * scale}px">${inner.replace("<svg ", `<svg width="100%" height="100%" `)}</div></body></html>`);
  await page.screenshot({ path: file, omitBackground: !(maskable || bleed) });
  await page.close();
}
await icon(path.join(ICONS, "icon-192.png"), 192);
await icon(path.join(ICONS, "icon-512.png"), 512);
await icon(path.join(ICONS, "icon-maskable-512.png"), 512, { maskable: true });
await icon(path.join(STORE, "app-icon-1024.png"), 1024, { bleed: true });
console.log("icons done");

// ---------- screenshots (demo mode) ----------
const env = { ...process.env, PORT: String(PORT) };
delete env.ANTHROPIC_API_KEY;
delete env.ANTHROPIC_AUTH_TOKEN;
const server = spawn(process.execPath, [path.join(ROOT, "server.js")], { env, stdio: "ignore" });
await new Promise((r) => setTimeout(r, 900));

const DAY = 86400000;
const now = Date.now();
const seed = [
  ["Avocado", "🥑", "counter", 1, "Fruit"], ["Strawberries", "🍓", "fridge", 2, "Fruit"],
  ["Baby spinach", "🥬", "fridge", 3, "Vegetable"], ["Bananas", "🍌", "counter", 4, "Fruit"],
  ["Greek yoghurt", "🥣", "fridge", 6, "Dairy"], ["Milk", "🥛", "fridge", 5, "Dairy"],
  ["Sourdough", "🍞", "pantry", 3, "Bakery"], ["Peas", "🫛", "freezer", 90, "Vegetable"],
  ["Tomatoes", "🍅", "counter", 5, "Vegetable"], ["Cheddar", "🧀", "fridge", 18, "Dairy"],
].map(([name, emoji, storage, daysLeft, category], i) => ({ id: "s" + i, addedAt: now, name, emoji, storage, daysLeft, category }));
const stats = { saved: 23, tossed: 2, days: [0, 1, 2, 3, 4, 5, 6].map((d) => new Date(now - d * DAY).toISOString().slice(0, 10)) };

const ctx = await browser.newContext({ viewport: { width: 430, height: 932 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
await ctx.addInitScript(([p, s]) => {
  localStorage.setItem("ripe.pantry", JSON.stringify(p));
  localStorage.setItem("ripe.stats", JSON.stringify(s));
  Math.random = (() => { let x = 0.3; return () => (x = (x * 9301 + 49297) % 233280 / 233280); })();
}, [seed, stats]);
const page = await ctx.newPage();
await page.goto(`http://localhost:${PORT}/`);
await page.evaluate(() => document.fonts.ready);
await page.addStyleTag({ content: "#aiBadge{display:none!important} .toast{display:none}" });
const shot = async (name, wait = 900) => { await page.waitForTimeout(wait); await page.screenshot({ path: path.join(STORE, `screen-${name}.png`) }); };

// 1 home – poke the orb so it's mid-squish with the "hehe" line
await page.waitForTimeout(800);
const box = await page.locator("#homeOrb").boundingBox();
await page.mouse.click(box.x + box.width / 2 + 40, box.y + box.height / 2 - 30);
await shot("1-home", 260);

// 2 scan result
await page.evaluate(() => Ripe.openResult({ items: [RipeDemo.item("avocado"), RipeDemo.item("strawberries")], recipes: RipeDemo.recipes([{ name: "Avocado" }, { name: "Strawberries" }]).recipes.slice(0, 3) }, { demo: false }));
await shot("2-scan-result", 1400);
await page.evaluate(() => document.getElementById("sheetBackdrop").click());

// 3 pantry
await page.evaluate(() => Ripe.go("pantry"));
await shot("3-pantry", 900);

// 4 recipes
await page.evaluate(() => Ripe.go("recipes"));
await page.click("#genRecipes");
await shot("4-recipes", 1800);

// 5 voice
await page.evaluate(() => Ripe.go("home"));
await page.evaluate(() => Ripe.openVoice());
await page.fill("#voiceText", "What's going off first?");
await page.press("#voiceText", "Enter");
await page.waitForTimeout(1300);
await page.evaluate(() => { document.getElementById("voiceState").textContent = "Speaking…"; });
await shot("5-voice", 300);

// 6 scan camera view (fallback, since headless has no camera)
await page.evaluate(() => { document.getElementById("voiceClose").click(); Ripe.go("scan"); });
await shot("6-scan", 900);
await ctx.close();
server.kill();
console.log("screens done");

// ---------- marketing frames (App Store 6.7": 1290x2796) ----------
const frames = [
  ["1-home", "Meet your food buddy", "Poke it. Talk to it. It keeps your food from going to waste."],
  ["2-scan-result", "Scan it. Know it.", "Nutrients, vitamins and exactly how many days it's got left."],
  ["3-pantry", "Never forget the spinach again", "Everything you own, sorted by what spoils first."],
  ["4-recipes", "Cook it before it's gone", "AI recipes built around what's about to expire."],
  ["5-voice", "Just ask", "Hands-free voice mode while you cook."],
];
const W = 1290, H = 2796;
for (const [name, title, sub] of frames) {
  const img = (await readFile(path.join(STORE, `screen-${name}.png`))).toString("base64");
  const p = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await p.setContent(`<html><head><link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@700;800&display=swap" rel="stylesheet"></head>
  <body style="margin:0;width:${W}px;height:${H}px;overflow:hidden;font-family:'Plus Jakarta Sans',system-ui,sans-serif;color:#eef6ef;
    background:radial-gradient(90% 50% at 50% 0%, rgba(185,244,92,.25), transparent 60%), radial-gradient(70% 40% at 100% 70%, rgba(155,123,255,.22), transparent 60%), #0a0f0b;">
    <div style="padding:170px 110px 0;text-align:center">
      <div style="font-size:112px;font-weight:800;letter-spacing:-0.04em;line-height:1.04">${title}</div>
      <div style="font-size:50px;font-weight:700;color:#9fb0a3;margin-top:36px;line-height:1.3">${sub}</div>
    </div>
    <div style="position:absolute;left:50%;top:720px;transform:translateX(-50%);width:1000px;height:2168px;border-radius:120px;padding:26px;background:#1b231d;
      box-shadow:0 60px 160px rgba(0,0,0,.7), inset 0 0 0 3px rgba(255,255,255,.08)">
      <img src="data:image/png;base64,${img}" style="width:100%;height:100%;object-fit:cover;object-position:top;border-radius:96px;display:block"/>
    </div></body></html>`);
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(300);
  await p.screenshot({ path: path.join(STORE, `appstore-${name}.png`) });
  await p.close();
}

// ---------- Google Play feature graphic 1024x500 ----------
{
  const p = await browser.newPage({ viewport: { width: 1024, height: 500 } });
  await p.setContent(`<html><head><link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@700;800&display=swap" rel="stylesheet"></head>
  <body style="margin:0;width:1024px;height:500px;overflow:hidden;font-family:'Plus Jakarta Sans',sans-serif;color:#eef6ef;display:flex;align-items:center;gap:56px;padding:0 70px;box-sizing:border-box;
    background:radial-gradient(60% 90% at 20% 50%, rgba(185,244,92,.28), transparent 70%), radial-gradient(50% 80% at 100% 100%, rgba(155,123,255,.25), transparent 70%), #0a0f0b">
    <div style="width:280px;height:280px;flex:none">${svg.replace("<svg ", '<svg width="100%" height="100%" ')}</div>
    <div><div style="font-size:92px;font-weight:800;letter-spacing:-0.04em;line-height:1">Ripe</div>
    <div style="font-size:38px;font-weight:700;margin-top:18px;line-height:1.2">Scan your food.<br/>Eat it before it's gone.</div>
    <div style="font-size:22px;font-weight:700;color:#b9f45c;margin-top:22px;letter-spacing:.08em">NUTRIENTS · SHELF LIFE · RECIPES · VOICE</div></div>
  </body></html>`);
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(300);
  await p.screenshot({ path: path.join(STORE, "play-feature-graphic.png") });
  await p.close();
}
await browser.close();
console.log("store assets done →", STORE);
