"use strict";
const $ = id => document.getElementById(id);
let players = [], status = {}, busy = false, ai = null;
const text = (id, value) => { $(id).textContent = value ?? "—"; };
const fmt = (v, suffix = "") => v == null ? "—" : String(Math.round(v)) + suffix;
const flagged = p => Boolean(p.injury) || (p.condition != null && p.condition < 85) || (p.jadedness != null && p.jadedness > 300);
async function api(path, opts = {}) {
  const r = await fetch(path, {cache:"no-store", ...opts});
  if (!r.ok) { const err = await r.json().catch(()=>({})); throw Error(typeof err.detail === "string" ? err.detail : "Request failed ("+r.status+")"); }
  return r.json();
}
const json = (method, body) => ({method,headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
function render() {
  const rows = $("rows"), q = $("filter").value.trim().toLowerCase();
  const visible = players.filter(p => (!q || [p.name,p.position].join(" ").toLowerCase().includes(q)) && (!$("onlyFlags").checked || flagged(p)));
  rows.replaceChildren();
  for (const p of visible) {
    const tr = document.createElement("tr");
    const values = [p.name,p.position,p.ca,fmt(p.condition,"%"),fmt(p.sharpness,"%"),fmt(p.jadedness),p.injury?"Injured":flagged(p)?"Review":"No flag"];
    values.forEach((v,i)=>{ const td=document.createElement("td"); td.textContent=v??"—"; if(i===6)td.className=flagged(p)?"warn":"good"; tr.append(td); });
    rows.append(tr);
  }
  text("empty",visible.length?"":players.length?"No matching players.":"Capture your squad to begin.");
}
async function refresh() {
  try {
    status=await api("/api/status"); text("club",status.club||"Connect your club"); $("setup").hidden=!status.needs_club;
    text("connection",status.game_running?"Game detected":"Game closed");
    text("reader",status.health?.message||status.health?.status||"Check capture status");
    text("opponent",status.next?.opponent||"—"); text("fixture",status.next ? [status.next.date,status.next.competition].filter(Boolean).join(" · "):"No fixture captured");
    const squad=await api("/api/players"); players=(squad.players||[]).filter(p=>["first team","loaned in"].includes(p.status));
    text("date",squad.game_date?"Captured game date: "+squad.game_date:"No snapshot captured");
    text("count",squad.game_date?players.length:"—"); text("flags",squad.game_date?players.filter(flagged).length:"—");
    $("alerts").replaceChildren();
    const flags=players.filter(flagged); for(const p of flags){const li=document.createElement("li"); const reasons=[]; if(p.injury)reasons.push("Injured");if(p.condition!=null&&p.condition<85)reasons.push("condition "+fmt(p.condition,"%"));if(p.jadedness!=null&&p.jadedness>300)reasons.push("jadedness "+p.jadedness);li.textContent=p.name+" — "+reasons.join(", ");$("alerts").append(li);}
    if(!flags.length){const li=document.createElement("li");li.textContent=squad.game_date?"No rotation flags in the captured senior squad.":"No captured squad yet.";$("alerts").append(li);}
    $("capture").disabled=busy||!status.game_running||status.needs_club||Boolean(status.health?.running)||status.health?.status!=="ok";
    render();
  }catch(e){text("feedback",e.message);}
  try { const s=await api("/api/llm/status"); text("provider",s.label||"Provider not set up"); }catch(e){text("provider","Provider status unavailable");}
}
$("filter").addEventListener("input",render);$("onlyFlags").addEventListener("change",render);
$("refresh").onclick=refresh;
$("searchForm").onsubmit=async e=>{e.preventDefault();try{const d=await api("/api/clubs?q="+encodeURIComponent($("clubSearch").value));$("clubResults").replaceChildren();for(const p of d.clubs){const o=document.createElement("option");o.value=p.club_id;o.textContent=p.name;$("clubResults").append(o);} $("choose").disabled=!d.clubs.length;text("feedback",d.clubs.length?"Select your club.":"No matching clubs. Check that your save is loaded.");}catch(e){text("feedback",e.message);}};
$("choose").onclick=async()=>{try{await api("/api/settings",json("PUT",{club_id:Number($("clubResults").value)}));text("feedback","Club selected. Wait for the reader check, then capture.");await refresh();}catch(e){text("feedback",e.message);}};
$("capture").onclick=async()=>{if(busy)return;busy=true;$("capture").disabled=true;text("feedback","Capturing game data…");try{const r=await api("/api/capture",{method:"POST"});const deadline=Date.now()+300000;while(Date.now()<deadline){const s=await api("/api/capture");if(!s.running){text("feedback",s.last?.ok?"Capture complete.":s.last?.error||(!r.started?"Capture did not start.":"Capture ended without a result."));return;} await new Promise(resolve=>setTimeout(resolve,1200));}text("feedback","Capture still running. Refresh to check the result.");}catch(e){text("feedback",e.message);}finally{busy=false;await refresh();}};
$("brief").onclick=async()=>{if(ai)return;if(!players.length){text("answer","Capture a senior squad first.");return;}ai=new AbortController();$("brief").disabled=true;$("cancel").hidden=false;text("answer","Preparing local AI request. The first response may take a few minutes…");let answer="",done=false;try{const r=await fetch("/api/chat",{...json("POST",{page:"touchline-rotation",messages:[{role:"user",content:"Which senior players should I rest or rotate for the next match? Recommend fit replacements where the data supports them."}]}),signal:ai.signal});if(!r.ok){const err=await r.json().catch(()=>({}));throw Error(err.detail||"Coach request failed");} const reader=r.body.getReader(), dec=new TextDecoder();let buf="";while(true){const x=await reader.read();if(x.done)break;buf+=dec.decode(x.value,{stream:true});let pos;while((pos=buf.indexOf("\n"))>=0){const line=buf.slice(0,pos).trim();buf=buf.slice(pos+1);if(!line.startsWith("data:"))continue;const msg=JSON.parse(line.slice(5));if(msg.error)throw Error(msg.error);if(msg.delta){answer+=msg.delta;text("answer",answer);}if(msg.done)done=true;}}if(!done)throw Error("The response ended early.");if(!answer)text("answer","The provider completed without an answer.");}catch(e){text("answer",(answer?answer+"\n\n":"")+(e.name==="AbortError"?"Request cancelled.":e.message));}finally{ai=null;$("brief").disabled=false;$("cancel").hidden=true;}};
$("cancel").onclick=()=>ai?.abort();
refresh();