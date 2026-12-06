#!/bin/sh
# Render a page of the built site to PDF with headless Chrome.
# Usage: scripts/build-pdf.sh supplements/one-angry-shot public/supplements/one-angry-shot/one-angry-shot.pdf
set -e
page="$1"; out="$2"; port=4329
chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
npm run build >/dev/null
npx astro preview --port "$port" >/dev/null 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null' EXIT
sleep 3
"$chrome" --headless=new --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$out" "http://localhost:$port/$page/" 2>/dev/null
echo "wrote $out"
