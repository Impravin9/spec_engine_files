(()=>{"use strict";
// Editor-Hub-style doodle stage: deterministic, frame-index driven (no Date.now / requestAnimationFrame / Math.random).
const canvas=document.getElementById("stage"),ctx=canvas.getContext("2d",{alpha:false});
let shots=[],W=1280,H=720,FPS=30,production="";
const INK="#111",CREAM="#f6f0df";
const clamp=v=>Math.max(0,Math.min(1,v)),ease=t=>{t=clamp(t);return t*t*(3-2*t)};
const hash=s=>{let h=2166136261;for(let i=0;i<String(s).length;i++){h^=String(s).charCodeAt(i);h=Math.imul(h,16777619)}return h>>>0};
const rng=(seed,n)=>((Math.imul(seed^(n*0x9e3779b9),1664525)+1013904223)>>>0)/4294967296;
const U=()=>H/720;
const actorColors=["#b96f4d","#d39a6d","#7f9caa","#c7b28b","#a8a0bd","#78916f","#bd8d76"];
const hairColors=["#201a1a","#4b3024","#9a7446","#252b32","#b7a17c"];

// ---------- primitives (thick-outline cartoon look) ----------
function lw(v){return Math.max(1,v*U())}
function path(pts,fill,stroke=true,close=true){ctx.beginPath();pts.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));if(close)ctx.closePath();if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=INK;ctx.lineWidth=lw(4);ctx.lineJoin="round";ctx.stroke()}}
function circle(x,y,r,fill,stroke=true){ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=INK;ctx.lineWidth=lw(4);ctx.stroke()}}
function ell(x,y,rx,ry,fill,stroke=true,rot=0){ctx.beginPath();ctx.ellipse(x,y,rx,ry,rot,0,Math.PI*2);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=INK;ctx.lineWidth=lw(4);ctx.stroke()}}
function rrect(x,y,w,h,r,fill,stroke=true){ctx.beginPath();ctx.roundRect(x,y,w,h,r);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=INK;ctx.lineWidth=lw(4);ctx.stroke()}}
function line(x0,y0,x1,y1,w=4,col=INK){ctx.strokeStyle=col;ctx.lineWidth=lw(w);ctx.lineCap="round";ctx.beginPath();ctx.moveTo(x0,y0);ctx.lineTo(x1,y1);ctx.stroke()}
function limb(x0,y0,x1,y1,bend,w=5){const dx=x1-x0,dy=y1-y0,l=Math.hypot(dx,dy)||1;ctx.strokeStyle=INK;ctx.lineWidth=lw(w);ctx.lineCap="round";ctx.beginPath();ctx.moveTo(x0,y0);ctx.quadraticCurveTo((x0+x1)/2-dy/l*bend,(y0+y1)/2+dx/l*bend,x1,y1);ctx.stroke()}
function grad(y0,y1,a,b){const g=ctx.createLinearGradient(0,y0,0,y1);g.addColorStop(0,a);g.addColorStop(1,b);return g}
function glow(x,y,r,col){const g=ctx.createRadialGradient(x,y,1,x,y,r);g.addColorStop(0,col);g.addColorStop(1,"rgba(255,220,150,0)");ctx.fillStyle=g;ctx.fillRect(x-r,y-r,r*2,r*2)}
function serif(text,x,y,px,col=INK,align="left",weight="normal"){ctx.font=weight+" "+Math.round(px)+"px 'Times New Roman',Times,Georgia,serif";ctx.fillStyle=col;ctx.textAlign=align;ctx.textBaseline="middle";ctx.fillText(text,x,y)}

// ---------- mood / sky ----------
function cold(s){return ["fear","sadness","anger"].includes(s.emotion)||s.time_of_day==="night"}
function skyColors(s){if(s.time_of_day==="night")return["#1b2340","#46567a"];if(s.time_of_day==="dusk")return["#6a4a8a","#f2a05a"];if(s.time_of_day==="dawn")return["#f6c98b","#f9e7bd"];if(cold(s))return["#9aa4b0","#d3d9df"];return["#8fcdf0","#eaf5fb"]}
function sky(s,t,seed){const c=skyColors(s);ctx.fillStyle=grad(0,H*.7,c[0],c[1]);ctx.fillRect(0,0,W,H);const sx=W*(.78+.01*Math.sin(t*.3+seed%7)),sy=H*.2;
 if(s.time_of_day==="night"){circle(sx,sy,H*.05,"#f4f1d8");circle(sx-H*.015,sy-H*.01,H*.012,"#dcd8bd",false)}else if(!cold(s)){glow(sx,sy,H*.3,"rgba(255,226,150,.55)");circle(sx,sy,H*.055,"#ffd66b")}
 for(let i=0;i<3;i++){const cx=((rng(seed,i)*1.2+t*.004*(i+1))%1.2-.1)*W,cy=H*(.1+i*.09);ell(cx,cy,W*.07,H*.03,cold(s)?"#c9d0d8":"#fff");ell(cx+W*.04,cy+H*.01,W*.05,H*.025,cold(s)?"#c9d0d8":"#fff")}}
function hills(seed,cols,base,amp){cols.forEach((col,l)=>{const pts=[[0,H]];for(let x=0;x<=W;x+=W/24){pts.push([x,H*(base+l*.07)-H*amp*(Math.sin(x/W*(4+l*2)+seed*.001+l)*.5+.5)])}pts.push([W,H]);path(pts,col)})}
function tree(x,y,r,col){rrect(x-r*.12,y-r*.1,r*.24,r*.9,3,"#7a5238");circle(x,y-r*.45,r*.62,col);circle(x-r*.4,y-r*.2,r*.42,col);circle(x+r*.4,y-r*.2,r*.42,col);ctx.fillStyle="rgba(0,0,0,.12)";ctx.beginPath();ctx.arc(x+r*.2,y-r*.35,r*.35,0,Math.PI*2);ctx.fill()}
function house(x,y,w,h,col,lit){rrect(x,y-h,w,h,3,col);path([[x-w*.08,y-h],[x+w/2,y-h-h*.55],[x+w*1.08,y-h]],"#8b4a3a");line(x+w*.33,y-h,x+w*.33,y,3);line(x+w*.66,y-h,x+w*.66,y,3);line(x,y-h*.5,x+w,y-h*.5,3);rrect(x+w*.4,y-h*.45,w*.2,h*.45,3,"#5b3d2b");rrect(x+w*.08,y-h*.85,w*.18,h*.22,2,lit?"#ffd98a":"#cfe3ee");rrect(x+w*.74,y-h*.85,w*.18,h*.22,2,lit?"#ffd98a":"#cfe3ee")}
function bgForest(s,t,seed){sky(s,t,seed);hills(seed,["#7aa37a","#5f8f62"],.55,.12);ctx.fillStyle=cold(s)?"#6b7a6e":"#6aa05a";ctx.fillRect(0,H*.74,W,H*.26);line(0,H*.74,W,H*.74,4);for(let i=0;i<9;i++)tree((i*W/8+rng(seed,i)*60)%W,H*(.7+(i%3)*.06),H*(.1+rng(seed,i+9)*.04),i%2?"#3f7a45":"#4e9150")}
function bgVillage(s,t,seed){sky(s,t,seed);hills(seed,["#9fb89a"],.55,.08);ctx.fillStyle=cold(s)?"#8d8a83":"#c9b98d";ctx.fillRect(0,H*.76,W,H*.24);line(0,H*.76,W,H*.76,4);for(let i=0;i<5;i++){const w=W*.13,h=H*(.14+(i%3)*.03);house(i*W*.2+rng(seed,i)*20,H*.76,w,h,["#e8d2a8","#d9c19a","#e3c9b0"][i%3],s.time_of_day!=="day")}for(let i=0;i<24;i++)ell((i*97+seed%53)%W,H*(.8+(i%5)*.035),W*.012,H*.007,"#a39775",false)}
function bgWater(s,t,seed){sky(s,t,seed);const ice=/\bice|iceberg|glacier/i.test(s.text||"");ctx.fillStyle=grad(H*.55,H,cold(s)?"#5d7a95":"#4aa3d6",cold(s)?"#243a52":"#1f6fa8");ctx.fillRect(0,H*.55,W,H*.45);line(0,H*.55,W,H*.55,4);
 if(ice)path([[W*.1,H*.6],[W*.18,H*.42],[W*.24,H*.5],[W*.3,H*.34],[W*.4,H*.6]],"#e8f4fb");else{path([[W*.18,H*.6],[W*.2,H*.5],[W*.62,H*.5],[W*.7,H*.6]],"#33424f");rrect(W*.3,H*.4,W*.22,H*.1,3,"#e9e2d0");[0,1,2].forEach(i=>rrect(W*.33+i*W*.06,H*.28,W*.03,H*.12,3,"#c9803a"))}
 for(let i=0;i<22;i++){const x=(i*131+seed%89)%W,y=H*(.6+(i*29%38)/100);ctx.strokeStyle="rgba(255,255,255,.55)";ctx.lineWidth=lw(3);ctx.beginPath();ctx.arc(x,y+Math.sin(t*1.5+i)*2,W*.014,Math.PI,Math.PI*2);ctx.stroke()}}
function bgInterior(s,t,seed){ctx.fillStyle="#c69c6d";ctx.fillRect(0,0,W,H);for(let x=0;x<W;x+=W/16)line(x,0,x,H*.78,2,"rgba(90,55,30,.5)");ctx.fillStyle="#8a5a36";ctx.fillRect(0,H*.78,W,H*.22);line(0,H*.78,W,H*.78,4);
 rrect(W*.08,H*.12,W*.2,H*.34,4,cold(s)?"#8c9bb0":"#bfe3f5");line(W*.18,H*.12,W*.18,H*.46,4);line(W*.08,H*.29,W*.28,H*.29,4);
 rrect(W*.62,H*.14,W*.3,H*.5,4,"#7a4b2a");for(let r=0;r<3;r++){line(W*.62,H*(.14+(r+1)*.125),W*.92,H*(.14+(r+1)*.125),4);for(let k=0;k<4;k++){const bx=W*(.65+k*.065),by=H*(.14+r*.125)+H*.02;rrect(bx,by+H*.02,W*.03,H*.06,4,["#5aa86a","#c9503a","#4a7ab8","#d9a64a"][(k+r)%4])}}
 line(W*.45,0,W*.45,H*.2,3);path([[W*.42,H*.2],[W*.48,H*.2],[W*.5,H*.26],[W*.4,H*.26]],"#e0b050");glow(W*.45,H*.28,H*.3,"rgba(255,215,120,.45)")}
function bgBattle(s,t,seed){ctx.fillStyle=grad(0,H*.7,"#6b6a72","#b9b2a6");ctx.fillRect(0,0,W,H*.7);for(let i=0;i<4;i++)ell((rng(seed,i)*W+t*6)%W,H*(.18+i*.08),W*.09,H*.05,"rgba(80,80,85,.6)",false);ctx.fillStyle="#7a735f";ctx.fillRect(0,H*.7,W,H*.3);line(0,H*.7,W,H*.7,4);for(let i=0;i<8;i++){const x=(i*W/7+seed%40);line(x,H*.78,x+W*.03,H*.66,4);line(x+W*.06,H*.78,x+W*.03,H*.66,4)}for(let i=0;i<3;i++){const x=W*(.15+i*.35);line(x,H*.7,x,H*.4,5);path([[x,H*.4],[x+W*.07,H*.43],[x,H*.47]],["#a33c36","#355e9b","#a33c36"][i])}}
function bgLand(s,t,seed){sky(s,t,seed);const snow=/andes|mountain|peak|ridge|snow/i.test(s.text||"");for(let i=0;i<4;i++){const x=W*(.12+i*.26),h=H*(.28+rng(seed,i)*.14);path([[x-W*.2,H*.62],[x,H*.62-h],[x+W*.2,H*.62]],i%2?"#8a8fa6":"#7c839c");if(snow)path([[x-W*.045,H*.62-h*.78],[x,H*.62-h],[x+W*.045,H*.62-h*.78],[x+W*.015,H*.62-h*.7],[x-W*.015,H*.62-h*.82]],"#fff")}hills(seed,["#8cb870","#6fa35d"],.62,.1);for(let i=0;i<5;i++)tree((rng(seed,i+3)*W),H*(.82+(i%2)*.05),H*.06,"#4b8a4a")}
function bgDesert(s,t,seed){sky(s,t,seed);const sunX=W*.78;circle(sunX,H*.2,H*.055,"#f4c66b");path([[0,H*.68],[W*.22,H*.48],[W*.48,H*.68],[W*.72,H*.5],[W,H*.66],[W,H],[0,H]],"#d7ad70");path([[0,H*.8],[W*.35,H*.63],[W*.65,H*.78],[W,H*.62],[W,H],[0,H]],"#bd8c55");for(let i=0;i<4;i++){const x=W*(.12+i*.23),y=H*(.76+(i%2)*.06);line(x,y,x,y-H*.14,7,"#39734a");line(x,y-H*.08,x-W*.035,y-H*.12,6,"#39734a");line(x,y-H*.1,x+W*.035,y-H*.14,6,"#39734a")}}
function bgRailway(s,t,seed){sky(s,t,seed);ctx.fillStyle="#b4a58b";ctx.fillRect(0,H*.67,W,H*.33);house(W*.08,H*.68,W*.25,H*.27,"#d8c39e",true);line(0,H*.78,W,H*.78,5,"#5b5145");for(let k=0;k<3;k++){const y=H*(.82+k*.055);line(0,y,W,y,5,"#554c43");for(let x=0;x<W;x+=W*.055)line(x,y-H*.025,x+W*.018,y+H*.025,3,"#6b6256")}rrect(W*.48,H*.51,W*.37,H*.18,8,"#536b79");rrect(W*.54,H*.43,W*.2,H*.09,5,"#657f8b");for(let i=0;i<4;i++)rrect(W*(.52+i*.075),H*.55,W*.05,H*.07,3,"#cde0e7");circle(W*.56,H*.7,H*.035,"#252b32");circle(W*.77,H*.7,H*.035,"#252b32")}
function bgGraveyard(s,t,seed){sky(Object.assign({},s,{emotion:"sadness"}),t,seed);hills(seed,["#7b8878","#687866"],.68,.07);ctx.fillStyle="#66735e";ctx.fillRect(0,H*.76,W,H*.24);for(let i=0;i<9;i++){const x=W*(.06+i*.11),y=H*(.72+(i%3)*.045),w=W*.045,h=H*(.1+(i%2)*.025);rrect(x,y-h,w,h,8,"#b8b9b0");ctx.beginPath();ctx.arc(x+w/2,y-h,w/2,Math.PI,0);ctx.strokeStyle=INK;ctx.lineWidth=lw(3);ctx.stroke();line(x+w*.5,y-h*.72,x+w*.5,y-h*.25,2,"#727a78");line(x+w*.28,y-h*.55,x+w*.72,y-h*.55,2,"#727a78")}for(let i=0;i<3;i++)tree(W*(.15+i*.36),H*.78,H*.12,"#435e4c")}
function bgMountain(s,t,seed){sky(s,t,seed);for(let i=0;i<5;i++){const x=W*(.08+i*.22),h=H*(.22+rng(seed,i)*.16);path([[x-W*.16,H*.69],[x,H*.69-h],[x+W*.16,H*.69]],i%2?"#78869a":"#8795a6");path([[x-W*.045,H*.69-h*.72],[x,H*.69-h],[x+W*.045,H*.69-h*.72],[x,H*.69-h*.83]],"#f0eee6",false)}hills(seed,["#9aa86f","#718a58"],.72,.06);for(let i=0;i<5;i++)line(W*(.05+i*.2),H*(.82+i%2*.035),W*(.22+i*.16),H*(.75+i%2*.035),3,"#d0bb83")}
function background(s,t,seed){const l=String(s.visual_location||s.location||"landscape").toLowerCase();if(l.includes("battle"))bgBattle(s,t,seed);else if(l.includes("water")||l.includes("sea"))bgWater(s,t,seed);else if(l.includes("forest"))bgForest(s,t,seed);else if(l.includes("interior"))bgInterior(s,t,seed);else if(l.includes("village"))bgVillage(s,t,seed);else if(l.includes("mountain"))bgMountain(s,t,seed);else if(l.includes("desert"))bgDesert(s,t,seed);else if(l.includes("railway"))bgRailway(s,t,seed);else if(l.includes("graveyard"))bgGraveyard(s,t,seed);else bgLand(s,t,seed);
 if(s.time_of_day==="night"){ctx.fillStyle="rgba(10,20,50,.35)";ctx.fillRect(0,0,W,H)}else if(cold(s)){ctx.fillStyle="rgba(60,80,110,.18)";ctx.fillRect(0,0,W,H)}
 for(let i=0;i<7;i++){const x=(rng(seed,i+20)*W+t*10*(i%3+1))%W,y=H*(.2+rng(seed,i+30)*.5);circle(x,y,lw(2),"rgba(255,255,255,.5)",false)}}
function board(){ctx.fillStyle=CREAM;ctx.fillRect(0,0,W,H);const v=ctx.createRadialGradient(W/2,H/2,H*.4,W/2,H/2,H*.9);v.addColorStop(0,"rgba(0,0,0,0)");v.addColorStop(1,"rgba(120,100,60,.12)");ctx.fillStyle=v;ctx.fillRect(0,0,W,H)}

// ---------- icons (object / concept beats) ----------
const ICONS=[["engine",/engine|cylinder|piston|motor|combustion|explo/i],["car",/\bcar\b|automobile|vehicle|drove|drive|wheel/i],["flame",/fire|flame|burn|lamp|spark|fuel/i],["leaf",/leaf|leaves|plant|shrub|coca|tree|chew/i],["ship",/ship|boat|liner|vessel|titanic|steamer/i],["iceberg",/ice|iceberg|glacier/i],["house",/house|home|village|town|city/i],["bottle",/bottle|medicine|pharmac|drug|powder|cocaine|chemist/i],["book",/book|letter|doctor|paper|wrote|study|patent/i],["gear",/machine|gear|invent|factory|industr/i]];
function iconsFor(text){const found=[];ICONS.forEach(([k,rx])=>{const m=rx.exec(text||"");if(m)found.push([m.index,k])});found.sort((a,b)=>a[0]-b[0]);return found.map(f=>f[1])}
function drawIcon(kind,cx,cy,sz,t){ctx.save();ctx.translate(cx,cy);const k=sz;ell(0,k*.62,k*.55,k*.08,"rgba(0,0,0,.12)",false);
 if(kind==="gear"){ctx.rotate(t*.4);for(let i=0;i<8;i++){ctx.save();ctx.rotate(i*Math.PI/4);rrect(-k*.1,-k*.62,k*.2,k*.24,3,"#8f98a3");ctx.restore()}circle(0,0,k*.46,"#a9b2bd");circle(0,0,k*.18,CREAM)}
 else if(kind==="engine"){rrect(-k*.3,-k*.2,k*.6,k*.75,8,"#b8c0c9");rrect(-k*.24,k*.05+Math.sin(t*6)*k*.05,k*.48,k*.22,4,"#6f7882");line(0,k*.27,0,k*.55,6);path([[-k*.12,-k*.2],[0,-k*.55+Math.sin(t*9)*k*.03],[k*.12,-k*.2]],"#ff9b2f");path([[-k*.06,-k*.2],[0,-k*.38],[k*.06,-k*.2]],"#ffd84a",false)}
 else if(kind==="car"){rrect(-k*.6,-k*.05,k*1.2,k*.32,10,"#c9503a");path([[-k*.3,-k*.05],[-k*.18,-k*.35],[k*.25,-k*.35],[k*.4,-k*.05]],"#d86a52");circle(-k*.32,k*.3,k*.15,"#444");circle(k*.32,k*.3,k*.15,"#444");circle(-k*.32,k*.3,k*.05,"#ccc",false);circle(k*.32,k*.3,k*.05,"#ccc",false)}
 else if(kind==="flame"){path([[0,-k*.6],[k*.35,k*.05],[k*.2,k*.45],[-k*.2,k*.45],[-k*.35,k*.05]],"#ff8a2a");path([[0,-k*.2],[k*.17,k*.15],[k*.08,k*.38],[-k*.08,k*.38],[-k*.17,k*.15]],"#ffd84a",false)}
 else if(kind==="leaf"){ctx.rotate(-.5);ell(0,0,k*.28,k*.55,"#5aa85a");line(0,-k*.5,0,k*.55,4,"#2f6f35");for(let i=-2;i<=2;i++){line(0,i*k*.18,k*.18,i*k*.18-k*.1,3,"#2f6f35");line(0,i*k*.18,-k*.18,i*k*.18-k*.1,3,"#2f6f35")}}
 else if(kind==="ship"){path([[-k*.6,k*.1],[k*.6,k*.1],[k*.42,k*.4],[-k*.45,k*.4]],"#33424f");rrect(-k*.35,-k*.15,k*.7,k*.25,3,"#eee6d3");[-.2,0,.2].forEach(x=>rrect(k*x-k*.05,-k*.45,k*.1,k*.3,3,"#c9803a"));ctx.strokeStyle="#2e7fb8";ctx.lineWidth=lw(4);ctx.beginPath();ctx.arc(-k*.3,k*.48,k*.12,Math.PI,Math.PI*2);ctx.arc(k*.1,k*.48,k*.12,Math.PI,Math.PI*2);ctx.stroke()}
 else if(kind==="iceberg"){path([[-k*.6,k*.35],[-k*.3,-k*.1],[-k*.1,k*.05],[k*.12,-k*.55],[k*.35,-k*.05],[k*.6,k*.35]],"#eaf6fc");path([[-k*.6,k*.35],[k*.6,k*.35],[k*.45,k*.6],[-k*.4,k*.6]],"#8fc7e6")}
 else if(kind==="house"){house(-k*.4,k*.35,k*.8,k*.5,"#e8d2a8",true)}
 else if(kind==="bottle"){rrect(-k*.22,-k*.1,k*.44,k*.62,10,"#8fd0b0");rrect(-k*.09,-k*.45,k*.18,k*.38,4,"#8fd0b0");rrect(-k*.1,-k*.55,k*.2,k*.12,3,"#a3693d");rrect(-k*.16,k*.08,k*.32,k*.26,3,CREAM)}
 else if(kind==="book"){rrect(-k*.4,-k*.3,k*.8,k*.6,6,"#a34a3a");rrect(-k*.34,-k*.24,k*.68,k*.48,3,CREAM);line(0,-k*.24,0,k*.24,3);[-.1,0,.1].forEach(y=>{line(-k*.28,k*y,-k*.06,k*y,2);line(k*.06,k*y,k*.28,k*y,2)})}
 else{serif("?",0,0,k*1.3,INK,"center","bold")}
 ctx.restore()}

// ---------- characters ----------
function character(name,productionId){const seed=hash(productionId+"|"+name);return {seed,skin:actorColors[seed%actorColors.length],hair:hairColors[(seed>>>4)%hairColors.length],coat:actorColors[(seed>>>8)%actorColors.length],accent:actorColors[(seed>>>13)%actorColors.length],height:.88+rng(seed,1)*.2,build:.88+rng(seed,2)*.25,hairStyle:seed%4,beard:(seed>>>5)%3,accessory:(seed>>>7)%4}}
function idFor(s,name){return Object.assign(character(name||"Protagonist",production),s.cast_style&&s.cast_style[name||"Protagonist"])}
const POSES={idle:[[-14,52],[14,52]],point:[[-14,50],[64,-6]],chin:[[-14,50],[8,-26]],shrug:[[-42,8],[42,8]],cross:[[14,24],[-14,24]],scratch:[[-14,50],[16,-66]],wave:[[-14,50],[48,-58]],up:[[-36,-44],[36,-44]]};
function pickPose(s,id,i){const a=String(s.action||"observe");if(a==="walk"||a==="run")return"walk";if(a==="fall")return"up";if(a==="discover")return"point";if(a==="speak")return i%2?"wave":"point";const e=s.emotion;if(e==="curiosity")return"chin";if(e==="fear")return"shrug";if(e==="sadness"||e==="anger")return"cross";if(e==="joy")return"wave";return["idle","scratch","chin"][id.seed%3]}
function hat(id,hy,r){const c=id.hatColor||id.coat,k=id.hat|0;if(!k)return;
 if(k===1){path([[-r*1.0,hy-r*.45],[-r*.8,hy-r*.95],[r*.6,hy-r*.95],[r*1.15,hy-r*.5]],c)}
 else if(k===2){rrect(-r*.55,hy-r*2.0,r*1.1,r*1.3,4,c);rrect(-r*.95,hy-r*.78,r*1.9,r*.22,4,c)}
 else if(k===3){ell(0,hy-r*.7,r*1.5,r*.22,c);rrect(-r*.7,hy-r*1.4,r*1.4,r*.75,10,c)}
 else if(k===4){ctx.beginPath();ctx.arc(0,hy-r*.35,r*1.08,Math.PI,Math.PI*2);ctx.closePath();ctx.fillStyle=c;ctx.fill();ctx.strokeStyle=INK;ctx.lineWidth=lw(4);ctx.stroke();rrect(-r*1.12,hy-r*.4,r*.22,r*.9,6,c);rrect(r*.9,hy-r*.4,r*.22,r*.9,6,c)}
 else if(k===5){ctx.beginPath();ctx.ellipse(0,hy-r*.25,r*1.12,r*1.0,0,Math.PI,Math.PI*2);ctx.closePath();ctx.fillStyle=c;ctx.fill();ctx.strokeStyle=INK;ctx.lineWidth=lw(4);ctx.stroke();rrect(-r*1.12,hy-r*.3,r*.3,r*1.1,8,c)}}
function face(r,hy,s,t,speaking){const e=s.emotion,ey=hy-r*.05;circle(-r*.36,ey,r*.1,INK,false);circle(r*.36,ey,r*.1,INK,false);
 if((t%3.4)<.12){ctx.fillStyle="#fff";ctx.fillRect(-r*.5,ey-r*.14,r,r*.28);line(-r*.5,ey,-r*.22,ey,3);line(r*.22,ey,r*.5,ey,3)}
 const by=ey-r*.3,ang=e==="anger"?.35:e==="sadness"||e==="fear"?-.3:0,raise=e==="curiosity"?r*.1:0;line(-r*.58,by+ang*r*.3,-r*.18,by-ang*r*.3,3);line(r*.18,by-ang*r*.3-raise,r*.58,by+ang*r*.3-raise,3);
 const my=hy+r*.42;ctx.strokeStyle=INK;ctx.lineWidth=lw(3);ctx.beginPath();
 if(speaking){ctx.ellipse(0,my,r*.14,r*.06+Math.abs(Math.sin(t*9))*r*.12,0,0,Math.PI*2)}else if(e==="joy"){ctx.arc(0,my-r*.1,r*.3,.15*Math.PI,.85*Math.PI)}else if(e==="sadness"||e==="anger"){ctx.arc(0,my+r*.2,r*.25,1.15*Math.PI,1.85*Math.PI)}else if(e==="fear"){ctx.ellipse(0,my,r*.12,r*.16,0,0,Math.PI*2)}else{ctx.moveTo(-r*.2,my);ctx.lineTo(r*.2,my+(e==="curiosity"?-r*.04:0))}ctx.stroke()}
function emote(s,x,y,r,t){const e=s.emotion;if(e==="curiosity"){serif("?",x+r*1.2,y-r*1.1+Math.sin(t*3)*r*.06,r*1.5,INK,"center","bold")}else if(e==="fear"){for(let i=0;i<2;i++){const dy=((t*30+i*12)%24);ctx.fillStyle="#6cc4f2";ctx.beginPath();ctx.ellipse(x+r*(1.05+i*.25),y-r*.4+dy,r*.1,r*.17,0,0,Math.PI*2);ctx.fill();ctx.strokeStyle=INK;ctx.lineWidth=lw(2);ctx.stroke()}}else if(e==="anger"){const px=x+r*1.2,py=y-r*1.0;line(px-r*.3,py-r*.3,px+r*.3,py+r*.3,6,"#d63a2f");line(px-r*.3,py+r*.3,px+r*.3,py-r*.3,6,"#d63a2f")}else if(e==="joy"){for(let i=0;i<3;i++){const a=-.9+i*.9;line(x+Math.cos(a)*r*1.3,y-r*.2+Math.sin(a)*r*1.3,x+Math.cos(a)*r*1.7,y-r*.2+Math.sin(a)*r*1.7,3,"#e0a020")}}}
function drawFigure(id,s,cx,ground,sc,t,idx,opts={}){const u=U()*sc*(id.height||1),r=30*u,flip=opts.flip?-1:1,walk=opts.pose==="walk";
 const sw=walk?Math.sin(t*(s.action==="run"?11:6)+idx):0,bob=walk?Math.abs(sw)*3*u:Math.sin(t*1.8+idx)*1.2*u;
 const legL=70*u,torso=64*u*(id.build>1?1:.97),headY=ground-legL-torso-8*u-r-bob,shY=headY+r+8*u,hipY=shY+torso;
 ctx.save();ctx.translate(cx,0);ctx.scale(flip,1);
 ell(0,ground+2*u,r*1.3,r*.22,"rgba(0,0,0,.18)",false);
 if(opts.speed){for(let i=0;i<3;i++)line(-r*2.2-i*r*.6,ground-legL*(.2+i*.3),-r*3.4-i*r*.6,ground-legL*(.2+i*.3),3,"rgba(0,0,0,.35)")}
 const swing=sw*20*u;limb(-8*u,hipY,-14*u-swing,ground,0,5);limb(8*u,hipY,14*u+swing,ground,0,5);line(-14*u-swing,ground,-26*u-swing,ground,5);line(14*u+swing,ground,26*u+swing,ground,5);
 const dressed=opts.bare?false:(id.robe||(id.seed%5!==0)||!!(s.cast_style));
 if(dressed){const top=23*u,bot=id.robe?44*u:21*u,yb=id.robe?ground-6*u:hipY;path([[-top,shY],[top,shY],[bot,yb],[-bot,yb]],id.coat);line(-bot,yb-3*u,bot,yb-3*u,4,id.accent);ctx.strokeStyle=id.accent;ctx.lineWidth=lw(4);ctx.beginPath();ctx.moveTo(-top*.9,shY+14*u);ctx.lineTo(top*.9,shY+14*u);ctx.stroke()}else line(0,shY,0,hipY,5);
 const pose=opts.pose||pickPose(s,id,idx),tg=POSES[pose]||POSES.idle;
 [-1,1].forEach((side,k)=>{let tx=tg[k][0]*u,ty=tg[k][1]*u;if(walk){tx=(side>0?1:-1)*14*u;ty=52*u;ty+=0;tx+=sw*side*-16*u}else{tx+=Math.sin(t*2+idx+k)*3*u;ty+=Math.cos(t*2.3+idx+k)*3*u}
  const x0=side*(dressed?23:3)*u,y0=shY+6*u,x1=x0+tx,y1=y0+ty;limb(x0,y0,x1,y1,side*10*u,5);circle(x1,y1,r*.27,INK,false)});
 line(0,headY+r,0,shY,5);
 circle(0,headY,r,"#fff");
 const hs=id.hairStyle|0,hc=id.hair;ctx.fillStyle=hc;ctx.strokeStyle=INK;ctx.lineWidth=lw(4);
 if(hs===0){ctx.beginPath();ctx.arc(0,headY,r,Math.PI*1.05,Math.PI*1.95);ctx.closePath();ctx.fill();ctx.stroke()}
 else if(hs===1){ctx.beginPath();ctx.arc(0,headY,r,Math.PI*.95,Math.PI*1.95);ctx.quadraticCurveTo(r*.5,headY-r*.3,-r*.9,headY-r*.1);ctx.closePath();ctx.fill();ctx.stroke()}
 else if(hs===2){ctx.beginPath();ctx.arc(0,headY,r,Math.PI*1.05,Math.PI*1.95);ctx.closePath();ctx.fill();ctx.stroke();circle(-r*.85,headY-r*.75,r*.3,hc)}
 else{ctx.beginPath();for(let i=0;i<7;i++){const a=Math.PI*(1.05+i*.13);ctx.lineTo(Math.cos(a)*r*1.35,headY+Math.sin(a)*r*1.35);ctx.lineTo(Math.cos(a+.06)*r*.95,headY+Math.sin(a+.06)*r*.95)}ctx.closePath();ctx.fill();ctx.stroke()}
 if(id.beard===1){ctx.beginPath();ctx.moveTo(-r*.8,headY+r*.25);ctx.quadraticCurveTo(0,headY+r*1.5,r*.8,headY+r*.25);ctx.quadraticCurveTo(0,headY+r*.75,-r*.8,headY+r*.25);ctx.fillStyle=hc;ctx.fill();ctx.stroke()}
 face(r,headY,s,t,s.action==="speak"&&!opts.still);
 if(id.accessory===1){circle(-r*.36,headY-r*.05,r*.22,null);circle(r*.36,headY-r*.05,r*.22,null);line(-r*.14,headY-r*.05,r*.14,headY-r*.05,2)}
 else if(id.accessory===2&&dressed){ctx.strokeStyle=id.accent;ctx.lineWidth=lw(7);ctx.beginPath();ctx.moveTo(-r*.5,headY+r*1.05);ctx.lineTo(r*.5,headY+r*1.05);ctx.stroke()}
 else if(id.accessory===3&&dressed){line(-20*u,shY,18*u,hipY,5,id.accent)}
 hat(id,headY,r);ctx.restore();if(!opts.noEmote)emote(s,cx+0,headY,r*flip,t);return {headY,r}}
function propNames(s){
 const alias={plant:"leaf",tool:"gear",train:"engine",building:"house",food:"leaf",money:"book"};
 const directed=(s.visual_objects||[]).map(x=>alias[x]||x)
  .filter(x=>["engine","car","flame","leaf","ship","iceberg","house","bottle","book","gear"].includes(x));
 return [...new Set([...directed,...iconsFor(s.text)])]
}

// ---------- special beats ----------
const ERAS=[["Stone Age",{coat:"#8a5a36",hair:"#3a2a20",hairStyle:3,hat:0,robe:0,accent:"#c9a36a",height:1,build:1,beard:1,accessory:0,seed:1}],["Ancient",{coat:"#f2ead8",hair:"#4b3024",hairStyle:0,hat:0,robe:1,accent:"#c9503a",height:1,build:1,beard:0,accessory:0,seed:2}],["Medieval",{coat:"#3f7a45",hair:"#9a7446",hairStyle:1,hat:1,hatColor:"#6a3f2a",robe:0,accent:"#8b4a3a",height:1,build:1,beard:1,accessory:3,seed:3}],["Industrial",{coat:"#2e3748",hair:"#201a1a",hairStyle:0,hat:2,hatColor:"#222",robe:0,accent:"#c9a36a",height:1,build:1,beard:1,accessory:0,seed:4}],["Today",{coat:"#8a8f98",hair:"#4b3024",hairStyle:0,hat:0,robe:0,accent:"#e0a020",height:1,build:1,beard:0,accessory:1,seed:5}]];
function drawTimeline(s,t,p){board();const y=H*.72;line(W*.06,y,W*.9,y,8);path([[W*.9,y-H*.04],[W*.95,y],[W*.9,y+H*.04]],INK,true);
 ERAS.forEach((e,i)=>{const x=W*(.14+i*.17),appear=ease((p*6)-i*.5);ctx.globalAlpha=clamp(appear);drawFigure(e[1],Object.assign({},s,{emotion:"joy",action:"observe"}),x,y,.62,t,i,{pose:i%2?"wave":"idle",noEmote:true,still:true});serif(e[0],x,y+H*.07,H*.04,INK,"center");ctx.globalAlpha=1})}
function drawOutro(s,t,p){board();serif("Click this video",W*.27,H*.12,H*.07,INK,"center","bold");
 const bx=W*.1,by=H*.2,bw=W*.34,bh=H*.4;ctx.setLineDash([lw(10),lw(8)]);rrect(bx,by,bw,bh,12,"#fff");ctx.setLineDash([]);path([[bx+bw*.42,by+bh*.3],[bx+bw*.42,by+bh*.7],[bx+bw*.62,by+bh*.5]],"#d63a2f");
 const wob=Math.sin(t*4)*H*.01;path([[W*.27,by-H*.02],[W*.27-H*.02,by-H*.08+wob],[W*.27+H*.02,by-H*.08+wob]],INK);
 rrect(W*.56,H*.62,W*.26,H*.12,H*.02,"#d63a2f");serif("Subscribe",W*.6,H*.68,H*.06,"#fff","left","bold");const bx2=W*.86,by2=H*.68;path([[bx2-H*.035,by2+H*.03],[bx2-H*.03,by2-H*.02],[bx2,by2-H*.05],[bx2+H*.03,by2-H*.02],[bx2+H*.035,by2+H*.03]],"#f2b705");circle(bx2,by2+H*.045,H*.012,"#f2b705");
 const mascot={coat:"#f4f1e6",hair:"#2a2220",hairStyle:3,hat:0,robe:1,accent:"#e0a020",height:1,build:1,beard:0,accessory:0,seed:9};drawFigure(mascot,Object.assign({},s,{emotion:"joy"}),W*.69,H*.6,.95,t,0,{pose:"wave",noEmote:true,still:true})}


// ---------- archival documentary collage ----------
const ARCHIVE_RED="#b33129";
function archivePaper(seed){
 ctx.fillStyle="#d9c8a5";ctx.fillRect(0,0,W,H);
 const g=ctx.createLinearGradient(0,0,W,H);g.addColorStop(0,"rgba(255,249,229,.42)");g.addColorStop(1,"rgba(79,55,31,.24)");ctx.fillStyle=g;ctx.fillRect(0,0,W,H);
 for(let i=0;i<110;i++){const x=rng(seed,i)*W,y=rng(seed,i+120)*H;ctx.fillStyle=i%3?"rgba(75,58,37,.06)":"rgba(255,255,255,.13)";ctx.fillRect(x,y,2,2)}
 ctx.strokeStyle="rgba(62,76,72,.2)";ctx.lineWidth=lw(1);
 for(let x=0;x<W;x+=W/12){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,H);ctx.stroke()}
 for(let y=0;y<H;y+=H/9){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(W,y);ctx.stroke()}
 for(let k=0;k<5;k++){ctx.beginPath();for(let j=0;j<=24;j++){const x=j*W/24,y=H*(.16+k*.15)+Math.sin(j*.43+k*1.7+seed%13)*H*.018;j?ctx.lineTo(x,y):ctx.moveTo(x,y)}ctx.stroke()}
 ctx.strokeStyle="rgba(80,55,31,.28)";ctx.lineWidth=lw(5);ctx.strokeRect(W*.012,H*.014,W*.976,H*.972);
}
function archivePin(x,y,r){circle(x+3,y+5,r*1.2,"rgba(0,0,0,.2)",false);circle(x,y,r,"#b33129");circle(x-r*.2,y-r*.25,r*.25,"#f5d8bd",false)}
function archiveTape(x,y,w,a){ctx.save();ctx.translate(x,y);ctx.rotate(a);ctx.fillStyle="rgba(237,222,183,.8)";ctx.fillRect(-w/2,-H*.018,w,H*.036);ctx.strokeStyle="rgba(100,77,49,.18)";ctx.strokeRect(-w/2,-H*.018,w,H*.036);ctx.restore()}
function archiveCard(x,y,w,h,seed,angle){
 ctx.save();ctx.translate(x,y);ctx.rotate(angle);
 ctx.fillStyle="rgba(35,25,15,.2)";ctx.fillRect(-w/2+8,-h/2+10,w,h);
 ctx.fillStyle="#e9dfc6";ctx.fillRect(-w/2,-h/2,w,h);ctx.strokeStyle="rgba(60,50,37,.55)";ctx.lineWidth=lw(2);ctx.strokeRect(-w/2,-h/2,w,h);
 ctx.fillStyle="#b5aa90";ctx.fillRect(-w/2+8,-h/2+8,w-16,h*.09);
 ctx.fillStyle=seed%2?"#777d75":"#858174";ctx.fillRect(-w/2+14,-h/2+h*.17,w-28,h*.66);
 ctx.fillStyle="rgba(226,215,185,.6)";ctx.fillRect(-w/2+14,-h/2+h*.62,w-28,h*.21);
 ctx.strokeStyle="rgba(30,43,41,.4)";ctx.lineWidth=lw(2);
 for(let i=0;i<8;i++){ctx.beginPath();ctx.moveTo(-w/2+18+i*(w-36)/7,-h/2+h*.18);ctx.lineTo(-w/2+30+i*(w-36)/7,-h/2+h*.82);ctx.stroke()}
 ctx.restore();
}
function archivePlane(x,y,sc,t){ctx.save();ctx.translate(x,y);ctx.rotate(-.1+Math.sin(t*.5)*.012);ctx.scale(sc,sc);path([[-190,0],[-38,-15],[12,-72],[36,-74],[22,-16],[145,-5],[172,5],[145,15],[22,14],[38,74],[12,72],[-38,16]],"#d8d8ce");line(-105,0,130,0,2,"#58605d");ctx.restore()}
function archiveShip(x,y,sc){ctx.save();ctx.translate(x,y);ctx.scale(sc,sc);path([[-170,0],[160,0],[115,45],[-125,45]],"#354a50");rrect(-95,-48,185,48,2,"#c9c5ae");for(let i=0;i<3;i++)rrect(-65+i*60,-83,22,35,2,"#77786e");ctx.restore()}
function archiveSatellite(x,y,sc){ctx.save();ctx.translate(x,y);ctx.scale(sc,sc);line(-155,0,155,0,5,"#414b49");rrect(-42,-38,84,76,5,"#777d78");ctx.fillStyle="#35515b";ctx.fillRect(-155,-48,113,96);ctx.fillRect(42,-48,113,96);for(let i=1;i<5;i++){line(-155+i*22,-48,-155+i*22,48,1,"#bac4b9");line(42+i*22,-48,42+i*22,48,1,"#bac4b9")}circle(0,0,14,"#d9d3bf");ctx.restore()}
function archiveRadar(x,y,r,t){circle(x,y,r,"#34403e");circle(x,y,r*.72,null);circle(x,y,r*.43,null);circle(x,y,r*.14,"#d8d0b8");for(let i=0;i<8;i++){const a=i*Math.PI/4;line(x,y,x+Math.cos(a)*r,y+Math.sin(a)*r,1,"rgba(235,225,199,.65)")}ctx.save();ctx.translate(x,y);ctx.rotate(t*.8);line(0,0,r*.88,0,5,ARCHIVE_RED);ctx.restore()}
function archiveRoute(p){
 const pts=[[W*.13,H*.68],[W*.28,H*.52],[W*.42,H*.61],[W*.58,H*.35],[W*.76,H*.46],[W*.87,H*.25]];
 ctx.save();ctx.strokeStyle=ARCHIVE_RED;ctx.lineWidth=lw(5);ctx.lineCap="round";ctx.setLineDash([lw(11),lw(7)]);ctx.lineDashOffset=-p*W*.12;ctx.beginPath();pts.forEach((q,i)=>i?ctx.lineTo(q[0],q[1]):ctx.moveTo(q[0],q[1]));ctx.stroke();ctx.setLineDash([]);pts.forEach((q,i)=>{if(p>i/(pts.length-1)*.8)archivePin(q[0],q[1],W*.0065)});ctx.restore();
}
function drawArchive(s,t,p,seed,shotSeed){
 archivePaper(seed);
 if(s.kind==="hook"){serif("?",W*.78,H*.3,H*.3,ARCHIVE_RED,"center","bold");}
 ctx.save();ctx.globalAlpha=.42;path([[W*.02,H*.35],[W*.12,H*.22],[W*.24,H*.28],[W*.33,H*.18],[W*.43,H*.3],[W*.4,H*.44],[W*.28,H*.52],[W*.18,H*.46],[W*.08,H*.58]],"#b8b293",false);ctx.restore();
 serif("FIELD ARCHIVE  /  CASE FILE",W*.055,H*.075,H*.034,"#39413c","left","bold");line(W*.05,H*.115,W*.95,H*.115,2,"rgba(48,55,49,.5)");
 const tx=String(s.text||"").toLowerCase(),plane=/aircraft|plane|flight|boeing|pilot|airport|jet|malaysia airlines/.test(tx),ship=/ship|vessel|boat|ocean|sea|liner/.test(tx),sat=/satellite|signal|communication|tracking/.test(tx),radar=/radar|search|tracking/.test(tx);
 const arche=String(s.archetype||"medium");
 let heroX=W*.29,heroY=H*.43,heroW=W*.43,heroH=H*.48,insetX=W*.76,insetY=H*.38;
 if(arche==="wide"){heroX=W*.36;heroY=H*.47;heroW=W*.62;heroH=H*.62;insetX=W*.82;insetY=H*.22;}
 else if(arche==="object"||arche==="close"){heroX=W*.40;heroY=H*.46;heroW=W*.58;heroH=H*.64;insetX=W*.80;insetY=H*.22;}
 else if(arche==="concept"){heroX=W*.25;heroY=H*.47;heroW=W*.38;heroH=H*.48;insetX=W*.75;insetY=H*.47;}
 archiveCard(heroX,heroY,heroW,heroH,shotSeed,-.035);archiveCard(insetX,insetY,arche==="wide"?W*.22:W*.29,arche==="wide"?H*.27:H*.37,shotSeed+3,.045);
 archiveTape(W*.19,H*.18,W*.12,-.12);archiveTape(W*.82,H*.17,W*.1,.08);
 if(plane)archivePlane(heroX,heroY+H*.01,arche==="close"||arche==="object"?W*.0018:W*.00142,t);else if(ship)archiveShip(heroX,heroY+H*.02,arche==="close"||arche==="object"?W*.0016:W*.0013);else if(sat)archiveSatellite(heroX,heroY,W*.0013);else if(radar)archiveRadar(insetX,insetY,W*.09,t);else{
  ctx.save();ctx.translate(W*.29,H*.43);ctx.rotate(-.025);ctx.fillStyle="#d5c8aa";ctx.fillRect(-W*.15,-H*.09,W*.3,H*.18);ctx.strokeStyle="#5d5a4e";ctx.strokeRect(-W*.15,-H*.09,W*.3,H*.18);for(let i=0;i<5;i++)line(-W*.12,-H*.055+i*H*.025,W*.11,-H*.055+i*H*.025,2,"rgba(57,55,48,.55)");ctx.restore()
 }
 if(!radar)archiveRadar(insetX,insetY,W*.085,t);
 archiveRoute(p);
 ctx.save();ctx.strokeStyle=ARCHIVE_RED;ctx.lineWidth=lw(5);ctx.beginPath();ctx.ellipse(heroX,heroY,heroW*.44,heroH*.25,-.06,0,Math.PI*2);ctx.stroke();ctx.restore();
 ctx.save();ctx.translate(W*.72,H*.76);ctx.rotate(-.06);ctx.fillStyle="#e7d9b7";ctx.fillRect(-W*.12,-H*.045,W*.24,H*.09);ctx.strokeStyle="#514b3e";ctx.strokeRect(-W*.12,-H*.045,W*.24,H*.09);serif(String(s.label||"EXHIBIT / EVIDENCE").toUpperCase().slice(0,24),0,0,H*.031,"#343a35","center","bold");ctx.restore();
 ctx.save();ctx.strokeStyle=ARCHIVE_RED;ctx.lineWidth=lw(4);ctx.beginPath();ctx.moveTo(W*.52,H*.25);ctx.quadraticCurveTo(W*.64,H*.15,W*.72,H*.26);ctx.lineTo(W*.69,H*.25);ctx.moveTo(W*.72,H*.26);ctx.lineTo(W*.70,H*.22);ctx.stroke();ctx.restore();
 if(s.label){ctx.save();ctx.translate(W*.055,H*.16);ctx.rotate(-.035);ctx.fillStyle="#e9ddc2";ctx.fillRect(0,0,W*.25,H*.065);ctx.strokeStyle="#5b5548";ctx.strokeRect(0,0,W*.25,H*.065);serif(String(s.label).toUpperCase().slice(0,27),W*.012,H*.032,H*.029,"#2f3735","left","bold");ctx.restore()}
}

// ---------- frame ----------
function layoutCast(s,n,kind){const sc=kind==="close"?3.0:kind==="wide"?.85:1.25;return {sc}}
function draw(f){const s=shots.find(v=>f>=v.frame_start&&f<v.frame_start+v.frames)||shots.at(-1);if(!s)return;
 const j=f-s.frame_start,t=f/FPS,p=s.frames<=1?1:j/(s.frames-1),bgSeed=hash(production+"|"+String(s.parent)),shotSeed=hash(production+"|"+String(s.id||0));
 ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,W,H);
 const kind=s.kind||"story",arch=s.archetype,modeB=kind!=="story"||arch==="object"||arch==="concept";
 const cam=s.camera||{},zoom=cam.zoom||[1,1.04],z=zoom[0]+(zoom[1]-zoom[0])*ease(p),pan=cam.pan||[0,0];
 ctx.save();ctx.translate(W/2,H/2);ctx.scale(z,z);ctx.translate(-W/2+pan[0]*W*(p-.5),-H/2+pan[1]*H*(p-.5));
 const names=(s.characters||[]).filter(Boolean),cast=names.length?names:[s.subject||"Protagonist"];
 if(kind==="timeline"){if(s.visual_style==="archive")archivePaper(bgSeed);drawTimeline(s,t,p);}
 else if(kind==="outro"){if(s.visual_style==="archive")archivePaper(bgSeed);drawOutro(s,t,p);}
 else if(s.visual_style==="archive")drawArchive(s,t,p,bgSeed,shotSeed);
 else if(kind==="hook"){board();serif("?",W*.3,H*.5,H*.8,INK,"center","bold");const id=idFor(s,cast[0]);drawFigure(id,Object.assign({},s,{emotion:"curiosity",action:"observe"}),W*.7,H*.84,1.4,t,0,{pose:"chin"})}
 else if(modeB){board();const ic=propNames(s),a=ic[0]||["gear","flame","leaf","bottle","book","house"][shotSeed%6];
  if(arch==="concept"){const b=ic[1]||"question";drawIcon(a,W*.26,H*.5,H*.3,t);serif(shotSeed%2?"=":"→",W*.5,H*.5,H*.26,INK,"center","bold");drawIcon(b,W*.74,H*.5,H*.3,t);if(b!=="question"&&shotSeed%3===0)serif("?",W*.74,H*.18,H*.16,INK,"center","bold")}
  else{drawIcon(a,W*.36,H*.5,H*.42,t);const id=idFor(s,cast[0]);drawFigure(id,s,W*.78,H*.88,.95,t,0,{pose:"point",flip:true})}}
 else{background(s,t,bgSeed);const close=s.shot_type==="close",sc=layoutCast(s,cast.length,s.shot_type).sc,n=Math.min(3,cast.length),ic=propNames(s);
  if(close){const id=idFor(s,cast[0]);drawFigure(id,s,W*.62,H*1.02+H*.55*0,3.1,t,0,{})}
  else{const base=n===1?[(shotSeed%2?.68:.32)]:cast.slice(0,n).map((_,i)=>.5+(i-(n-1)/2)*.22);
   cast.slice(0,n).forEach((name,i)=>{const id=idFor(s,name);drawFigure(id,s,W*base[i],H*(.9-i*.015),sc,t,i,{pose:undefined,speed:(s.action==="run"||s.action==="walk"),flip:n===1&&base[0]>.5&&shotSeed%3===0})});
   if(ic.length&&n===1&&s.shot_type!=="wide"){const px=base[0]>.5?W*.28:W*.74;drawIcon(ic[0],px,H*.62,H*.2,t)}}}
 ctx.restore();
 if(s.label){const px=H*.07;ctx.font=px+"px 'Times New Roman',Times,Georgia,serif";const tw=ctx.measureText(s.label).width,lx=W*.04,ly=H*.1;if(!(modeB)){ctx.fillStyle="rgba(120,120,120,.55)";ctx.beginPath();ctx.roundRect(lx-px*.3,ly-px*.65,tw+px*.6,px*1.3,px*.2);ctx.fill()}serif(s.label,lx,ly,px,INK,"left")}
 if(s.captions&&s.text){ctx.fillStyle="rgba(4,8,18,.78)";ctx.beginPath();ctx.roundRect(W*.08,H*.86,W*.84,H*.09,12);ctx.fill();ctx.font="600 "+Math.round(H*.036)+"px Arial";ctx.fillStyle="#fff";ctx.textAlign="center";ctx.textBaseline="middle";ctx.fillText(String(s.text).slice(0,90),W/2,H*.905,W*.78)}
 const first=shots[0],lastS=shots.at(-1);let fade=1;if(s===first)fade=Math.min(fade,f/(FPS*.3));if(s===lastS)fade=Math.min(fade,(s.frame_start+s.frames-1-f)/(FPS*.4));if(fade<1){ctx.fillStyle="rgba(0,0,0,"+(1-clamp(fade))+")";ctx.fillRect(0,0,W,H)}}
window.initializeStage=(data,w,h,fps,productionId)=>{shots=data;W=w;H=h;FPS=fps;production=String(productionId||"script");canvas.width=w;canvas.height=h;draw(0)};
window.setFrame=f=>{draw(f);return f};
})();
