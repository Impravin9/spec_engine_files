#!/usr/bin/env python3
"""Generate a visual regression pack using the production OpenVINO keyframe path."""
from __future__ import annotations
import argparse, html, json, shutil, sys, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pipeline.docu import DocuRenderer

CASES = [
 {"id":1,"visual_type":"aircraft","text":"A passenger aircraft banks above the deep blue North Atlantic during golden-hour light.","visual_direction":"Wide cinematic view, aircraft clearly visible in the upper third, layered ocean and clouds below","location":"North Atlantic","emotion":"tense, cinematic"},
 {"id":2,"visual_type":"castle","text":"A medieval stone castle stands on a rugged mountain ridge above a mist-filled valley.","visual_direction":"Establishing shot with the complete castle silhouette, foreground rocks and atmospheric mountain layers","location":"European mountain valley","emotion":"mysterious, atmospheric"},
 {"id":3,"visual_type":"red fox","text":"A red fox walks through a snow-covered pine forest at dawn.","visual_direction":"Medium wildlife shot, full fox visible and unmistakable, detailed snowy trees in the background","location":"snow-covered pine forest","emotion":"quiet, natural"},
]

def metrics(image):
 rgb=np.asarray(image.convert("RGB"),dtype=np.uint8); std=rgb.reshape(-1,3).std(axis=0)
 return {"width":int(rgb.shape[1]),"height":int(rgb.shape[0]),"mean_rgb":[round(float(v),3) for v in rgb.reshape(-1,3).mean(axis=0)],"std_rgb":[round(float(v),3) for v in std],"mean_channel_std":round(float(std.mean()),3),"unique_rgb_values":int(np.unique(rgb.reshape(-1,3),axis=0).shape[0]),"extrema":[[int(rgb[:,:,c].min()),int(rgb[:,:,c].max())] for c in range(3)]}

def contact_sheet(entries,dest):
 cw=ch=512; label_h=92; cols=3; rows=(len(entries)+cols-1)//cols
 sheet=Image.new("RGB",(cols*cw,rows*(ch+label_h)),"#20242b"); draw=ImageDraw.Draw(sheet)
 try: font=ImageFont.truetype("arial.ttf",18)
 except OSError: font=ImageFont.load_default()
 for i,e in enumerate(entries):
  x=(i%cols)*cw; y=(i//cols)*(ch+label_h)
  sheet.paste(Image.open(e["path"]).convert("RGB").resize((cw,ch)),(x,y))
  draw.text((x+12,y+ch+8),f'{e["steps"]} steps | {e["case_id"]}: {e["visual_type"]}',fill="white",font=font)
  draw.text((x+12,y+ch+36),e["prompt_text"][:78],fill="#c8d0dc",font=font)
 sheet.save(dest,quality=92)

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument("--model",default="echarlaix/stable-diffusion-v1-5-openvino")
 ap.add_argument("--device",choices=("CPU","GPU"),default="CPU")
 ap.add_argument("--steps",default="4,8,12")
 ap.add_argument("--model-cache",default="models/huggingface")
 ap.add_argument("--output",default="visual_quality_report")
 a=ap.parse_args(); step_list=[int(v.strip()) for v in a.steps.split(",") if v.strip()]
 if not step_list or any(v<1 or v>30 for v in step_list): ap.error("--steps values must be 1..30")
 out=Path(a.output).resolve()
 if out.exists(): shutil.rmtree(out)
 out.mkdir(parents=True); entries=[]; failures=[]
 for steps in step_list:
  renderer=DocuRenderer({"shots":CASES},512,512,1,neural_images=True,neural_cache_dir=out/"cache"/f"steps_{steps}",neural_model=a.model,neural_device=a.device,neural_steps=steps,model_cache_dir=a.model_cache)
  for case in CASES:
   start=time.perf_counter()
   try:
    im=renderer._generate(case).convert("RGB")
    path=out/f"steps_{steps}_case_{case['id']}_{case['visual_type'].replace(' ','_')}.png"; im.save(path)
    m=metrics(im); entry={"steps":steps,"case_id":case["id"],"visual_type":case["visual_type"],"prompt_text":case["text"],"visual_direction":case["visual_direction"],"image":path.name,"path":path,"seconds":round(time.perf_counter()-start,2),"metrics":m}
    entries.append(entry)
    if m["mean_channel_std"]<5 or m["unique_rgb_values"]<64: failures.append(f"{path.name}: suspiciously flat output: {m}")
    print(f"[visual-test] {path.name}: {entry['seconds']}s std={m['mean_channel_std']} unique={m['unique_rgb_values']}",flush=True)
   except Exception as exc:
    failures.append(f"steps={steps}, case={case['id']}: {type(exc).__name__}: {exc}"); print(f"[visual-test] ERROR: {failures[-1]}",file=sys.stderr,flush=True)
 shutil.rmtree(out/"cache",ignore_errors=True)
 if entries: contact_sheet(entries,out/"contact_sheet.jpg")
 pub=[{k:v for k,v in e.items() if k!="path"} for e in entries]
 report={"model":a.model,"device":a.device,"requested_steps":step_list,"generated_images":len(entries),"expected_images":len(step_list)*len(CASES),"status":"FAIL" if failures or len(entries)!=len(step_list)*len(CASES) else "SANITY_PASS_REQUIRES_HUMAN_VISUAL_REVIEW","failures":failures,"images":pub,"review_note":"RGB metrics only detect obviously flat/corrupt outputs. Inspect every PNG for subject accuracy, composition, detail, anatomy, lighting and prompt responsiveness."}
 (out/"metrics.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
 cards=[]
 for e in entries: cards.append('<section><h2>'+html.escape(f'{e["steps"]} steps — {e["visual_type"]}')+'</h2><p>'+html.escape(e["prompt_text"])+'</p><img src="'+html.escape(e["image"])+'"><pre>'+html.escape(json.dumps(e["metrics"],indent=2))+'</pre></section>')
 page='<!doctype html><html><head><meta charset="utf-8"><title>Visual quality report</title><style>body{font:16px system-ui;background:#171a20;color:#eee;margin:24px}section{display:inline-block;vertical-align:top;width:min(512px,95%);margin:12px}img{width:100%;height:auto}pre{white-space:pre-wrap;color:#b9c7d8}</style></head><body><h1>OpenVINO visual quality report</h1><p>Status: '+report["status"]+'</p><p>Generated '+str(len(entries))+' of '+str(report["expected_images"])+' expected images. Metrics are not a quality score.</p>'+''.join(cards)+'</body></html>'
 (out/"report.html").write_text(page,encoding="utf-8")
 print(f"[visual-test] Contact sheet: {out/'contact_sheet.jpg'}"); print(f"[visual-test] Status: {report['status']}")
 return 1 if report["status"]=="FAIL" else 0

if __name__=="__main__": raise SystemExit(main())
