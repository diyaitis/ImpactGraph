"use strict";
const $=id=>document.getElementById(id);
let report=null, selected=null, reviewed=new Set();
const el=(tag,cls,txt)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(txt!==undefined)e.textContent=txt;return e;};
function go(page){
  document.querySelectorAll(".page").forEach(e=>e.hidden=e.id!==page);
  document.querySelectorAll(".nav").forEach(e=>e.classList.toggle("active",e.dataset.page===page));
  $("crumb").textContent={overview:"Impact overview",input:"Change input",review:"Review plan"}[page];
  window.scrollTo(0,0);
}
document.querySelectorAll("[data-page],[data-go]").forEach(e=>e.addEventListener("click",()=>go(e.dataset.page||e.dataset.go)));
async function api(url,options){
  const res=await fetch(url,options); const data=await res.json();if(!res.ok)throw Error(data.error||"Request failed");return data;
}
async function loadDemo(){
  try{
    const d=await api("/api/demo");$("manifest").value=JSON.stringify(d.manifest,null,2);$("diff").value=d.diff;$("ai").checked=false;await run();
  }catch(e){$("error").hidden=false;$("error").textContent=e.message;}
}
async function run(){
  const button=$("run");button.disabled=true;button.textContent="Analysing…";
  for(const id of ["error","input-error"])$(id).hidden=true;
  try{
    const manifest=JSON.parse($("manifest").value);
    report=await api("/api/analyze",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({manifest,diff:$("diff").value,use_ai:$("ai").checked})});
    reviewed=new Set();selected=report.nodes[0]?.id;render();go("overview");
  }catch(e){go("input");$("input-error").hidden=false;$("input-error").textContent=e.message;}
  finally{button.disabled=false;button.textContent="Run impact analysis →";}
}
function severity(n){return n.depth===0?"#ff937d":n.depth!==null?"#b3f879":"#7889a2";}
function render(){
  const s=report.summary;
  $("metric-files").textContent=s.changed_files;$("metric-affected").textContent=s.affected;
  $("metric-direct").textContent=s.direct+" direct · "+(s.affected-s.direct)+" downstream";
  $("metric-high").textContent=s.high;$("metric-risk").textContent=s.max_score+"/100";
  $("export").disabled=false;
  drawGraph();showDetails();priorities();reviewPlan();
  $("brief-mode").textContent=report.explanation.mode==="AI"?"AI-assisted · verify against evidence":"Deterministic local summary";
  $("brief").textContent=report.explanation.text+(report.explanation.warning?"\n\n"+report.explanation.warning:"");
}
const svgNS="http://www.w3.org/2000/svg";
function svg(tag,attrs={},text){const e=document.createElementNS(svgNS,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);if(text!==undefined)e.textContent=text;return e;}
function drawGraph(){
  const canvas=$("graph");canvas.replaceChildren();
  const nodes=report.nodes, maxDepth=Math.max(0,...nodes.map(n=>n.depth??0));
  const groups=new Map();
  nodes.forEach(n=>{const key=n.depth===null?maxDepth+1:n.depth;if(!groups.has(key))groups.set(key,[]);groups.get(key).push(n);});
  const columns=[...groups.keys()].sort((a,b)=>b-a);
  const width=Math.max(760,columns.length*174+40),height=Math.max(390,...[...groups.values()].map(g=>g.length*83+40));
  canvas.setAttribute("viewBox",`0 0 ${width} ${height}`);canvas.style.minWidth=Math.max(460,width*.64)+"px";
  const positions=Object.create(null);columns.forEach((key,i)=>{const list=groups.get(key);list.forEach((n,j)=>{positions[n.id]={x:20+(width-40-146)*(columns.length===1?.5:i/(columns.length-1)),y:(height-list.length*72)/2+j*72};});});
  const defs=svg("defs");const marker=svg("marker",{id:"arrow",markerWidth:6,markerHeight:6,refX:5,refY:3,orient:"auto"});marker.append(svg("path",{d:"M0 0 L6 3 L0 6 Z",fill:"#60718b"}));defs.append(marker);canvas.append(defs);
  report.edges.forEach(e=>{const a=positions[e.source],b=positions[e.target];if(!a||!b)return;
    const reverse=a.x>b.x;const x1=a.x+(reverse?0:146),x2=b.x+(reverse?146:0),y1=a.y+26,y2=b.y+26;
    const mid=(x1+x2)/2;const path=e.source===e.target?`M ${a.x+146} ${a.y+20} c 35 -35 35 45 0 30`:`M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}`;
    canvas.append(svg("path",{d:path,stroke:"#60718b","stroke-width":1.4,fill:"none","marker-end":"url(#arrow)",opacity:0.8}));});
  nodes.forEach(n=>{const p=positions[n.id],c=severity(n),g=svg("g",{tabindex:0,role:"button","aria-label":n.label+" score "+n.score,style:"cursor:pointer"});
    g.append(svg("title",{},n.label),svg("rect",{x:p.x,y:p.y,width:146,height:52,rx:8,fill:"#182233",stroke:n.id===selected?c:"#43526b","stroke-width":n.id===selected?2:1}),svg("circle",{cx:p.x+12,cy:p.y+15,r:4,fill:c}),svg("text",{x:p.x+22,y:p.y+19,fill:"#eef2fa","font-size":11,"font-weight":700},n.label.length>19?n.label.slice(0,18)+"…":n.label),svg("text",{x:p.x+12,y:p.y+38,fill:"#a3b0c6","font-size":10},n.kind.slice(0,16)),svg("text",{x:p.x+134,y:p.y+38,fill:c,"font-size":11,"font-weight":700,"text-anchor":"end"},String(n.score)));
    const pick=()=>{selected=n.id;showDetails();drawGraph();};g.addEventListener("click",pick);g.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();pick();}});canvas.append(g);
  });
}
function block(label,content){const b=el("div","detail-block");b.append(el("div","label",label));b.append(typeof content==="string"?el("div","",content):content);return b;}
function showDetails(){
  const d=$("details");d.replaceChildren();const n=report.nodes.find(n=>n.id===selected);if(!n)return;
  d.append(el("div","detail-title",n.label),el("div","chip "+n.severity,n.depth===0?"Direct change":n.depth===null?"No mapped impact":"Downstream · "+n.depth+" hops"));
  const score=el("div","risk",n.score+" / 100");score.style.color=severity(n);d.append(score);
  const chain=el("div","chain");n.chain.forEach((id,i)=>{if(i)chain.append(el("span","","→"));chain.append(el("span","chip",id));});
  if(!n.chain.length)chain.append(el("span","empty","No dependency path found."));
  d.append(block("Dependency evidence",chain),block("Changed files",n.files.join("\n")||"No direct file changes"),block("Detected signals",n.signals.join(", ")||"None"),block("Suggested next step",n.recommendation));
}
function priorities(){
  const list=$("priorities");list.replaceChildren();
  const nodes=report.nodes.filter(n=>n.score).slice(0,5);if(!nodes.length)list.append(el("p","empty","No mapped impact found."));
  nodes.forEach(n=>{const r=el("div","priority"),name=el("div");name.append(el("b","",n.label),el("small","",n.depth===0?"Direct change":n.depth+" dependency hops"));const b=el("div","bar"),i=el("i");i.style.width=n.score+"%";i.style.background=severity(n);b.append(i);r.append(name,b,el("span","",n.score));list.append(r);});
}
function reviewPlan(){
  const list=$("test-list");list.replaceChildren();
  if(!report.tests.length)list.append(el("p","empty","No mapped components to validate."));
  report.tests.forEach(t=>{const label=el("label","test-row"),check=el("input");check.type="checkbox";check.checked=reviewed.has(t.node);
    check.addEventListener("change",()=>{check.checked?reviewed.add(t.node):reviewed.delete(t.node);updateReviewCount();});
    const body=el("div");body.append(el("strong","",t.node+" — "+t.action),el("p","",t.evidence));label.append(check,body);list.append(label);});
  const gaps=$("gaps");gaps.replaceChildren();const ul=el("ul");
  report.limitations.forEach(t=>ul.append(el("li","",t)));
  report.unmatched.forEach(f=>ul.append(el("li","","Unmapped changed file: "+f)));
  gaps.append(ul);updateReviewCount();
}
function updateReviewCount(){$("review-count").textContent=reviewed.size+" / "+report.tests.length+" reviewed";}
function exportReport(){
  if(!report)return;
  const out={...report,reviewed:[...reviewed]},blob=new Blob([JSON.stringify(out,null,2)],{type:"application/json"}),url=URL.createObjectURL(blob),a=el("a");a.href=url;a.download="impactgraph-report.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
for(const [input,target] of [["manifest-file","manifest"],["diff-file","diff"]])$(input).addEventListener("change",async e=>{const f=e.target.files[0];if(!f)return;if(f.size>1500000){$("input-error").hidden=false;$("input-error").textContent="File is too large.";return;}$(target).value=await f.text();});
$("load-demo").addEventListener("click",loadDemo);$("run").addEventListener("click",run);$("export").addEventListener("click",exportReport);
api("/api/health").then(x=>{$("ai-status").textContent=x.ai_configured?"Model configured on server.":"No API key configured; local analysis works without it.";}).catch(()=>{$("ai-status").textContent="Unable to check server status.";});
loadDemo();
