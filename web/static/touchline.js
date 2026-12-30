"use strict";
const $ = id => document.getElementById(id);
let report=null, players=[], status={}, busy=false, ai=null, revision=0;
const text=(id,v)=>{$(id).textContent=v??"—";};
const make=(tag,value,cls)=>{const e=document.createElement(tag);if(value!==undefined&&value!==null)e.textContent=String(value);if(cls)e.className=cls;return e;};
const fmt=(v,suffix="")=>v==null?"—":String(Math.round(v*10)/10)+suffix;
const names={injured:"Injured",rest:"Rest / rotate",unknown:"Unknown",caution:"Caution",ready:"Ready"};
const color={injured:"danger",rest:"danger",unknown:"unknown",caution:"warn",ready:"good"};
const flagged=p=>p.availability!=="ready";
const json=(method,body)=>({method,headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
async function api(path,opts={}) {
  const r=await fetch(path,{cache:"no-store",...opts});
  if(!r.ok){const err=await r.json().catch(()=>({}));throw Error(typeof err.detail==="string"?err.detail:"Request failed ("+r.status+")");}
  return r.json();
}
function clearBrief(){
  if(ai){ai.abort();ai=null;} $("cancel").hidden=true; $("brief").disabled=busy||!players.length;
  text("answer","No brief generated for this snapshot.");
}
function renderRows(){
  const q=$("filter").value.trim().toLowerCase(), rows=$("rows");
  const visible=players.filter(p=>(!q||[p.name,p.position].join(" ").toLowerCase().includes(q))&&(!$("onlyFlags").checked||flagged(p)));
  rows.replaceChildren();
  for(const p of visible){
    const tr=make("tr"), who=make("td");who.append(make("div",p.name),make("small",p.position||"Unknown"));tr.append(who);
    for(const v of [p.ca,fmt(p.condition,"%"),fmt(p.sharpness,"%"),fmt(p.jadedness)])tr.append(make("td",v??"—"));
    const td=make("td");td.append(make("strong",names[p.availability],color[p.availability]));if(p.reasons.length)td.append(make("div",p.reasons.join(" · "),"subtle"));tr.append(td);rows.append(tr);
  }
  text("empty",visible.length?"":players.length?"No matching players.":"Capture your squad to begin.");
}
function renderAlerts(){
  const alerts=$("alerts");alerts.replaceChildren();
  const flags=players.filter(flagged);
  for(const p of flags)alerts.append(make("li",p.name+" — "+p.reasons.join("; "),color[p.availability]));
  if(!flags.length)alerts.append(make("li",players.length?"No captured fitness flags.":"No captured squad yet."));
}
function playerLine(p){
  const line=make("div",null,"playerline"), left=make("div"), right=make("div");
  left.append(make("strong",p.name),make("div",names[p.availability]+(p.status==="loaned in"?" · Loan in":""),"subtle"));
  right.append(make("strong",p.score==null?"—":p.score),make("div","CA "+(p.ca??"—")+" · pos "+p.familiarity+"/20","subtle"));
  line.append(left,right);return line;
}
function renderDepth(){
  const cov=$("coverage"), grid=$("depthGrid");cov.replaceChildren();grid.replaceChildren();
  text("coverageNote",players.length?"Planning against "+report.formation_label+". Usable means ready or caution; unknown, injured and rest players are excluded.":"Capture a squad to calculate coverage.");
  if(!players.length)return;
  for(const [key,label] of [["matchday","Matchday usable XI"],["structural","Starter + reserve depth"],["owned","Non-loan-in senior depth"]]){
    const v=report.coverage[key], card=make("div",null,"depthcard");
    card.append(make("small",label),make("h2",v.filled+" / "+v.required));const bar=make("div",null,"bar"), span=make("span");
    span.style.width=(100*v.filled/v.required)+"%";if(v.filled<v.required)span.className="short";bar.append(span);card.append(bar,make("small",v.unfilled.length?"Unfilled in this matching: "+v.unfilled.join(", "):"All slots covered"));cov.append(card);
  }
  for(const d of report.depth){
    const card=make("article",null,"depthcard"), head=make("div",null,"panelhead");
    head.append(make("h3",d.label+" · "+d.starters+" starting"),make("span",d.total+"/"+d.target+" depth",d.total<d.target?"badge warn":"badge good"));card.append(head,make("p",d.available+" usable · "+d.owned+" non-loan-in","muted"));
    if(!d.candidates.length)card.append(make("p","No accomplished options.","warn"));
    d.candidates.slice(0,3).forEach(p=>card.append(playerLine(p)));
    if(d.candidates.length>3){const all=make("details");all.append(make("summary","More options ("+(d.candidates.length-3)+")"));d.candidates.slice(3).forEach(p=>all.append(playerLine(p)));card.append(all);}
    const fit=make("details");fit.append(make("summary","Matchday ranking ("+d.matchday_candidates.length+")"));d.matchday_candidates.forEach(p=>fit.append(playerLine(p)));if(!d.matchday_candidates.length)fit.append(make("p","No verified usable player.","warn"));card.append(fit);grid.append(card);
  }
}
function renderAlternatives(){
  const out=$("alternatives");out.replaceChildren();if(!players.length){out.append(make("p","Capture your squad first.","muted"));return;}
  if(!report.alternatives.length){out.append(make("p","No injury, rest or unknown flags.","good"));return;}
  for(const a of report.alternatives){
    const d=make("details");d.append(make("summary",a.name+" — "+names[a.state]));d.append(make("p",a.reasons.join("; "),"muted"));
    if(!a.positions.length)d.append(make("p","No accomplished position in this formation.","muted"));
    for(const p of a.positions){d.append(make("h3",p.position));if(!p.candidates.length)d.append(make("p","No verified usable alternative.","warn"));p.candidates.forEach(c=>d.append(playerLine(c)));}
    out.append(d);
  }
}
function renderRecruitment(){
  const list=$("recruitList");list.replaceChildren();text("recruitOverlap","");
  if(!players.length){list.append(make("p","Capture a squad first.","muted"));return;}
  if(!report.recruitment.length)list.append(make("p","No individual positional depth gaps under this rule. Check distinct coverage below.","good"));
  for(const r of report.recruitment){const row=make("div",null,"action");row.append(make("h3",r.label+" · "+r.level.toUpperCase(),r.level==="critical"?"danger":"warn"),make("p",r.reason));list.append(row);}
  const c=report.coverage.structural,o=report.coverage.owned;
  text("recruitOverlap", "Distinct starter/reserve slots: "+c.filled+"/"+c.required+". Non-loan-in only: "+o.filled+"/"+o.required+". Position counts can overlap because versatile players appear in more than one ranking.");
}
function render(){
  renderRows();renderAlerts();renderAlternatives();renderDepth();renderRecruitment();
}
async function refresh(){
  const seq=++revision, formation=$("formation").value;
  $("capture").disabled=true;$("brief").disabled=true;
  try {
    const s=await api("/api/status"), r=await api("/api/touchline/squad?formation="+encodeURIComponent(formation));
    if(seq!==revision)return;
    const changed=!report||r.snapshot_id!==report.snapshot_id||r.career_id!==report.career_id||r.formation!==report.formation;
    status=s;report=r;players=r.players||[];if(changed)clearBrief();
    text("club",s.club||"Connect your club");$("setup").hidden=!s.needs_club;text("connection",s.game_running?"Game detected":"Game closed");text("reader",s.health?.status||"Check capture status");
    text("opponent",s.next?.opponent||"—");text("fixture",s.next?[s.next.date,s.next.competition].filter(Boolean).join(" · "):"No fixture captured");text("date",r.game_date?"Captured game date: "+r.game_date:"No snapshot captured");
    text("count",r.game_date?players.length:"—");text("flags",r.game_date?r.counts.injured+r.counts.rest:"—");text("cautionCount",r.game_date?r.counts.caution+" caution · "+r.counts.unknown+" unknown":"Captured fitness");
    $("capture").disabled=busy||!s.game_running||s.needs_club||Boolean(s.health?.running)||s.health?.status!=="ok";$("brief").disabled=busy||!players.length||Boolean(ai);render();
  }catch(e){if(seq===revision){text("feedback",e.message);$("capture").disabled=true;$("brief").disabled=true;}}
  try{const p=await api("/api/llm/status");if(seq===revision)text("provider",p.label||"Provider not set up");}catch(e){if(seq===revision)text("provider","Provider status unavailable");}
}
for(const b of document.querySelectorAll("[data-tab]"))b.onclick=()=>{for(const x of document.querySelectorAll("[data-tab]")){const on=x===b;x.setAttribute("aria-selected",String(on));$(x.dataset.tab).hidden=!on;}};
$("filter").addEventListener("input",renderRows);$("onlyFlags").addEventListener("change",renderRows);$("refresh").onclick=refresh;$("formation").onchange=()=>{clearBrief();refresh();};
$("searchForm").onsubmit=async e=>{e.preventDefault();try{const d=await api("/api/clubs?q="+encodeURIComponent($("clubSearch").value));$("clubResults").replaceChildren();for(const p of d.clubs){const o=make("option",p.name);o.value=p.club_id;$("clubResults").append(o);}$("choose").disabled=!d.clubs.length;text("feedback",d.clubs.length?"Select your club.":"No matching clubs. Check that your save is loaded.");}catch(e){text("feedback",e.message);}};
$("choose").onclick=async()=>{try{await api("/api/settings",json("PUT",{club_id:Number($("clubResults").value)}));text("feedback","Club selected. Wait for the reader check, then capture.");await refresh();}catch(e){text("feedback",e.message);}};
$("capture").onclick=async()=>{if(busy)return;busy=true;$("capture").disabled=true;clearBrief();$("brief").disabled=true;text("feedback","Capturing game data…");try{const r=await api("/api/capture",{method:"POST"});const deadline=Date.now()+300000;while(Date.now()<deadline){const s=await api("/api/capture");if(!s.running){text("feedback",s.last?.ok?"Capture complete.":s.last?.error||(!r.started?"Capture did not start.":"Capture ended without a result."));return;}await new Promise(resolve=>setTimeout(resolve,1200));}text("feedback","Capture still running. Refresh to check the result.");}catch(e){text("feedback",e.message);}finally{busy=false;await refresh();}};
$("brief").onclick=async()=>{
  if(ai||!players.length||!report)return;const controller=new AbortController();ai=controller;$("brief").disabled=true;$("cancel").hidden=false;
  const input={formation:report.formation,snapshot_id:report.snapshot_id,career_id:report.career_id,game_date:report.game_date};text("answer","Prioritizing verified actions with local AI…");
  let result=null;
  try{
    const r=await fetch("/api/touchline/brief",{...json("POST",input),signal:controller.signal});
    if(!r.ok){const err=await r.json().catch(()=>({}));throw Error(err.detail||"Brief request failed");}
    const reader=r.body.getReader(), dec=new TextDecoder();let buf="";
    while(true){const x=await reader.read();if(x.done)break;buf+=dec.decode(x.value,{stream:true});let pos;while((pos=buf.indexOf("\n"))>=0){const l=buf.slice(0,pos).trim();buf=buf.slice(pos+1);if(l.startsWith("data:")){const event=JSON.parse(l.slice(5));if(event.result)result=event.result;}}}
    if(ai!==controller)return;if(!result)throw Error("Brief ended early.");
    if(result.snapshot_id!==report.snapshot_id||result.career_id!==report.career_id||result.formation!==report.formation)return;
    const out=$("answer");out.replaceChildren();out.append(make("small",result.source==="local_ai"?"Verified actions · locally prioritized":"Verified actions · rule-based fallback",result.source==="local_ai"?"good":"warn"));
    if(result.note)out.append(make("p",result.note,"muted"));
    result.actions.forEach(a=>{const div=make("div",null,"action");div.append(make("h3",a.title),make("p",a.detail));out.append(div);});
  }catch(e){if(ai===controller)text("answer",e.name==="AbortError"?"Request cancelled.":e.message);}finally{if(ai===controller){ai=null;$("brief").disabled=busy||!players.length;$("cancel").hidden=true;}}
};
$("cancel").onclick=()=>ai?.abort();refresh();
