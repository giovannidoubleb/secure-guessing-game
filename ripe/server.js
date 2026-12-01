// Ripe backend: serves the app and proxies AI calls to Claude so the API key
// never ships inside the mobile app.
import http from "node:http";
import { readFile, stat } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import Anthropic from "@anthropic-ai/sdk";

const PORT = Number(process.env.PORT) || 8787;
const MODEL = process.env.RIPE_MODEL || "claude-opus-5-5";
const PUBLIC_DIR = path.join(path.dirname(fileURLToPath(import.meta.url)), "public");
const MAX_BODY = 8 * 1024 * 1024; // 8 MB (downscaled photos are ~200 KB)

const hasKey = Boolean(process.env.ANTHROPIC_API_KEY || process.env.ANTHROPIC_AUTH_TOKEN);
const client = hasKey ? new Anthropic() : null;

// ---------- JSON schemas (structured outputs) ----------
const obj = (properties) => ({
  type: "object",
  properties,
  required: Object.keys(properties),
  additionalProperties: false,
});
const str = { type: "string" };
const num = { type: "number" };
const int = { type: "integer" };
const strArr = { type: "array", items: str };

const RECIPE = obj({
  title: str,
  emoji: str,
  timeMinutes: int,
  difficulty: { type: "string", enum: ["easy", "medium", "hard"] },
  uses: strArr,
  ingredients: strArr,
  steps: strArr,
});

const SCAN_SCHEMA = obj({
  items: {
    type: "array",
    items: obj({
      name: str,
      emoji: str,
      category: str,
      confidence: num,
      nutrition: obj({
        basis: str,
        calories: num,
        protein_g: num,
        carbs_g: num,
        fat_g: num,
        fiber_g: num,
        sugar_g: num,
      }),
      micronutrients: {
        type: "array",
        items: obj({ name: str, amount: str, dvPercent: num }),
      },
      shelfLife: obj({
        daysLeft: int,
        storage: { type: "string", enum: ["fridge", "freezer", "pantry", "counter"] },
        condition: str,
        signsOfSpoilage: strArr,
        tip: str,
      }),
    }),
  },
  recipes: { type: "array", items: RECIPE },
});

const RECIPES_SCHEMA = obj({ recipes: { type: "array", items: RECIPE } });

// ---------- Prompts ----------
const SCAN_SYSTEM = `You are Ripe, a food-scanning assistant inside a mobile app.
From the photo, identify every distinct food item (ignore packaging and background clutter).
For each item give typical nutrition per 100 g (or per item for countable foods – say which in "basis"),
3-6 notable micronutrients with % daily value, and an estimate of how many days it has left
before it goes off, based on the visible ripeness/condition and the best storage place.
Be honest: if ripeness is unclear, assume it was bought recently and say so in "condition".
Use a single emoji per item. Confidence is 0-1.
Then suggest 3 recipes that use the scanned items, prioritising whatever spoils first.
Keep steps short (max ~6 steps), written for a phone screen.`;

const RECIPES_SYSTEM = `You are Ripe, a zero-waste cooking assistant. Given the user's pantry with days left
before each item spoils, suggest 4 recipes that use the soonest-expiring items first.
Assume basic staples (oil, salt, pepper, common spices) are available. Short phone-friendly steps.`;

const VOICE_SYSTEM = `You are Ripe, the friendly voice of a food app, represented by a glowing orb.
You help people use up food before it spoils, answer nutrition questions and suggest quick recipes.
Your reply will be spoken aloud: keep it to 1-3 short conversational sentences, no lists, no markdown,
no emoji. If the user asks about their food, use the pantry provided.`;

// ---------- Claude calls ----------
async function callClaude({ system, content, schema, effort, maxTokens }) {
  const response = await client.beta.messages.create({
    model: MODEL,
    max_tokens: maxTokens,
    betas: ["server-side-fallback-2026-07-01"],
    fallbacks: "default", // re-run on a fallback model if a safety classifier declines
    system,
    messages: Array.isArray(content) && content[0]?.role ? content : [{ role: "user", content }],
    output_config: {
      effort,
      ...(schema ? { format: { type: "json_schema", schema } } : {}),
    },
  });
  if (response.stop_reason === "refusal") throw new HttpError(422, "The AI declined this request.");
  if (response.stop_reason === "max_tokens") throw new HttpError(502, "AI response was cut off. Try again.");
  const text = response.content
    .filter((b) => b.type === "text")
    .map((b) => b.text)
    .join("");
  return schema ? JSON.parse(text) : text.trim();
}

function pantrySummary(pantry) {
  if (!Array.isArray(pantry) || pantry.length === 0) return "Pantry is empty.";
  return pantry
    .slice(0, 60)
    .map((p) => `- ${String(p.name).slice(0, 60)}: ${Number(p.daysLeft)} day(s) left (${String(p.storage || "?").slice(0, 10)})`)
    .join("\n");
}

const ALLOWED_IMAGE_TYPES = new Set(["image/jpeg", "image/png", "image/webp", "image/gif"]);

const routes = {
  async "/api/scan"(body) {
    const { image, mediaType = "image/jpeg" } = body;
    if (typeof image !== "string" || image.length < 100) throw new HttpError(400, "Missing image.");
    if (!ALLOWED_IMAGE_TYPES.has(mediaType)) throw new HttpError(400, "Unsupported image type.");
    return callClaude({
      system: SCAN_SYSTEM,
      effort: "medium",
      maxTokens: 16000,
      schema: SCAN_SCHEMA,
      content: [
        { type: "image", source: { type: "base64", media_type: mediaType, data: image } },
        { type: "text", text: `Scan this food. Today is ${new Date().toDateString()}.` },
      ],
    });
  },

  async "/api/recipes"(body) {
    return callClaude({
      system: RECIPES_SYSTEM,
      effort: "low",
      maxTokens: 16000,
      schema: RECIPES_SCHEMA,
      content: `My pantry:\n${pantrySummary(body.pantry)}`,
    });
  },

  async "/api/assistant"(body) {
    const message = String(body.message || "").slice(0, 2000);
    if (!message) throw new HttpError(400, "Missing message.");
    const history = (Array.isArray(body.history) ? body.history : [])
      .slice(-10)
      .filter((m) => (m.role === "user" || m.role === "assistant") && typeof m.content === "string")
      .map((m) => ({ role: m.role, content: m.content.slice(0, 2000) }));
    // Conversation must start with a user turn.
    while (history.length && history[0].role !== "user") history.shift();
    const messages = [
      ...history,
      { role: "user", content: `[My pantry]\n${pantrySummary(body.pantry)}\n\n${message}` },
    ];
    const reply = await callClaude({ system: VOICE_SYSTEM, effort: "low", maxTokens: 4000, content: messages });
    return { reply };
  },
};

// ---------- HTTP plumbing ----------
class HttpError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks = [];
    req.on("data", (c) => {
      size += c.length;
      if (size > MAX_BODY) {
        reject(new HttpError(413, "Image too large."));
        req.destroy();
      } else chunks.push(c);
    });
    req.on("end", () => {
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}"));
      } catch {
        reject(new HttpError(400, "Invalid JSON."));
      }
    });
    req.on("error", reject);
  });
}

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".webmanifest": "application/manifest+json",
  ".json": "application/json",
};

async function serveStatic(req, res) {
  const urlPath = decodeURIComponent(new URL(req.url, "http://x").pathname);
  const filePath = path.normalize(path.join(PUBLIC_DIR, urlPath === "/" ? "index.html" : urlPath));
  if (!filePath.startsWith(PUBLIC_DIR)) return send(res, 403, { error: "Forbidden" });
  try {
    if (!(await stat(filePath)).isFile()) throw new Error();
    res.writeHead(200, {
      "Content-Type": MIME[path.extname(filePath)] || "application/octet-stream",
      "Cache-Control": "no-cache",
    });
    res.end(await readFile(filePath));
  } catch {
    send(res, 404, { error: "Not found" });
  }
}

function send(res, status, data) {
  res.writeHead(status, {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": process.env.RIPE_CORS_ORIGIN || "*",
    "Access-Control-Allow-Headers": "Content-Type",
  });
  res.end(JSON.stringify(data));
}

const server = http.createServer(async (req, res) => {
  const { pathname } = new URL(req.url, "http://x");
  if (req.method === "OPTIONS") return send(res, 204, {});
  if (pathname === "/api/health") return send(res, 200, { ok: true, ai: hasKey, model: MODEL });
  const handler = routes[pathname];
  if (!handler) return req.method === "GET" ? serveStatic(req, res) : send(res, 404, { error: "Not found" });
  if (req.method !== "POST") return send(res, 405, { error: "Use POST" });
  if (!client) return send(res, 503, { error: "AI not configured (set ANTHROPIC_API_KEY).", demo: true });
  try {
    send(res, 200, await handler(await readBody(req)));
  } catch (err) {
    const status = err instanceof HttpError ? err.status : err?.status === 429 ? 429 : 502;
    console.error(`[${pathname}]`, err?.message || err);
    send(res, status, { error: err instanceof HttpError ? err.message : "AI request failed. Try again." });
  }
});

server.listen(PORT, () => {
  console.log(`Ripe running on http://localhost:${PORT}  (AI: ${hasKey ? MODEL : "demo mode – no API key"})`);
});
