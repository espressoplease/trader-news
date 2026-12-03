#!/usr/bin/env node
/**
 * Queue curated Trader News articles into the live drip-feed inbox
 * (arc/news/inbox/*.json) so the running server ingests them atomically
 * without restarts or file-locking races, publishes a balanced morning
 * starter batch (`--publish-now N`), and drips the rest across the day.
 *
 * Usage:
 *   node scripts/backlog-import.mjs [--publish-now 4] [--publish] [--offline] file1.json [file2.json ...]
 */
import { mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { spawnSync } from "node:child_process";

const cliArgs = process.argv.slice(2);
let publishAll = false;
let publishNow = 0;
let offlineMode = false;
const files = [];

for (let i = 0; i < cliArgs.length; i++) {
  const arg = cliArgs[i];
  if (arg === "--publish") {
    publishAll = true;
  } else if (arg === "--offline") {
    offlineMode = true;
  } else if (arg === "--publish-now") {
    const next = Number.parseInt(cliArgs[++i] || "", 10);
    if (!Number.isFinite(next) || next < 0) {
      console.error("--publish-now expects a non-negative integer.");
      process.exit(2);
    }
    publishNow = next;
  } else if (arg.startsWith("--publish-now=")) {
    const next = Number.parseInt(arg.split("=")[1] || "", 10);
    if (!Number.isFinite(next) || next < 0) {
      console.error("--publish-now expects a non-negative integer.");
      process.exit(2);
    }
    publishNow = next;
  } else if (!arg.startsWith("--")) {
    files.push(arg);
  }
}

if (!files.length) {
  console.error(
    "Usage: node scripts/backlog-import.mjs [--publish-now N] [--publish] [--offline] file1.json [file2.json ...]",
  );
  process.exit(2);
}

const seen = new Set();
const cleanEntries = [];

for (const inputPath of files) {
  let parsed;
  try {
    parsed = JSON.parse(readFileSync(inputPath, "utf8"));
  } catch (error) {
    console.error(`Could not read article JSON (${inputPath}): ${error.message}`);
    process.exit(2);
  }
  const list = Array.isArray(parsed) ? parsed : (parsed.articles || parsed.stories || []);
  if (!Array.isArray(list)) {
    console.error(`Article JSON (${inputPath}) must be an array.`);
    process.exit(2);
  }
  for (let index = 0; index < list.length; index++) {
    const entry = list[index];
    if (!entry || typeof entry !== "object") continue;
    const title = String(entry.title || "").trim();
    const url = String(entry.url || "").trim();
    const source = String(entry.source || "").trim();
    const symbols = [
      ...new Set((Array.isArray(entry.symbols) ? entry.symbols : []).map((v) => String(v).trim().toUpperCase()).filter(Boolean)),
    ];
    const tags = [
      ...new Set((Array.isArray(entry.tags) ? entry.tags : []).map((v) => String(v).trim().toLowerCase()).filter(Boolean)),
    ];
    if (!title || !url) continue;
    let parsedUrl;
    try {
      parsedUrl = new URL(url);
    } catch {
      continue;
    }
    if (!["http:", "https:"].includes(parsedUrl.protocol)) continue;
    const key = url.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    cleanEntries.push({ title, url, source, symbols, tags });
  }
}

if (!cleanEntries.length) {
  console.log("No valid entries to import.");
  process.exit(0);
}

// Round-robin interleave by category so the queued order itself is balanced.
function entryCategory(e) {
  if (e.tags.includes("podcast")) return "podcast";
  if (e.tags.includes("technical")) return "technical";
  if (e.tags.includes("opinion")) return "opinion";
  if (e.symbols.length || e.tags.includes("company")) return "company";
  return "macro";
}

const buckets = new Map();
for (const entry of cleanEntries) {
  const cat = entryCategory(entry);
  if (!buckets.has(cat)) buckets.set(cat, []);
  buckets.get(cat).push(entry);
}
const interleaved = [];
const catOrder = ["macro", "opinion", "technical", "podcast", "company"];
const keys = [...catOrder.filter((k) => buckets.has(k)), ...[...buckets.keys()].filter((k) => !catOrder.includes(k))];
let addedInRound = true;
while (addedInRound) {
  addedInRound = false;
  for (const k of keys) {
    const q = buckets.get(k);
    if (q && q.length) {
      interleaved.push(q.shift());
      addedInRound = true;
    }
  }
}

const effectivePublishNow = publishAll ? interleaved.length : publishNow;
const root = resolve(import.meta.dirname, "..");

if (!offlineMode) {
  const inboxDir = resolve(root, "arc/news/inbox");
  mkdirSync(inboxDir, { recursive: true });
  const stamp = `${Date.now()}-${process.pid}`;
  const tmpPath = resolve(inboxDir, `.batch-${stamp}.tmp`);
  const finalPath = resolve(inboxDir, `batch-${stamp}.json`);
  const payload = {
    createdAt: new Date().toISOString(),
    publishNow: effectivePublishNow,
    articles: interleaved,
  };
  writeFileSync(tmpPath, `${JSON.stringify(payload, null, 2)}\n`, "utf8");
  renameSync(tmpPath, finalPath);
  const byCat = {};
  for (const e of interleaved) {
    const c = entryCategory(e);
    byCat[c] = (byCat[c] || 0) + 1;
  }
  const summary = Object.entries(byCat)
    .map(([k, v]) => `${k}=${v}`)
    .join(", ");
  console.log(
    `Queued ${interleaved.length} stories to live inbox (${summary}); publishNow=${effectivePublishNow}, dripRemaining=${Math.max(0, interleaved.length - effectivePublishNow)}.`,
  );
  process.exit(0);
}

// Offline fallback when server is stopped.
const arcString = (value) => JSON.stringify(value).replace(/@/g, "@@");
const arcList = (values) => (values.length ? `(list ${values.map(arcString).join(" ")})` : "nil");
const program = [
  '(load "news.arc")',
  ...(effectivePublishNow > 0 ? ["(load-news)"] : ["(ensure-newsdirs)", "(ensure-market-backlog)"]),
  '(prn (+ "stored-before=" (len market-backlog*)))',
  ...interleaved.map(
    ({ title, url, source, symbols, tags }) =>
      `(backlog-add ${arcString(title)} ${arcString(url)} ${arcString(source)} ${arcList(symbols)} ${arcList(tags)})`,
  ),
  ...(effectivePublishNow > 0 ? [`(backlog-publish-balanced ${effectivePublishNow})`] : []),
  '(prn (+ "stored-after=" (len market-backlog*)))',
  '(prn (+ "pending=" (len:backlog-pending)))',
].join("\n");

const result = spawnSync("./sharc", [], {
  cwd: root,
  input: `${program}\n`,
  encoding: "utf8",
  env: { ...process.env, MARKET_BACKLOG_IMPORT: "1" },
});

if (result.error) {
  console.error(`Could not start Sharc: ${result.error.message}`);
  process.exit(1);
}
if (result.status !== 0) {
  process.stderr.write(result.stderr || result.stdout || "Backlog import failed.\n");
  process.exit(result.status || 1);
}

const pending = result.stdout.match(/pending=(\d+)/)?.[1] || "unknown";
const before = Number(result.stdout.match(/stored-before=(\d+)/)?.[1]);
const after = Number(result.stdout.match(/stored-after=(\d+)/)?.[1]);
const added = Number.isFinite(before) && Number.isFinite(after) ? after - before : "unknown";
console.log(
  `Processed ${interleaved.length} offline candidates; added=${added}; publishNow=${effectivePublishNow}; pending=${pending}.`,
);
