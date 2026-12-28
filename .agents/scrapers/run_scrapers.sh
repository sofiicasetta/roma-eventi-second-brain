#!/bin/sh
SCRAPERS_DIR="$(cd "$(dirname "$0")" && pwd)"

if [ -x "$SCRAPERS_DIR/venv/bin/python3" ]; then
  echo "Avvio Scrapy..."
  "$SCRAPERS_DIR/venv/bin/python3" "$SCRAPERS_DIR/scrapy_events.py"
else
  echo "Scrapy non ancora installato in $SCRAPERS_DIR/venv"
fi

if command -v node >/dev/null 2>&1 && [ -d "$SCRAPERS_DIR/node_modules/puppeteer" ]; then
  echo "Avvio Puppeteer..."
  node "$SCRAPERS_DIR/puppeteer_events.mjs"
else
  echo "Puppeteer/Node.js non ancora installato in $SCRAPERS_DIR/node_modules"
fi
