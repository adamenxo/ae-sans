// Render character-set grids for AE Sans.
// usage: node specimen.js <config.json>
// config: {out, width, fonts:[{family,url}], sections:[{title, family, weight, style, opsz, cps:[...] , cell}] , title}
const fs = require('fs');
const { chromium } = require('playwright');

const cfg = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');

const faces = cfg.fonts
  .map((f) => `@font-face{font-family:'${f.family}';src:url('${f.url}');font-weight:100 1000;font-style:${f.style || 'normal'}}`)
  .join('\n');

const sections = cfg.sections
  .map((s) => {
    const cell = s.cell || 64;
    const cells = s.cps
      .map((cp) => {
        const ch = String.fromCodePoint(cp);
        const isMark = /\p{M}/u.test(ch);
        const glyph = isMark ? '◌' + ch : ch;
        return `<div class="c" style="width:${cell}px;height:${cell * 1.25}px"><span class="g" style="font-size:${cell * 0.62}px">${esc(glyph)}</span><span class="u">${cp.toString(16).toUpperCase().padStart(4, '0')}</span></div>`;
      })
      .join('');
    return `<h2>${esc(s.title)} <small>${s.cps.length} characters</small></h2>
<div class="grid" style="font-family:'${s.family}';font-weight:${s.weight || 400};font-style:${s.style || 'normal'};font-variation-settings:'opsz' ${s.opsz || 14}">${cells}</div>`;
  })
  .join('\n');

const html = `<!doctype html><html><head><meta charset="utf-8"><style>
${faces}
body{margin:32px;background:#fff;color:#111;font-family:system-ui,sans-serif;width:${cfg.width - 64}px}
h1{font:600 28px system-ui;margin:0 0 4px}
.sub{color:#666;font-size:15px;margin-bottom:18px}
h2{font:600 19px system-ui;margin:26px 0 10px;padding-top:10px;border-top:1px solid #ddd}
h2 small{font-weight:400;color:#888;font-size:14px}
.grid{display:flex;flex-wrap:wrap;gap:0}
.c{box-sizing:border-box;border:1px solid #eee;margin:0 -1px -1px 0;display:flex;flex-direction:column;align-items:center;justify-content:center;position:relative}
.g{line-height:1}
.u{position:absolute;bottom:2px;font:9px ui-monospace,monospace;color:#aaa}
</style></head><body>
<h1>${esc(cfg.title || '')}</h1><div class="sub">${esc(cfg.subtitle || '')}</div>
${sections}
</body></html>`;

(async () => {
  const htmlPath = cfg.out.replace(/\.png$/, '.html');
  fs.writeFileSync(htmlPath, html);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: cfg.width, height: 800 }, deviceScaleFactor: cfg.scale || 1 });
  await p.goto('file://' + htmlPath);
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(500);
  await p.screenshot({ path: cfg.out, fullPage: true });
  await b.close();
})();
