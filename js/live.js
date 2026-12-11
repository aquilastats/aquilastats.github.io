/* Live layer. Optional: with no API_BASE the site stays on the snapshot.
   Polls only while a match is in progress, pauses on hidden tabs, backs off on errors.
   The UI shows when the data was fetched, never a ticking match clock. */
(function(){
const C=window.AQ_CONFIG||{},D=AQ.D,L=AQ.live={fetchedAt:null,source:"snapshot",error:null,enabled:!!C.API_BASE,fails:0};
const want=["goals_scored","assists","own_goals","yellow_cards","red_cards","saves","bonus","penalties_missed","penalties_saved"];
const byId={};D.fixtures.forEach(f=>byId[f.id]=f);
function inProgress(){const n=Date.now();return D.fixtures.some(f=>f.ko&&!f.fin&&(f.started||(n>=new Date(f.ko)-C.LEAD_MS&&n<=new Date(f.ko).getTime()+C.TAIL_MS)))}
function liveEvents(){const n=Date.now(),s=new Set();D.fixtures.forEach(f=>{if(f.ko&&f.gw&&!f.fin&&(f.started||(n>=new Date(f.ko)-C.LEAD_MS&&n<=new Date(f.ko).getTime()+C.TAIL_MS)))s.add(f.gw)});return[...s]}
function merge(a){let ch=0;a.forEach(x=>{const f=byId[x.id];if(!f)return;const st={};(x.stats||[]).forEach(s=>{if(want.includes(s.identifier))st[s.identifier]={h:s.h.map(e=>[e.element,e.value]),a:s.a.map(e=>[e.element,e.value])}});
 const n={hs:x.team_h_score,as:x.team_a_score,fin:!!(x.finished||x.finished_provisional),started:!!x.started,min:x.minutes||0,ko:x.kickoff_time||f.ko,st:Object.keys(st).length?st:f.st};
 for(const k in n)if(JSON.stringify(f[k])!==JSON.stringify(n[k])){f[k]=n[k];ch=1}});return ch}
async function get(path){const ctl=new AbortController(),t=setTimeout(()=>ctl.abort(),12000);try{const r=await fetch(C.API_BASE.replace(/\/$/,"")+"/api/"+path,{signal:ctl.signal,headers:{accept:"application/json"}});if(!r.ok){const e=new Error("HTTP "+r.status);e.status=r.status;e.retry=+r.headers.get("retry-after")||0;throw e}return await r.json()}finally{clearTimeout(t)}}
let timer=null,cbs=[];
async function pull(){
 const evs=liveEvents();if(!evs.length&&L.fetchedAt)return false; // nothing in progress: no request
 const list=evs.length?evs:[(D.events.find(e=>e.cur)||D.events.find(e=>e.next)||{}).id].filter(Boolean);
 let changed=0;
 for(const e of list){const a=await get("fixtures/?event="+e);changed|=merge(a)}
 L.fetchedAt=new Date();L.source="live";L.error=null;L.fails=0;return changed;
}
async function tick(){
 timer=null;
 if(document.hidden)return;           // resumed by visibilitychange
 let delay=C.POLL_MS;
 try{const ch=await pull();L.same=ch?0:(L.same||0)+1;if(!ch&&L.same>10)delay=Math.min(delay*2,90000);cbs.forEach(f=>f(ch))}
 catch(err){L.fails++;L.source="snapshot";L.error=err.status?("proxy answered "+err.status):"proxy unreachable";delay=Math.min(C.POLL_MS*Math.pow(2,L.fails),C.MAX_BACKOFF_MS);if(err.retry)delay=Math.max(delay,err.retry*1000);cbs.forEach(f=>f(0))}
 timer=setTimeout(tick,delay);
}
document.addEventListener("visibilitychange",()=>{if(!L.enabled)return;if(document.hidden){clearTimeout(timer);timer=null}else if(!timer){const stale=!L.fetchedAt||Date.now()-L.fetchedAt>C.POLL_MS;timer=setTimeout(tick,stale?0:C.POLL_MS-(Date.now()-L.fetchedAt))}});
L.start=cb=>{if(cb)cbs.push(cb);if(L.enabled&&!timer)timer=setTimeout(tick,0)};
L.freshness=()=>{
 if(L.source==="live"&&L.fetchedAt)return AQ.t("fresh.live",{t:L.fetchedAt.toLocaleTimeString(AQ_LOC(),{hour:"2-digit",minute:"2-digit",second:"2-digit"})});
 const iso=String(D.updated||"").replace(/\s*UTC$/,"").replace(" ","T")+"Z";
 const d=new Date(iso);
 return AQ.t("fresh.upd",{t:isNaN(d)?String(D.updated||""):d.toLocaleTimeString(AQ_LOC(),{hour:"numeric",minute:"2-digit"})});
};
})();
