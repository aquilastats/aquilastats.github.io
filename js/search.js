/* Header search: teams and players from the loaded data, recent searches kept in this browser. */
(function(){
if(window.AQ_SEARCH_DONE)return;window.AQ_SEARCH_DONE=1;
const D=AQ.D,E=AQ.esc,norm=s=>String(s).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
const box=document.querySelector(".top .in");if(!box)return;
if(!document.getElementById("fmSearch")){
 const b=document.createElement("button");b.className="fm-ic";b.id="fmSearch";b.setAttribute("aria-label",AQ.t("Search"));
 b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>';
 const st=box.querySelector(".set");if(st)st.insertAdjacentHTML("beforebegin",b.outerHTML);else box.insertAdjacentHTML("beforeend",b.outerHTML);
}
box.insertAdjacentHTML("beforeend",`<div class="srch"><input id="q" type="search" autocomplete="off" placeholder="${E(AQ.t("Search teams and players"))}" aria-label="${E(AQ.t("Search"))}"><div id="qr" class="qr" hidden></div></div>`);
const q=document.getElementById("q"),r=document.getElementById("qr");
document.getElementById("fmSearch").addEventListener("click",()=>{const s=document.querySelector(".top .srch");if(!s)return;const open=s.classList.toggle("open");if(open)setTimeout(()=>q.focus(),0)});
const items=[...D.teams.map(t=>({k:"t",id:t.id,n:t.n,s:norm(t.n+" "+(t.sn||"")),tm:1000,u:"team.html?id="+t.id})),...D.players.filter(p=>!p.x&&!AQ.gone(p)).map(p=>({k:"p",id:p.id,n:p.n,full:p.fn,s:norm(p.n+" "+p.fn),t:AQ.T(p.t).n,pos:p.p,u:"player.html?id="+p.id,tm:p.tp}))];
let curV="";
const fixCase=n=>{n=String(n||"");return (/^[^a-z]*$/.test(n)&&/[A-Z]{2}/.test(n))?n.toLowerCase().replace(/(^|[\s'\u2019-])([a-z])/g,(m,a,b)=>a+b.toUpperCase()):n};
const labelOf=i=>(i.full&&curV&&!norm(i.n).includes(curV)&&norm(i.full).includes(curV))?i.full:fixCase(i.n);
const row=i=>{
 if(i.k==="c")return `<a href="${i.u}" data-n="${E(i.n)}"><span><bdi>${E(AQ_I18N.lang()==="ar"&&i.ar?i.ar:fixCase(i.n))}</bdi><bdi><small>${E(i.sub||"")}</small></bdi></span></a>`;
 if(i.k==="ep")return `<a href="${i.u}" data-n="${E(i.n)}"><span><bdi>${E(labelOf(i))}</bdi><bdi><small>${E((AQ_I18N.lang()==="ar"?i.subAr:i.sub)||"")}</small></bdi></span></a>`;
 return `<a href="${i.u}" data-n="${E(i.n)}">${i.k==="t"?AQ.badge(i.id,22):AQ.photo(AQ.P(i.id),22)}<span><bdi>${E(labelOf(i))}</bdi><bdi><small>${i.k==="t"?AQ.t("Team"):E(i.t)+" · "+i.pos}</small></bdi></span></a>`};
let extraOn=false;
function pushExtra(){
 if(extraOn||!window.AQ_EXTRA)return;
 extraOn=true;
 window.AQ_EXTRA.forEach(x=>items.push({k:x.k==="c"?"c":"ep",n:x.n,ar:x.ar||"",s:norm((x.n||"")+" "+(x.ar||"")),u:x.u,sub:x.sub||"",subAr:x.subAr||"",tm:x.tm||0}));
}
function loadExtra(){
 if(window.AQ_EXTRA){pushExtra();return}
 if(document.getElementById("qextra"))return;
 const sc=document.createElement("script");sc.id="qextra";sc.src="data/search_extra.js";
 sc.onload=()=>{pushExtra();if(q.value.trim())show()};document.head.appendChild(sc);
}
function recent(){return AQ_STORE.get("recent",[])}
function show(){
 const v=norm(q.value.trim());curV=v;
 if(!v){const rc=recent();r.innerHTML=rc.length?`<div class="qh">${AQ.t("Recent searches")} <button type="button" id="qc">${AQ.t("Clear")}</button></div>`+rc.map(x=>`<a href="${E(x.u)}"><span>${E(x.n)}<small>${AQ.t(x.k==="t"?"Team":x.k==="c"?"Competition":"Player")}</small></span></a>`).join(""):"";r.hidden=!rc.length;return}
 const tier=i=>i.s.startsWith(v)?0:i.s.split(/[^a-z0-9]+/).some(w=>w.startsWith(v))?1:2;
 const hits=items.filter(i=>i.s.includes(v)).sort((a,b)=>(b.tm||0)-(a.tm||0)||Math.min(tier(a),1)-Math.min(tier(b),1)||tier(a)-tier(b)||a.s.length-b.s.length).slice(0,8);
 r.innerHTML=hits.length?hits.map(row).join(""):`<div class="qh">${AQ.t("No matches")}</div>`;r.hidden=false}
q.addEventListener("input",()=>{loadExtra();show()});q.addEventListener("focus",()=>{loadExtra();show()});
r.addEventListener("click",e=>{const c=e.target.closest("#qc");if(c){AQ_STORE.set("recent",[]);show();return}
 const a=e.target.closest("a");if(!a)return;const i=items.find(x=>x.u===a.getAttribute("href"));if(i){const rc=recent().filter(x=>x.u!==i.u);rc.unshift({k:i.k,n:i.n,u:i.u});AQ_STORE.set("recent",rc.slice(0,6))}});
document.addEventListener("click",e=>{if(!e.target.closest(".srch"))r.hidden=true});
q.addEventListener("keydown",e=>{if(e.key==="Escape"){r.hidden=true;q.blur()}if(e.key==="Enter"){const a=r.querySelector("a");if(a)a.click(),location.href=a.getAttribute("href")}});
})();
