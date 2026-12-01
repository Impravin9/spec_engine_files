// Usage: node render.js <shotplan.json> <out.mp4> <start> <end> <w> <h> <outW> <outH> <fps> <ffmpeg>
"use strict";
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const fs = require("fs"), path = require("path"), { pathToFileURL } = require("url");

(async () => {
  const [plan, out, start, end, w, h, ow, oh, fps, ffmpeg] = process.argv.slice(2);
  const data = JSON.parse(fs.readFileSync(plan, "utf8"));
  const opts = { headless: true };
  if (process.env.CHROMIUM_PATH) opts.executablePath = process.env.CHROMIUM_PATH;
  const browser = await chromium.launch(opts);
  const page = await browser.newPage({ viewport: { width: +w, height: +h } });
  await page.goto(pathToFileURL(path.join(__dirname, "index.html")).href);

  // Load only the source plates used by this worker's frame range. The browser
  // stage caches them by the exact shot.plate path and draws them under motion,
  // labels and captions. Reading here avoids file:// origin restrictions.
  const frameStart = +start, frameEnd = +end;
  const seenPlates = new Set();
  for (const shot of data.shots) {
    if (!shot.plate || seenPlates.has(shot.plate)) continue;
    const shotEnd = Number(shot.frame_start || 0) + Number(shot.frames || 0);
    if (shotEnd <= frameStart || Number(shot.frame_start || 0) >= frameEnd) continue;
    seenPlates.add(shot.plate);

    const platePath = path.isAbsolute(shot.plate)
      ? shot.plate
      : path.resolve(process.cwd(), shot.plate);
    if (!fs.existsSync(platePath)) {
      console.warn("[browser] scene plate not found:", platePath);
      continue;
    }
    const ext = path.extname(platePath).toLowerCase();
    const mime = ({".jpg":"image/jpeg",".jpeg":"image/jpeg",".png":"image/png",".webp":"image/webp"})[ext];
    if (!mime) {
      console.warn("[browser] unsupported scene plate format:", platePath);
      continue;
    }
    const source = "data:" + mime + ";base64," + fs.readFileSync(platePath).toString("base64");
    await page.evaluate(([key, dataUrl]) => window.registerPlate(key, dataUrl), [shot.plate, source]);
  }

  await page.evaluate(([s, W, H, F, id]) => window.initializeStage(s, W, H, F, id),
    [data.shots, +w, +h, +fps, data.production_id]);
  const wm = process.env.CINEMA_WATERMARK, m = Math.round(+oh * 0.025);
  const input = ["-y", "-f", "image2pipe", "-c:v", "png", "-framerate", String(fps), "-i", "-"];
  const filt = wm
    ? ["-i", wm, "-filter_complex",
       `[0:v]scale=${ow}:${oh}:flags=lanczos[v];[1:v]scale=-1:${Math.round(+oh * 0.09)}[l];[v][l]overlay=W-w-${m}:H-h-${m}[o]`, "-map", "[o]"]
    : ["-vf", `scale=${ow}:${oh}:flags=lanczos`];
  const ff = spawn(ffmpeg, [...input, ...filt, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
    "-pix_fmt", "yuv420p", "-r", String(fps), out], { stdio: ["pipe", "ignore", "inherit"] });
  const done = new Promise((res, rej) => { ff.on("close", c => c ? rej(new Error("ffmpeg exit " + c)) : res()); ff.on("error", rej); });
  done.catch(() => {});
  for (let f = +start; f < +end; f++) {
    const b64 = await page.evaluate(i => { window.setFrame(i); return document.getElementById("stage").toDataURL("image/png").split(",")[1]; }, f);
    if (!ff.stdin.write(Buffer.from(b64, "base64"))) await new Promise(r => ff.stdin.once("drain", r));
  }
  ff.stdin.end();
  await done;
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
