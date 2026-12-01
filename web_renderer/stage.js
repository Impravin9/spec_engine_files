(()=>{"use strict";
const canvas=document.getElementById("stage"),ctx=canvas.getContext("2d",{alpha:false});
let shots=[],W=1280,H=720,FPS=24,production="";
const clamp=v=>Math.max(0,Math.min(1,v)),ease=t=>{t=clamp(t);return t*t*(3-2*t)};
const hash=s=>{let h=2166136261;for(let i=0;i<String(s).length;i++){h^=String(s).charCodeAt(i);h=Math.imul(h,16777619)}return h>>>0};
const rng=(seed,n)=>((Math.imul(seed^(n*0x9e3779b9),1664525)+1013904223)>>>0)/4294967296;
const palettes={
 fear:["#101b32","#263d54","#a34f4a"],joy:["#376b75","#e7b66d","#e8dfbf"],sadness:["#101d36","#455d78","#9baac0"],
 anger:["#211522","#67343a","#dc684c"],curiosity:["#142c3a","#397b78","#e0b77a"],determined:["#17263b","#52616d","#d39a61"]
};
const actorColors=["#b96f4d","#d39a6d","#7f9caa","#c7b28b","#a8a0bd","#78916f","#bd8d76"];
const hairColors=["#201a1a","#4b3024","#9a7446","#252b32","#b7a17c"];
function gradient(y0,y1,a,b){let g=ctx.createLinearGradient(0,y0,0,y1);g.addColorStop(0,a);g.addColorStop(1,b);return g}
function ellipse(x,y,rx,ry,fill){ctx.fillStyle=fill;ctx.beginPath();ctx.ellipse(x,y,rx,ry,0,0,Math.PI*2);ctx.fill()}
function round(x,y,w,h,r,fill,stroke){ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fillStyle=fill;ctx.fill();if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=2;ctx.stroke()}}
function wrap(text,max,font){ctx.font=font;let rows=[],line="";for(const word of String(text||"").split(/\s+/)){const next=line?line+" "+word:word;if(ctx.measureText(next).width>max&&line){rows.push(line);line=word}else line=next}if(line)rows.push(line);return rows}
function textBlock(text,x,y,max,font,color,align="center",limit=2){ctx.font=font;ctx.fillStyle=color;ctx.textAlign=align;ctx.textBaseline="middle";wrap(text,max,font).slice(0,limit).forEach((v,i)=>ctx.fillText(v,x,y+i*H*.043,max))}
function sky(s,t,seed){const p=palettes[s.emotion]||palettes.determined;let top=s.time_of_day==="night"?"#071020":s.time_of_day==="dawn"?"#5a4260":s.time_of_day==="dusk"?"#342746":p[0],bottom=s.time_of_day==="night"?"#172e48":s.time_of_day==="dawn"?"#d58b70":s.time_of_day==="dusk"?"#c07858":p[1];ctx.fillStyle=gradient(0,H,top,bottom);ctx.fillRect(0,0,W,H);
const sunX=W*(.72+.025*Math.sin(t*.12+seed%9)),sunY=H*(s.time_of_day==="night"?.23:.3);let glow=ctx.createRadialGradient(sunX,sunY,2,sunX,sunY,H*.42);glow.addColorStop(0,"rgba(255,218,160,.35)");glow.addColorStop(1,"rgba(255,218,160,0)");ctx.fillStyle=glow;ctx.fillRect(0,0,W,H);
if(s.time_of_day!=="night")ellipse(sunX,sunY,H*.045,H*.045,"#ffe2b4");else ellipse(sunX,sunY,H*.035,H*.035,"#dce8f4");
}
function mountains(seed,t){for(let layer=0;layer<3;layer++){ctx.beginPath();ctx.moveTo(0,H);for(let px=0;px<=W;px+=8){let q=px/W,y=H*(.57+layer*.12)-H*(.1-layer*.012)*(Math.sin(q*(5+layer*2)+seed*.001+t*.018)*.55+Math.sin(q*(13+layer)+seed*.002)*.22);ctx.lineTo(px,y)}ctx.lineTo(W,H);ctx.closePath();ctx.fillStyle=["#405064","#293d50","#172b3d"][layer];ctx.fill()}}
function forest(seed,t){mountains(seed,t);for(let i=0;i<22;i++){let px=(i*173+seed%131)%W,base=H*(.69+(i%4)*.055),r=H*(.07+(i%5)*.012);ctx.fillStyle=i%2?"#173b35":"#21483b";ctx.beginPath();ctx.moveTo(px,base-r*2);ctx.lineTo(px-r*.85,base+r);ctx.lineTo(px+r*.85,base+r);ctx.closePath();ctx.fill();round(px-r*.09,base-r*.05,r*.18,r*.7,4,"#493b32")}}
function village(seed,t){mountains(seed,t);for(let i=0;i<8;i++){let px=i*W/7+((seed%37)-18),bw=W*.075,bh=H*(.12+(i%3)*.025),by=H*.77-bh;round(px,by,bw,bh,3,i%2?"#a77b58":"#80604d");ctx.fillStyle="#493b38";ctx.beginPath();ctx.moveTo(px-W*.009,by);ctx.lineTo(px+bw/2,by-bh*.48);ctx.lineTo(px+bw+W*.009,by);ctx.closePath();ctx.fill();round(px+bw*.42,by+bh*.52,bw*.17,bh*.48,3,"#342b2b");round(px+bw*.12,by+bh*.2,bw*.2,bh*.19,2,"#d7b78a")}}
function water(seed,t){mountains(seed,t);ctx.fillStyle=gradient(H*.57,H,"#486b7d","#122d43");ctx.fillRect(0,H*.57,W,H*.43);for(let i=0;i<32;i++){let px=(i*137+seed%101)%W,py=H*(.57+(i*29%37)/100),ww=W*(.015+(i%4)*.009);ctx.strokeStyle="rgba(224,224,207,"+(.12+(i%4)*.035)+")";ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(px,py);ctx.lineTo(px+ww,py+Math.sin(t+i)*2);ctx.stroke()}}
function interior(seed,t){ctx.fillStyle=gradient(0,H,"#182638","#70513e");ctx.fillRect(0,0,W,H);round(W*.1,H*.1,W*.8,H*.72,8,"#3a3432","#8b6d51");round(W*.17,H*.17,W*.24,H*.48,4,"#263d50","#b08c68");round(W*.59,H*.17,W*.23,H*.48,4,"#273849","#a88664");ctx.fillStyle="#d6a56e";ctx.fillRect(W*.18,H*.18,W*.22,H*.02);ctx.fillRect(W*.6,H*.18,W*.21,H*.02);round(W*.08,H*.77,W*.84,H*.09,8,"#382a27")}
function battlefield(seed,t){mountains(seed,t);ctx.fillStyle="#3e4038";ctx.fillRect(0,H*.77,W,H*.23);for(let i=0;i<9;i++){let px=(i*211+seed%79)%W;ellipse(px,H*(.79+(i%3)*.04),W*.055,H*.018,"#252c2b")}for(let i=0;i<7;i++){let px=(i*191+seed%97)%W;ctx.strokeStyle="rgba(65,67,65,.8)";ctx.lineWidth=4;ctx.beginPath();ctx.moveTo(px,H*.78);ctx.lineTo(px+W*.035,H*.7);ctx.lineTo(px+W*.07,H*.78);ctx.stroke()}}
function background(s,t,seed){sky(s,t,seed);const loc=String(s.location||s.environment||"landscape").toLowerCase();if(loc.includes("forest")||loc.includes("wood")||loc.includes("jungle"))forest(seed,t);else if(loc.includes("village")||loc.includes("town"))village(seed,t);else if(loc.includes("water")||loc.includes("sea")||loc.includes("river")||loc.includes("ship"))water(seed,t);else if(loc.includes("interior")||loc.includes("room")||loc.includes("house")||loc.includes("castle"))interior(seed,t);else if(loc.includes("battle"))battlefield(seed,t);else mountains(seed,t);
const emo=palettes[s.emotion]||palettes.determined;let vign=ctx.createRadialGradient(W/2,H*.48,H*.18,W/2,H*.48,H*.78);vign.addColorStop(0,"rgba(0,0,0,0)");vign.addColorStop(1,"rgba(0,0,0,.42)");ctx.fillStyle=vign;ctx.fillRect(0,0,W,H);return emo[2]}
function character(name,productionId){const seed=hash(productionId+"|"+name);return {seed,skin:actorColors[seed%actorColors.length],hair:hairColors[(seed>>>4)%hairColors.length],coat:actorColors[(seed>>>8)%actorColors.length],accent:actorColors[(seed>>>13)%actorColors.length],height:.88+rng(seed,1)*.2,build:.88+rng(seed,2)*.25,hairStyle:seed%4,beard:(seed>>>5)%3,accessory:(seed>>>7)%4}}
function drawHat(id,hy,head){const c=id.hatColor||id.coat,k=id.hat;ctx.fillStyle=c;
if(k===1){ctx.beginPath();ctx.ellipse(0,hy-head*.36,head*.52,head*.2,0,Math.PI,Math.PI*2);ctx.fill();round(-head*.2,hy-head*.4,head*.75,head*.07,3,c)}
else if(k===2){round(-head*.3,hy-head*.98,head*.6,head*.6,3,c);round(-head*.52,hy-head*.4,head*1.04,head*.08,3,c)}
else if(k===3){ellipse(0,hy-head*.4,head*.8,head*.11,c);round(-head*.36,hy-head*.74,head*.72,head*.36,6,c);round(-head*.36,hy-head*.48,head*.72,head*.07,2,id.accent)}
else if(k===4){ctx.beginPath();ctx.arc(0,hy-head*.22,head*.52,Math.PI,Math.PI*2);ctx.fill();round(-head*.52,hy-head*.24,head*1.04,head*.1,3,id.accent);round(-head*.55,hy-head*.2,head*.12,head*.42,4,c);round(head*.43,hy-head*.2,head*.12,head*.42,4,c)}
else if(k===5){ctx.beginPath();ctx.ellipse(0,hy-head*.2,head*.56,head*.5,0,Math.PI,Math.PI*2);ctx.fill();round(-head*.56,hy-head*.22,head*.18,head*.5,5,c)}}
function drawRobe(id,torsoY,body,head,ground){ctx.fillStyle=id.coat;ctx.beginPath();ctx.moveTo(-head*.52,torsoY+body*.6);ctx.lineTo(head*.52,torsoY+body*.6);ctx.lineTo(head*.82,ground);ctx.lineTo(-head*.82,ground);ctx.closePath();ctx.fill();ctx.fillStyle=id.accent;ctx.fillRect(-head*.82,ground-head*.07,head*1.64,head*.07)}
function drawPerson(name,index,count,s,t,accent,frameSeed){const id=Object.assign(character(name||"Protagonist",production),s.cast_style&&s.cast_style[name||"Protagonist"]),seed=id.seed;const action=String(s.action||"observe").toLowerCase(),walk=action==="walk"||action==="run",speed=action==="run"?2.4:1.25,phase=t*speed*5+index*2.7;
let cx=W*(.5+(index-(count-1)/2)*.19)+ (walk?Math.sin(phase*.4)*W*.025:0),ground=H*(.83-index*.012),scale=(s.shot_type==="close"?.9:s.shot_type==="wide"?.72:.82)*id.height;
let bob=walk?Math.abs(Math.sin(phase))*H*.012:Math.sin(t*1.8+index)*H*.004,head=H*.066*scale,body=H*.19*scale*id.build,hy=ground-body-head*.82-bob;
ellipse(cx,ground+3,head*1.35,head*.24,"rgba(0,0,0,.35)");
ctx.save();ctx.translate(cx,0);
if(action==="fall"){ctx.translate(0,-H*.11*ease(t/Math.max(.3,(s.duration||2))));ctx.rotate(.55*ease(t/Math.max(.3,(s.duration||2))))}
if(action==="run"||action==="walk")ctx.translate(Math.sin(phase*.4)*W*.015,0);
const torsoY=ground-body*.88-bob;round(-head*.52,torsoY,head*1.04,body*.83,head*.22,id.coat);
ctx.fillStyle=id.accent;ctx.fillRect(-head*.5,torsoY+body*.55,head,head*.035);
ellipse(0,hy,head*.47,head*.57,id.skin);
ctx.fillStyle=id.hair;ctx.beginPath();if(id.hairStyle===0){ctx.arc(0,hy-head*.08,head*.49,Math.PI,Math.PI*2);ctx.fill()}else if(id.hairStyle===1){ctx.ellipse(0,hy-head*.28,head*.5,head*.22,0,Math.PI,Math.PI*2);ctx.fill();round(-head*.49,hy-head*.26,head*.18,head*.48,head*.08,id.hair)}else{ellipse(0,hy-head*.35,head*.48,head*.2,id.hair);round(-head*.48,hy-head*.25,head*.96,head*.12,4,id.hair)}
if(id.beard===1){ctx.fillStyle=id.hair;ctx.beginPath();ctx.moveTo(-head*.28,hy+head*.12);ctx.quadraticCurveTo(0,hy+head*.67,head*.28,hy+head*.12);ctx.quadraticCurveTo(0,hy+head*.36,-head*.28,hy+head*.12);ctx.fill()}
const eyeY=hy-head*.02;ellipse(-head*.16,eyeY,head*.035,head*.045,"#171a20");ellipse(head*.16,eyeY,head*.035,head*.045,"#171a20");
ctx.strokeStyle="#442e2b";ctx.lineWidth=Math.max(1,head*.025);ctx.beginPath();ctx.arc(0,hy+head*.18,head*.13,action==="speak"?.05:Math.PI*.12,action==="speak"?Math.PI-.05:Math.PI*.88);ctx.stroke();
if(id.accessory===1){round(-head*.52,hy-head*.25,head*1.04,head*.11,4,"#40372f")}else if(id.accessory===2){round(-head*.5,hy-head*.12,head,head*.13,3,id.accent)}if(id.hat)drawHat(id,hy,head);
let swing=walk?Math.sin(phase)*head*.85:action==="speak"?Math.sin(t*5)*head*.35:action==="react"||action==="discover"?Math.sin(t*3)*head*.7:action==="fall"?head*.1:Math.sin(t*1.3)*head*.08;
ctx.strokeStyle=id.coat;ctx.lineWidth=head*.22;ctx.lineCap="round";ctx.beginPath();ctx.moveTo(-head*.42,torsoY+body*.14);ctx.lineTo(-head*.8+swing,torsoY+body*.68);ctx.moveTo(head*.42,torsoY+body*.14);ctx.lineTo(head*.8-swing,torsoY+body*.68);ctx.stroke();
ctx.lineWidth=head*.25;ctx.beginPath();ctx.moveTo(-head*.2,ground-body*.2);ctx.lineTo(-head*.24+swing,ground);ctx.moveTo(head*.2,ground-body*.2);ctx.lineTo(head*.24-swing,ground);ctx.stroke();if(id.robe)drawRobe(id,torsoY,body,head,ground);
if(action==="speak"||action==="react"||action==="discover"){ctx.strokeStyle=id.skin;ctx.lineWidth=head*.12;ctx.beginPath();ctx.moveTo(head*.48,torsoY+body*.25);ctx.lineTo(head*.85,torsoY+body*.05+Math.sin(t*4)*head*.15);ctx.stroke()}
ctx.restore()}

function panel(x,y,w,h,fill="rgba(8,16,27,.88)",stroke="rgba(255,255,255,.42)"){round(x,y,w,h,18,fill,stroke)}
function drawNarrativeLayout(s,t,accent){
const layout=String(s.layout||"hero"),cx=W*.5,top=H*.19;
if(layout==="hero"||layout==="title"||layout==="map")return;
ctx.save();
if(layout==="chart"){
panel(W*.12,H*.2,W*.76,H*.48);
textBlock(s.chart?.title||"THE TREND",cx,H*.25,W*.6,"bold "+Math.round(H*.035)+"px Arial","#fff","center",1);
const vals=(s.chart?.values||[]).slice(0,7),data=vals.length?vals:[2,3,4,5,7];
const max=Math.max(1,...data),left=W*.22,right=W*.78,base=H*.59,step=(right-left)/Math.max(1,data.length-1);
ctx.strokeStyle="rgba(255,255,255,.28)";ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(left,H*.34);ctx.lineTo(left,base);ctx.lineTo(right,base);ctx.stroke();
ctx.beginPath();data.forEach((v,i)=>{const x=left+i*step,y=base-(v/max)*H*.25*ease(t/Math.max(.5,s.duration||3));i?ctx.lineTo(x,y):ctx.moveTo(x,y)});ctx.strokeStyle=accent;ctx.lineWidth=7;ctx.lineJoin="round";ctx.stroke();
data.forEach((v,i)=>{const x=left+i*step,y=base-(v/max)*H*.25*ease(t/Math.max(.5,s.duration||3));ellipse(x,y,8,8,"#fff")});
}else if(layout==="timeline"){
panel(W*.1,H*.25,W*.8,H*.34);
ctx.strokeStyle=accent;ctx.lineWidth=6;ctx.beginPath();ctx.moveTo(W*.2,H*.44);ctx.lineTo(W*.8,H*.44);ctx.stroke();
const labels=(s.years||[]).length?s.years:["BEGINNING","TURNING POINT","AFTERMATH"];
labels.slice(0,5).forEach((v,i)=>{const x=W*(.2+i*(.6/Math.max(1,labels.length-1)));ellipse(x,H*.44,10,10,"#fff");textBlock(String(v),x,H*.36,W*.15,"bold "+Math.round(H*.025)+"px Arial","#fff","center",1)});
}else if(layout==="split"){
panel(W*.08,H*.22,W*.39,H*.43,"rgba(25,48,65,.92)");
panel(W*.53,H*.22,W*.39,H*.43,"rgba(75,43,42,.92)");
textBlock(s.left?.label||"BEFORE",W*.275,H*.29,W*.3,"bold "+Math.round(H*.03)+"px Arial","#fff","center",2);
textBlock(s.right?.label||"AFTER",W*.725,H*.29,W*.3,"bold "+Math.round(H*.03)+"px Arial","#fff","center",2);
ctx.fillStyle=accent;ctx.fillRect(W*.475,H*.3,W*.05,H*.3);
textBlock("VS",cx,H*.45,W*.08,"bold "+Math.round(H*.035)+"px Arial","#fff","center",1);
}else if(layout==="doc"){
panel(W*.18,H*.17,W*.64,H*.52,"rgba(232,222,194,.97)","rgba(60,48,36,.8)");
ctx.fillStyle="#39352e";ctx.textAlign="left";ctx.font="bold "+Math.round(H*.035)+"px Georgia";ctx.fillText("SOURCE / EVIDENCE",W*.23,H*.25);
ctx.strokeStyle="rgba(50,45,37,.45)";ctx.lineWidth=3;
for(let i=0;i<5;i++){ctx.beginPath();ctx.moveTo(W*.24,H*(.32+i*.055));ctx.lineTo(W*(.68-(i%2)*.08),H*(.32+i*.055));ctx.stroke()}
round(W*.22,H*.57,W*.56,H*.07,6,"rgba(184,58,53,.22)","rgba(184,58,53,.8)");
textBlock(s.doc?.hl||s.text||"KEY EVIDENCE",cx,H*.605,W*.5,"bold "+Math.round(H*.025)+"px Georgia","#332b24","center",1);
}else if(layout==="flow"){
panel(W*.08,H*.25,W*.84,H*.36);
const nodes=(s.nodes||[]).slice(0,4);const labels=nodes.length?nodes:["CAUSE","PROCESS","EFFECT"];
const gap=W*.76/labels.length;
labels.forEach((v,i)=>{const x=W*.12+i*gap;round(x,H*.36,gap*.82,H*.13,12,"rgba(56,105,115,.95)",accent);textBlock(String(v),x+gap*.41,H*.425,gap*.7,"bold "+Math.round(H*.022)+"px Arial","#fff","center",2);if(i<labels.length-1){ctx.strokeStyle=accent;ctx.lineWidth=5;ctx.beginPath();ctx.moveTo(x+gap*.84,H*.425);ctx.lineTo(x+gap*.96,H*.425);ctx.stroke();ctx.beginPath();ctx.moveTo(x+gap*.92,H*.405);ctx.lineTo(x+gap*.97,H*.425);ctx.lineTo(x+gap*.92,H*.445);ctx.stroke()}});
}else if(layout==="quote"){
panel(W*.14,H*.25,W*.72,H*.32,"rgba(10,17,28,.88)",accent);
textBlock("“",W*.22,H*.34,W*.1,"bold "+Math.round(H*.13)+"px Georgia",accent,"center",1);
textBlock(s.quote?.quote||s.text||"",cx,H*.43,W*.58,"bold "+Math.round(H*.035)+"px Georgia","#fff","center",3);
}else if(layout==="stat"){
panel(W*.27,H*.24,W*.46,H*.34);
const m=String(s.stat?.value??(String(s.text||"").match(/\d[\d,.]*/)||["—"])[0]);
textBlock(m,W*.5,H*.39,W*.38,"bold "+Math.round(H*.12)+"px Arial",accent,"center",1);
textBlock(s.stat?.label||s.text||"KEY FIGURE",W*.5,H*.51,W*.38,"600 "+Math.round(H*.025)+"px Arial","#fff","center",2);
}
ctx.restore();
}

function draw(f){const s=shots.find(v=>f>=v.frame_start&&f<v.frame_start+v.frames)||shots.at(-1);if(!s)return;const j=f-s.frame_start,t=j/FPS,p=s.frames<=1?1:j/(s.frames-1),seed=hash(production+"|"+String(s.id||s.scene_index||0));ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,W,H);
const accent=background(s,t,seed),cam=s.camera||{},zoom=cam.zoom||[1,1],z=zoom[0]+(zoom[1]-zoom[0])*ease(p),pan=cam.pan||[0,0];ctx.save();ctx.translate(W/2,H/2);ctx.scale(z,z);ctx.translate(-W/2+pan[0]*W,-H/2+pan[1]*H);
const names=(s.characters||[]).filter(Boolean),cast=names.length?names:[s.subject||"Protagonist"];cast.slice(0,3).forEach((name,i)=>drawPerson(name,i,Math.min(3,cast.length),s,t,accent,seed));
ctx.restore();
drawNarrativeLayout(s,t,accent);
if(s.role==="title"||s.layout==="title"){round(W*.12,H*.28,W*.76,H*.35,24,"rgba(7,12,24,.72)","rgba(255,255,255,.25)");textBlock(s.text,W/2,H*.42,W*.66,"bold "+Math.round(H*.065)+"px Georgia","#fff","center",3)}
else{const tag=s.tag||s.location||"";if(tag){round(W*.055,H*.105,W*.28,H*.052,12,"rgba(7,12,24,.55)",accent);textBlock(String(tag).toUpperCase(),W*.075,H*.131,W*.24,"600 "+Math.round(H*.024)+"px Arial","#fff","left",1)}
if(s.text){round(W*.08,H*.79,W*.84,H*.105,16,"rgba(4,8,18,.78)","rgba(255,255,255,.13)");textBlock(s.text,W/2,H*.825,W*.76,"600 "+Math.round(H*.031)+"px Arial","#fff","center",2)}}
const fade=Math.min(1,j/Math.max(1,FPS*.3),(s.frames-1-j)/Math.max(1,FPS*.22));ctx.fillStyle="rgba(0,0,0,"+(1-clamp(fade))+")";ctx.fillRect(0,0,W,H);
}
window.initializeStage=(data,w,h,fps,productionId)=>{shots=data;W=w;H=h;FPS=fps;production=String(productionId||"script");canvas.width=w;canvas.height=h;draw(0)};
window.setFrame=f=>{draw(f);return f};
})();