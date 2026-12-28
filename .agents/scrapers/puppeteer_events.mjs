#!/usr/bin/env node
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUT_PATH = path.resolve(__dirname, "../../raw/web_puppeteer.md");
const MAX_CHARS_PER_SITE = 2800;

const TARGETS = [
  { label: "Zero.eu Roma", url: "https://zero.eu/it/roma/eventi/" },
  { label: "DICE Roma", url: "https://dice.fm/browse/rome" },
  { label: "Resident Advisor Roma", url: "https://ra.co/events/it/rome" },
  { label: "Eventbrite Roma", url: "https://www.eventbrite.it/d/italy--roma/events/" }
];

const NOISE_RE = /(cookie|informativa|privacy|termini e condizioni|acconsenti|log in|sign up|get the app|cerca eventi|autocomplete|chiedi all'ia|salva questo evento|condividi questo evento|allow all)/i;

function findHeadlessShell() {
  const base = path.join(os.homedir(), ".cache", "puppeteer", "chrome-headless-shell");
  if (!fs.existsSync(base)) return undefined;
  for (const dir of fs.readdirSync(base)) {
    const candidate = path.join(base, dir, "chrome-headless-shell-mac-arm64", "chrome-headless-shell");
    if (fs.existsSync(candidate)) return candidate;
  }
  return undefined;
}

async function main() {
  const executablePath = findHeadlessShell();
  const browser = await puppeteer.launch(
    executablePath ? { headless: "shell", executablePath } : { headless: "shell" }
  );
  const now = new Date().toISOString().slice(0, 16).replace("T", " ");
  const sections = [`# Estrazione Puppeteer — Portali Eventi Roma (${now})\n`];

  try {
    for (const target of TARGETS) {
      const page = await browser.newPage();
      await page.setUserAgent(
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
      );
      try {
        await page.goto(target.url, { waitUntil: "domcontentloaded", timeout: 25000 });
        await new Promise((r) => setTimeout(r, 3500));
        const rawText = await page.evaluate(() => {
          document
            .querySelectorAll('nav, header, footer, aside, [id*="cookie"], [class*="cookie"], [class*="consent"], [role="navigation"]')
            .forEach((el) => el.remove());
          const root = document.querySelector("main") || document.body;
          return root?.innerText || "";
        });
        const lines = [];
        const seen = new Set();
        for (const l of rawText.split("\n")) {
          const clean = l.replace(/\s+/g, " ").trim();
          if (clean.length < 4 || seen.has(clean) || NOISE_RE.test(clean)) continue;
          seen.add(clean);
          lines.push(clean);
        }
        const text = lines.join("\n").slice(0, MAX_CHARS_PER_SITE).trim() || "(nessun testo visibile)";
        sections.push(`## ${target.label}\nFonte: ${target.url}\n\n${text}\n`);
      } catch (err) {
        sections.push(`## ${target.label}\nFonte: ${target.url}\n\n(errore: ${err.message})\n`);
      } finally {
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }

  fs.writeFileSync(OUT_PATH, sections.join("\n---\n\n"), "utf8");
  console.log(`Puppeteer completato: ${TARGETS.length} portali salvati in ${path.basename(OUT_PATH)}`);
}

main();
