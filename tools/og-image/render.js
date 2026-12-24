// 링크 공유 미리보기 이미지 만들기 (2026-12-24)
// 쓰는 법 (저장소 맨 위 폴더에서):
//   1) 글꼴 받기: cd tools/og-image && npm pack @fontsource/noto-sans-kr@5.3.1 && tar xzf fontsource-noto-sans-kr-5.3.1.tgz
//      && cp package/files/noto-sans-kr-{korean,latin}-{500,700,900}-normal.woff2 . && rm -rf package *.tgz && cd ../..
//   2) node tools/og-image/render.js tools/og-image/howlsoup27.html og/howlsoup27.png
// playwright 가 필요함(npm i playwright). 글꼴 파일(*.woff2)은 커밋하지 않음.
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [src, out] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  await p.goto('file://' + path.resolve(src));
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(300);
  await p.screenshot({ path: out });
  await b.close();
})();
