(function(){
const D=window.AQ_DATA;
const AQ=window.AQ={D};
const TM={},PL={};D.teams.forEach(t=>TM[t.id]=t);D.players.forEach(p=>PL[p.id]=p);
AQ.T=id=>TM[id];AQ.P=id=>PL[id];
// Arabic view: club names are Arabic. The curated map is the only source (no invented transliterations).
const PLAR=window.AQ_PL_AR||{};D.teams.forEach(function(t){if(PLAR[t.n])t.ar=PLAR[t.n]});
AQ.cnm=t=>(window.AQ_I18N&&AQ_I18N.lang()==="ar"&&t&&t.ar)?t.ar:(t?t.n:"");
AQ.esc=s=>String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
AQ.qs=k=>new URLSearchParams(location.search).get(k);
AQ.money=c=>"£"+(c/10).toFixed(1)+"m";
AQ.fmtDate=(iso,withTime)=>{if(!iso)return"TBC";const d=new Date(iso);const o={weekday:"short",day:"numeric",month:"short"};if(withTime){o.hour="2-digit";o.minute="2-digit"}return d.toLocaleString(AQ_LOC(),o)};
const IMG=window.AQ_IMG||{badges:[],photos:[]};const HW=new Set(IMG.white||[]);const HB=new Set(IMG.badges),HP=new Set(IMG.photos);
AQ.badge=(tid,size)=>{const t=TM[tid],s=size||26;if(!AQ.crestOK(tid))return`<span class="bdg" style="--s:${s}px"></span>`;if(!t||!HB.has(t.code))return`<span class="bdg" style="--s:${s}px"></span>`;return`<span class="bdg${HW.has(t.code)?" w":""}" style="--s:${s}px"><img src="img/badges/${t.code}.png" alt="" width="${s}" height="${s}" loading="lazy" decoding="async"></span>`};
AQ.initials=p=>{const w=p.fn.split(/\s+/).filter(Boolean);return((w[0]||"")[0]+(w.length>1?w[w.length-1][0]:"")).toUpperCase()};
AQ.hasPhoto=(id)=>HP.has(id);
AQ.photo=(p,size)=>{const s=size||28;return`<span class="ph" style="--s:${s}px"><i>${AQ.esc(AQ.initials(p))}</i>${HP.has(p.photo)?`<img src="img/players/${p.photo}.png" alt="" width="${s}" height="${s}" loading="lazy" decoding="async">`:""}</span>`};
AQ.fixture=id=>D.fixtures.find(f=>f.id==id);
AQ.played=f=>f.fin&&f.hs!=null;
AQ.teamFixtures=tid=>D.fixtures.filter(f=>f.h==tid||f.a==tid).sort((a,b)=>(a.ko||"").localeCompare(b.ko||""));
AQ.result=(f,tid)=>{const my=f.h==tid?f.hs:f.as,op=f.h==tid?f.as:f.hs;return my>op?"W":my<op?"L":"D"};
AQ.form=(tid,n=5)=>AQ.teamFixtures(tid).filter(AQ.played).slice(-n).map(f=>AQ.result(f,tid));
AQ.formHtml=a=>a.map(r=>`<span class="pill ${r}">${AQ.t(r)}</span>`).join(" ");
AQ.table=()=>{const r={};D.teams.forEach(t=>r[t.id]={id:t.id,p:0,w:0,d:0,l:0,gf:0,ga:0,pts:0});
D.fixtures.filter(AQ.played).forEach(f=>{const h=r[f.h],a=r[f.a];h.p++;a.p++;h.gf+=f.hs;h.ga+=f.as;a.gf+=f.as;a.ga+=f.hs;
if(f.hs>f.as){h.w++;a.l++;h.pts+=3}else if(f.hs<f.as){a.w++;h.l++;a.pts+=3}else{h.d++;a.d++;h.pts++;a.pts++}});
return Object.values(r).sort((x,y)=>y.pts-x.pts||(y.gf-y.ga)-(x.gf-x.ga)||y.gf-x.gf).map((x,i)=>(x.pos=i+1,x))};
AQ.unavailable=p=>p.st!=="a"||(p.cp!=null&&p.cp<100);
/* A transfer the pool has recorded but not yet applied: the player still sits
   under his old club with a news string that says he joined another one. The
   ESPN squad is the current one, so a row like that is not a member of this
   club any more, and a departure is not an injury. Returns the destination
   when the string names one, "" when it does not, and null when he has not
   left at all. */
AQ.left=(()=>{
 const JOIN=/\b(?:has\s+)?joined\s+(.+?)\s*(?:permanently|on\s+loan|until\b|for\s+the\s+rest\b|$)/i;
 const RET=/\bhas\s+returned\s+to\s+(.+)$/i;
 const OUT=/\b(?:has\s+)?(?:departed|left)\s+(?:the\s+)?club\b/i;
 return p=>{
  const n=(p&&p.news)||"";
  if(!n)return null;
  const j=JOIN.exec(n)||RET.exec(n);
  if(j){const d=j[1].replace(/[\s.,]+$/,"").trim();return d||""}
  if(OUT.test(n))return "";
  return null;
 };
})();
AQ.gone=p=>AQ.left(p)!==null;
AQ.notInjury=p=>/\bnot\s+included\s+in\s+squad\b/i.test((p&&p.news)||"");
AQ.injured=tid=>D.players.filter(p=>p.t==tid&&!AQ.gone(p)&&!AQ.notInjury(p)).filter(p=>(p.st!=="a"||p.news)&&p.st!=="u"||(p.st==="u"&&p.news)).sort((a,b)=>b.tp-a.tp);
// Estimated XI: the players with the most recent starts (last 4 finished gameweeks), skipping unavailable ones
AQ.xi=tid=>{
 const sq=D.players.filter(p=>p.t==tid&&!AQ.gone(p));
 const ok=sq.filter(p=>!["u","i","s","n"].includes(p.st)&&(p.cp==null||p.cp>=50));
 const rank=(a,b)=>b.rs-a.rs||b.rm-a.rm||b.m-a.m;
 const by=pos=>ok.filter(p=>p.p===pos).sort(rank);
 const gk=by("GKP"),df=by("DEF"),md=by("MID"),fw=by("FWD");
 const pick=[gk[0]].filter(Boolean);const cnt={DEF:3,MID:2,FWD:1},max={DEF:5,MID:5,FWD:3};
 const lists={DEF:df,MID:md,FWD:fw};
 const used=new Set(pick.map(p=>p.id));const sel={DEF:[],MID:[],FWD:[]};
 for(const k of["DEF","MID","FWD"])for(let i=0;i<cnt[k]&&i<lists[k].length;i++){sel[k].push(lists[k][i]);used.add(lists[k][i].id)}
 let rest=[].concat(df.slice(3),md.slice(2),fw.slice(1)).sort(rank);
 let n=pick.length+sel.DEF.length+sel.MID.length+sel.FWD.length;
 for(const p of rest){if(n>=11)break;if(sel[p.p].length<max[p.p]){sel[p.p].push(p);used.add(p.id);n++}}
 const bench=ok.filter(p=>!used.has(p.id)&&!pick.some(x=>x.id==p.id)).sort(rank).slice(0,7);
 return{gk:pick,def:sel.DEF,mid:sel.MID,fwd:sel.FWD,bench,formation:[sel.DEF.length,sel.MID.length,sel.FWD.length].join("-")};
};
AQ.pitchHtml=x=>{
 const pl=p=>`<div class="pl" data-pid="${p.id}" role="button" tabindex="0"><div class="dot ${p.st==='d'&&!x.xtra?'bad':''}">${AQ.photo(p,44)}</div>${AQ.esc(p.n)}${x.xtra?x.xtra(p):""}</div>`;
 const row=(a,lab)=>`<div class="row" ${lab?`data-line="${AQ.t(lab)}"`:""}>${a.map(pl).join("")}</div>`;
 return`<div class="pitch">${row(x.fwd,"Attack")}${row(x.mid,"Midfield")}${row(x.def,"Defence")}${row(x.gk,"Goalkeeper")}</div>`;
};
AQ.newsLinks=t=>{const q=encodeURIComponent(t.n+" football news");return`<ul><li><a target="_blank" rel="noopener" href="https://www.premierleague.com/en/news">${AQ.t("news.pl")}</a></li><li><a target="_blank" rel="noopener" href="https://www.bbc.co.uk/sport/football/premier-league">${AQ.t("news.bbc")}</a></li><li><a target="_blank" rel="noopener" href="https://news.google.com/search?q=${q}">${AQ.t("news.g",{t:AQ.esc(t.n)})}</a></li></ul>`};
AQ.playerRow=p=>`<tr class="click" data-pid="${p.id}" tabindex="0" aria-expanded="false"><td><span class="pn">${AQ.photo(p,28)}${AQ.esc(p.n)}</span></td><td>${p.p}</td><td class="n">${p.m}</td><td class="n">${p.g}</td><td class="n">${p.a}</td><td class="n">${p.tp}</td><td class="n">${AQ.money(p.c)}</td></tr>`;
AQ.playerDetail=p=>{const t=AQ.T(p.t);return`<td colspan="7"><b>${AQ.esc(p.fn)}</b> · <a href="team.html?id=${t.id}">${AQ.esc(t.n)}</a> · ${p.p} · ${AQ.money(p.c)}<br>
${AQ.t("Season:")} ${p.m} ${AQ.t("min")}, ${p.g} ${AQ.t("G")}, ${p.a} ${AQ.t("A")}, ${p.cs} ${AQ.t("Clean sheets")}, ${p.yc} ${AQ.t("Yellow")}, ${p.rc} ${AQ.t("Red")} · FPL ${p.tp} · ${AQ.t("Form")} ${p.f} · ${AQ.t("owned by {n}% of FPL managers",{n:p.sel})} · ICT ${p.ict}<br>
${AQ.t("Last 4 gameweeks:")} ${p.rs} ${AQ.t("Starts")}, ${p.rm} ${AQ.t("minutes")} · ${AQ.t("Status:")} ${p.st==="a"?AQ.t("available"):p.news?AQ.esc(p.news):AQ.t("doubtful or unavailable")}</td>`};
AQ.bindPlayers=root=>{root.addEventListener("keydown",e=>{if(e.key!=="Enter"&&e.key!==" ")return;const el=e.target.closest("[data-pid]");if(!el)return;if(el.tagName!=="TR"&&!el.classList.contains("pl"))return;e.preventDefault();el.click()});root.addEventListener("click",e=>{const el=e.target.closest("[data-pid]");if(!el||e.target.closest("a"))return;
 const p=AQ.P(el.dataset.pid);if(el.tagName==="TR"){const nx=el.nextElementSibling;if(nx&&nx.classList.contains("detail")){nx.remove();el.setAttribute("aria-expanded","false");return}
 const tr=document.createElement("tr");tr.className="detail";tr.innerHTML=AQ.playerDetail(p);el.after(tr);el.setAttribute("aria-expanded","true")}else{const box=document.getElementById("pdetail");if(box){box.innerHTML="<div class='card'>"+AQ.playerDetail(p).replace(/^<td[^>]*>|<\/td>$/g,"")+"</div>"}}})};
AQ.settings=()=>{const box=document.querySelector(".top .in"),l=AQ_STORE.get("lang","ar"),th=AQ_STORE.get("theme","dark");
 box.insertAdjacentHTML("beforeend",`<details class="set"><summary aria-label="${AQ.esc(AQ.t("Settings"))}" title="${AQ.esc(AQ.t("Settings"))}">&#9881;</summary><div class="setp"><div class="sg"><b>${AQ.t("Language")}</b><button data-lang="ar" class="${l==="ar"?"on":""}">العربية</button><button data-lang="en" class="${l==="en"?"on":""}">English</button></div><div class="sg"><b>${AQ.t("Theme")}</b>${["dark","light","system"].map(x=>`<button data-theme-set="${x}" class="${th===x?"on":""}">${AQ.t(x[0].toUpperCase()+x.slice(1))}</button>`).join("")}</div></div></details>`);
 box.addEventListener("click",e=>{const a=e.target.closest("[data-lang]"),b=e.target.closest("[data-theme-set]");if(a){AQ_STORE.set("lang",a.dataset.lang);location.reload()}if(b){AQ_STORE.set("theme",b.dataset.themeSet);location.reload()}})};
// A snapshot older than six hours means the bake has not run: say so plainly instead of
// showing yesterday's scores as if they were today's.
// A crest or photo that 404s is dropped once, here, instead of in an inline attribute.
// (Registered on the capture phase: image errors do not bubble.)
if(!window.aqImgFail){window.aqImgFail=1;document.addEventListener("error",e=>{
 const t=e.target;if(t&&t.tagName==="IMG"&&!t.dataset.keep)t.remove();
},true)}
AQ.staleBanner=()=>{
 const D=window.AQ&&AQ.D;if(!D||!D.updated||document.querySelector(".stale-bar"))return;
 const iso=String(D.updated).replace(/\s*UTC$/,"").replace(" ","T")+"Z",d=new Date(iso);
 if(isNaN(d))return;
 const hours=(Date.now()-d.getTime())/3600000;if(hours<6)return;
 const t=d.toLocaleString(AQ_LOC(),{day:"numeric",month:"short",hour:"numeric",minute:"2-digit"});
 const ar=AQ_I18N.lang()==="ar";
 const el=document.createElement("div");
 el.className="offb stale-bar";el.setAttribute("role","status");
 el.textContent=ar?`البيانات آخر تحديث ${t} - منذ أكثر من ست ساعات، وقد تنقص نتائج اليوم.`:`Data last updated ${t} - more than six hours ago, so today's scores may be missing.`;
 document.body.insertBefore(el,document.body.firstChild);
};
AQ.layout=(active)=>{
 const links=[["index.html",AQ.t("nav.home")],["leagues.html",AQ.t("nav.leagues")],["favourites.html",AQ.t("nav.fav")]];
 document.body.insertAdjacentHTML("afterbegin",`<header class="top"><div class="in"><a class="brand" href="index.html" aria-label="Aquila Stats"><img src="img/wordmark-cream.png" alt="Aquila" class="wm"></a><nav class="main">${links.map(l=>`<a href="${l[0]}" class="${l[0]===active?"on":""}">${l[1]}</a>`).join("")}</nav></div></header>`);
 const PG0=(location.pathname.split("/").pop()||"index.html");
 const PG=["matches.html","match.html","team.html","player.html","favourites.html"].includes(PG0)?"matches.html":PG0;
 const IC={"index.html":'<path d="M4 11.2L12 4.2l8 7"/><path d="M6.4 10.4v9.4h11.2v-9.4"/>',"matches.html":'<rect x="3.2" y="4.6" width="17.6" height="15.8" rx="3.4"/><path d="M8 3v3.4M16 3v3.4M3.2 10h17.6"/>',"favourites.html":'<path d="M12 4.2l2.4 5 5.4.7-3.9 3.7 1 5.3-4.9-2.7-4.9 2.7 1-5.3L4.2 9.9l5.4-.7z"/>',"leagues.html":'<path d="M8 4h8v4.2a4 4 0 01-8 0z"/><path d="M8 4.6H5.4a2.6 2.6 0 002.6 4.2M16 4.6h2.6a2.6 2.6 0 01-2.6 4.2"/><path d="M12 12.4v4.2M8.6 20.4h6.8M9.6 16.6h4.8l.4 3.8H9.2z"/>',"table.html":'<path d="M4 6.5h16M4 12h16M4 17.5h16"/>',"quiz.html":'<circle cx="12" cy="12" r="9"/><path d="M9.6 9.4a2.5 2.5 0 015 0c0 1.6-2.5 1.9-2.5 3.6M12 16.8h.01"/>',"about.html":'<ellipse cx="12" cy="6.2" rx="6.8" ry="2.9"/><path d="M5.2 6.2v5.8c0 1.6 3 2.9 6.8 2.9s6.8-1.3 6.8-2.9V6.2"/><path d="M5.2 12v5.8c0 1.6 3 2.9 6.8 2.9s6.8-1.3 6.8-2.9V12"/>'};
 document.body.insertAdjacentHTML("beforeend",`<nav class="tabbar" aria-label="Sections">`+links.map(l=>`<a href="${l[0]}"${l[0]===PG?' class="on" aria-current="page"':''}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${IC[l[0]]||""}</svg><span>${l[1]}</span></a>`).join("")+`</nav>`);
 const TB=document.querySelector(".tabbar"),ON=TB&&TB.querySelector("a.on");
 if(ON){const ind=document.createElement("i");ind.className="ind";TB.appendChild(ind);
  const place=()=>{ind.style.width=ON.offsetWidth+"px";ind.style.transform="translateX("+ON.offsetLeft+"px)"};
  place();addEventListener("resize",place);addEventListener("orientationchange",place)}
 AQ.settings();
 const TABS=["index.html","leagues.html","favourites.html"];
 if(!TABS.includes(PG0)){
  const box=document.querySelector(".top .in");
  if(box&&!box.querySelector(".backbtn")){
   const chev=document.documentElement.dir==="rtl"?"\u203a":"\u2039";
   box.insertAdjacentHTML("afterbegin",`<button class="backbtn" aria-label="${AQ.esc(AQ.t("Back"))}">${chev}</button>`);
   box.querySelector(".backbtn").addEventListener("click",()=>{if(history.length>1&&document.referrer)history.back();else location.href="index.html"});
  }
 }
 const ob=()=>{let b=document.getElementById("offb");if(!navigator.onLine){if(!b){document.body.insertAdjacentHTML("afterbegin",`<div id="offb" class="offb" role="status">${AQ.t("offline.banner")}</div>`)}}else if(b)b.remove()};
 ob();addEventListener("online",ob);addEventListener("offline",ob);
 if("serviceWorker" in navigator&&/^https?:$/.test(location.protocol))addEventListener("load",()=>navigator.serviceWorker.register("sw.js").catch(()=>{}));
AQ._s=document.createElement("script");AQ._s.src="js/search.js";document.body.appendChild(AQ._s);
 // Owner instruction: no Israeli competitions, clubs, crests or player names on
// this site. Competitions are excluded by country in tools/discover_leagues.py.
// Clubs are identified by the country code the feed puts in its own team slug
// (the bake stores it as "cy"), so the check survives language and does not rely
// on a name. Players are identified by the nationality the feed carries ("nat"),
// which it has for about four in five squad players; where the feed carries no
// nationality there is nothing to check against and the player stays visible.
// Nothing is ever removed from a table: the row and every number stay, only the
// name, the crest and the link are replaced.
// Identification is the country code the feed puts in its own team slug, plus the
// id list data/excluded.js generates. There are deliberately no club-name
// patterns here: nothing read them, and naming the clubs in page source would
// publish exactly what the rest of this design keeps out of the shipped files.
window.AQ_EXCLUDED={countries:["Israel"],nationalities:["Israel"],clubIds:[]};
(function(){
 var ids=null;
 AQ.excludedClubIds=function(){
  if(ids)return ids;
  ids=new Set((AQ_EXCLUDED.clubIds||[]).map(String));
  var gen=window.AQ_EXCLUDED_DATA||{};
  Object.keys(gen.clubs||{}).forEach(function(id){ids.add(String(id))});
  var ctry=AQ_EXCLUDED.countries||[];
  Object.keys(window.AQ_LEAGUES||{}).forEach(function(c){
   var t=(window.AQ_LEAGUES[c]||{}).teams||{};
   Object.keys(t).forEach(function(id){var cy=t[id]&&t[id].cy;if(cy&&ctry.indexOf(cy)>=0)ids.add(String(id))});
  });
  return ids;
 };
 AQ.excludedClub=id=>AQ.excludedClubIds().has(String(id));
 AQ.crestOK=id=>!AQ.excludedClub(id);
 AQ.excludedPlayer=nat=>!!nat&&(AQ_EXCLUDED.nationalities||[]).indexOf(nat)>=0;
 AQ.excludedPlayerId=id=>!!((window.AQ_EXCLUDED_DATA||{}).players||{})[String(id)];
 AQ.tName=(id,name)=>AQ.excludedClub(id)?AQ.t("unk.team"):(name==null?((AQ.T(id)||{}).n||""):name);
 AQ.pName=(nat,name,id)=>AQ.excludedPlayer(nat)||AQ.excludedPlayerId(id)?AQ.t("unk.player"):(name||"");
/* A row the build masked carries x:1 and no name. The owner's rule is that an
   excluded player shows as Unknown player, so every card reads the name here
   rather than off p.n, and a row the feed gave no name for still disappears. */
AQ.plName=p=>p&&p.x?AQ.t("unk.player"):((p&&p.n)||"");
AQ.plFull=p=>p&&p.x?AQ.t("unk.player"):((p&&(p.fn||p.n))||"");
 var sweep=function(){
  var bad=AQ.excludedClubIds();
  if(!bad.size)return;
  document.querySelectorAll("img").forEach(function(im){
   var m=/img\/crests\/(\d+)\.png/.exec(im.getAttribute("src")||"");
   if(m&&bad.has(m[1])){var box=im.closest(".bdg")||im;if(box.parentNode)box.parentNode.removeChild(box)}
  });
  var names={};
  Object.keys(window.AQ_LEAGUES||{}).forEach(function(c){
   var tt=(window.AQ_LEAGUES[c]||{}).teams||{};
   Object.keys(tt).forEach(function(id){if(bad.has(String(id))){var e=tt[id]||{};[e.n,e.ar].forEach(function(n){if(n)names[n]=1})}});
  });
  if(Object.keys(names).length&&window.NodeFilter){
   var w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT,null),n;
   while((n=w.nextNode())){var v=n.nodeValue;if(!v)continue;var tv=v.trim();if(names[tv])n.nodeValue=v.replace(tv,AQ.t("unk.team"))}
  }
  document.querySelectorAll('a[href*="club.html"]').forEach(function(a){
   var m=/[?&]id=(\d+)/.exec(a.getAttribute("href")||"");
   if(m&&bad.has(m[1])){var sp=document.createElement("span");sp.innerHTML=a.innerHTML;if(a.parentNode)a.parentNode.replaceChild(sp,a)}
  });
 };
 if(document.readyState!=="loading")sweep();else addEventListener("DOMContentLoaded",sweep);
 if(window.MutationObserver)new MutationObserver(sweep).observe(document.documentElement,{childList:true,subtree:true});
})();
AQ.src=t=>{const e=document.getElementById("fsrc");if(e)e.textContent=t};
 // The footer names the feed the page on screen actually came from.
 (function(){var n=0,t=setInterval(function(){
  n++;var q=new URLSearchParams(location.search),code=q.get("c")||q.get("l");
  var done=function(){clearInterval(t)};
  if(location.pathname.indexOf("egypt")>=0){AQ.src(AQ.t("wiki.feed")+" \u00b7 "+AQ.t("not.live"));return done()}
  if(!code||code==="pl"){return done()}
  var ix=(window.AQ_LEAGUE_INDEX||[]).filter(function(x){return x.code===code})[0];
  if(ix){AQ.src(AQ.t("espn.feed")+" \u00b7 "+AQ.t("snapshot.at")+" "+ix.updated+" \u00b7 "+AQ.t("not.live"));return done()}
  if(n>25)done();
 },120)})(); // AQ_SRC_SET

 document.body.insertAdjacentHTML("beforeend",`<footer><div class="in"><img src="img/wordmark-cream.png" alt="Aquila" class="fwm"><br><span id="fsrc">${AQ.t("footer",{d:"\u2066"+AQ.esc(D.updated)+"\u2069",g:D.gw})}</span> <a href="about.html">${AQ.t("nav.data")}</a> · <a href="quiz.html">${AQ.t("nav.quiz")}</a> · <a href="favourites.html">${AQ.t("t.fav")}</a> · <a href="links.html">${AQ.t("brand")}</a>. ${AQ.t("footer2")}</div></footer>`);
 AQ.staleBanner();
};
AQ.fxRow=(f,i)=>{
 const h=AQ.T(f.h),a=AQ.T(f.a),s=AQ.status(f),pl=s.k==="ft"||s.k==="live";
 const win=pl?(f.hs>f.as?"h":f.as>f.hs?"a":""):"";
 const st=s.k==="live"?`<b class="lv">${s.label}</b>`:s.k==="ft"?"<b>FT</b>":s.k==="pp"?"<b>PP</b>":`<b>${f.ko?AQ.timeLocal(f.ko):"TBC"}</b>`;
 return`<a class="fx" href="match.html?id=${f.id}" style="--i:${i||0}"><span class="fxst"${s.note?` title="${AQ.esc(s.note)}"`:""}>${st}</span><span class="fxt"><span class="fxr${win==="a"?" dim":""}">${AQ.badge(h.id,22)}<bdi class="nm">${AQ.esc(AQ.cnm(h))}</bdi>${pl?`<b class="gl">${f.hs==null?"-":f.hs}</b>`:""}</span><span class="fxr${win==="h"?" dim":""}">${AQ.badge(a.id,22)}<bdi class="nm">${AQ.esc(AQ.cnm(a))}</bdi>${pl?`<b class="gl">${f.as==null?"-":f.as}</b>`:""}</span></span></a>`;
};

AQ.teamStats=tid=>{const o={h:{p:0,w:0,d:0,l:0,gf:0,ga:0},a:{p:0,w:0,d:0,l:0,gf:0,ga:0},cs:0,fts:0};
 AQ.teamFixtures(tid).filter(AQ.played).forEach(f=>{const s=f.h==tid?"h":"a",my=s==="h"?f.hs:f.as,op=s==="h"?f.as:f.hs,r=o[s];r.p++;r.gf+=my;r.ga+=op;if(my>op)r.w++;else if(my<op)r.l++;else r.d++;if(op===0)o.cs++;if(my===0)o.fts++});return o};
AQ.zone=pos=>{const Z=(window.AQ_CONFIG&&AQ_CONFIG.ZONES)||[];for(const z of Z)if(pos>=z.from&&pos<=z.to)return z;return null};
AQ.followBtn=(kind,id)=>{const on=AQ_FAV.has(kind,id);return`<button class="btn ghost follow${on?" on":""}" data-follow="${kind}:${id}" aria-pressed="${on}">${on?AQ.t("Following"):AQ.t("Follow")}</button>`};
document.addEventListener("click",e=>{const b=e.target.closest("[data-follow]");if(!b)return;const[k,i]=b.dataset.follow.split(":");const on=AQ_FAV.toggle(k,i);b.classList.toggle("on",on);b.setAttribute("aria-pressed",on);b.textContent=on?AQ.t("Following"):AQ.t("Follow")});
/* The squad tab's card: the ESPN roster row, with the FPL numbers when the
   player is in the pool. A roster row with no pool row shows no numbers rather
   than dropping out of the squad, and a roster row is a link to the club player
   page because it has no FPL id to open player.html with. */
AQ.plCard=(r,teamId,code)=>{
 const has=r.f!=null;
 const href=has?`player.html?id=${r.f}`:`p.html?c=${code}&t=${teamId}&a=${r.id}`;
 const nm=r.x===1?AQ.t("unk.player"):(r.n||"");
 const nums=has?`<span class="pcs"><b>${r.g||0}</b><small>${AQ.t("G")}</small></span><span class="pcs"><b>${r.a||0}</b><small>${AQ.t("A")}</small></span><span class="pcs"><b>${r.m||0}</b><small>${AQ.t("Min")}</small></span>`
   :`<span class="pcs pcs-na" title="${AQ.t("No Fantasy Premier League row for this player.")}"><b>-</b><small>${AQ.t("G")}</small></span><span class="pcs pcs-na"><b>-</b><small>${AQ.t("A")}</small></span><span class="pcs pcs-na"><b>-</b><small>${AQ.t("Min")}</small></span>`;
 const ph=has?AQ.photo(AQ.P(r.f),56):`<span class="ph2" aria-hidden="true">${AQ.esc((nm||"?").slice(0,1))}</span>`;
 return `<a class="pc" href="${href}">${ph}<span class="pcn"><b>${AQ.esc(nm)}</b><small>${r.num?"#"+r.num+" · ":""}${r.pos||""}</small></span>${nums}</a>`;
};
AQ.playerCard=p=>`<a class="pc" href="player.html?id=${p.id}">${AQ.photo(p,56)}<span class="pcn"><b>${AQ.esc(AQ.plName(p))}</b><small>${p.sn?"#"+AQ.esc(p.sn)+" · ":""}${p.p}</small></span><span class="pcs"><b>${p.g}</b><small>${AQ.t("G")}</small></span><span class="pcs"><b>${p.a}</b><small>${AQ.t("A")}</small></span><span class="pcs"><b>${p.m}</b><small>${AQ.t("Min")}</small></span></a>`;

// ---- Per-gameweek detail files, loaded only when a page needs them ----
AQ._gw={};
AQ.loadGw=n=>new Promise(res=>{if(!n)return res(null);if(AQ._gw[n])return res(AQ._gw[n]);const s=document.createElement("script");s.src="data/gw/"+n+".js";
 s.onload=()=>{const g=(window.AQ_GW||{})[n];AQ._gw[n]=g||null;if(g)Object.keys(g.fx).forEach(id=>{const f=AQ.fixture(id);if(f&&!f.st)f.st=g.fx[id].st});res(g||null)};s.onerror=()=>res(null);document.head.appendChild(s)});
AQ.pstat=(fid,pid)=>{const f=AQ.fixture(fid),g=f&&AQ._gw[f.gw],r=g&&g.fx[fid]&&g.fx[fid].p[pid];if(!r)return null;const o={};g.fields.forEach((k,i)=>o[k]=r[i]);return o};
AQ.fxPlayers=fid=>{const f=AQ.fixture(fid),g=f&&AQ._gw[f.gw];return g&&g.fx[fid]?Object.keys(g.fx[fid].p).map(id=>({p:AQ.P(id),s:AQ.pstat(fid,id)})).filter(x=>x.p):[]};

// ---- Match status, built only from the data snapshot (never a live clock) ----
AQ.t=window.AQ_T;
AQ.snap=()=>{const m=/(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d)/.exec(D.updated||"");return m?new Date(Date.UTC(+m[1],m[2]-1,+m[3],+m[4],+m[5])):new Date(0)};
AQ.ago=()=>{const n=Math.max(0,Math.round((Date.now()-AQ.snap())/60000));return n<1?AQ.t("upd.now"):n<60?AQ.t("upd.min",{n}):n<1440?AQ.t("upd.h",{n:Math.round(n/60)}):AQ.t("upd.d",{n:Math.round(n/1440)})};
AQ.status=f=>{
 if(!f.ko||!f.gw)return{k:"pp",label:AQ.t("st.pp")};
 if(f.fin)return{k:"ft",label:AQ.t("st.ft")};
 if(f.started)return{k:"live",label:f.min?f.min+"\u2032":AQ.t("st.live"),min:f.min};
 const ko=new Date(f.ko),now=Date.now(),sn=AQ.snap();
 if(ko<=sn)return{k:"wait",label:AQ.t("st.ko"),note:AQ.t("st.waitn")};
 if(now>ko.getTime()+150*60000)return{k:"wait",label:AQ.t("st.wait"),note:AQ.t("st.waitn")};
 return{k:"ns",label:AQ.t("st.ns")};
};
AQ.localDay=d=>{d=new Date(d);return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")};
AQ.timeLocal=iso=>new Date(iso).toLocaleTimeString(AQ_LOC(),{hour:"2-digit",minute:"2-digit"});
AQ.star=(tid)=>`<button class="star${AQ_FAV.has("team",tid)?" on":""}" data-team="${tid}" aria-pressed="${AQ_FAV.has("team",tid)}" aria-label="${AQ.t("fav.follow")} ${AQ.esc(AQ.T(tid).n)}"><svg viewBox="0 0 24 24" width="16" height="16"><path d="M12 2.8l2.9 6 6.5.9-4.7 4.6 1.1 6.5L12 17.7 6.2 20.8l1.1-6.5L2.6 9.7l6.5-.9z"/></svg></button>`;
AQ.matchRow=(f,i)=>{const h=AQ.T(f.h),s=AQ.status(f);return`<div class="mr ${s.k}" style="--i:${i||0}">${AQ.star(h.id)}${AQ.fxRow(f,i)}</div>`};
document.addEventListener("click",e=>{const b=e.target.closest(".star");if(!b)return;e.preventDefault();const on=AQ_FAV.toggle("team",b.dataset.team);document.querySelectorAll('.star[data-team="'+b.dataset.team+'"]').forEach(x=>{x.classList.toggle("on",on);x.setAttribute("aria-pressed",on)})});

// Scroll-in reveal and crossfade helpers. Off when the user prefers reduced motion.
const calm=!window.matchMedia||!matchMedia("(prefers-reduced-motion: reduce)").matches;
AQ.swap=el=>{if(!calm||!el)return;el.classList.remove("swap");void el.offsetWidth;el.classList.add("swap")};
if(calm&&"IntersectionObserver"in window){
 const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){e.target.classList.add("in");io.unobserve(e.target)}}),{threshold:.05,rootMargin:"0px 0px -4% 0px"});
 const SEL="main .card";
 const seen=new WeakSet();const scan=()=>document.querySelectorAll(SEL).forEach(el=>{if(seen.has(el))return;seen.add(el);el.classList.add("rv");io.observe(el)});
 document.addEventListener("DOMContentLoaded",()=>{scan();new MutationObserver(scan).observe(document.body,{childList:true,subtree:true})});
}
// ---- Page title in the current language ----
AQ.title=s=>{document.title=(AQ_I18N.lang()==="ar")?(s+" · "+AQ.t("brand")):(AQ.t("brand")+" · "+s)};

// ---- Split stat bar: two club colours, one row, reads at a glance ----
AQ.sbar=(lab,hv,av,o)=>{o=o||{};const h=o.hn!=null?+o.hn:(+hv||0),a=o.an!=null?+o.an:(+av||0),t=h+a;
 const ph=t?Math.round(h/t*100):0,fm=v=>o.fmt?o.fmt(v):v;
 return`<div class="sbr${t?"":" zero"}"><b class="hv">${fm(hv)}</b><span class="sl">${AQ.t(lab)}</span><b class="av">${fm(av)}</b><div class="st"><i class="h" style="width:${ph}%"></i><i class="a" style="width:${100-ph}%"></i></div></div>`};

// ---- Season metrics for a club, all computed from the snapshot ----
AQ.metrics=tid=>{const row=AQ.table().find(r=>r.id==tid)||{p:0,w:0,d:0,l:0,gf:0,ga:0,pts:0,pos:0},st=AQ.teamStats(tid);
 const pl=D.players.filter(p=>p.t==tid);
 const xg=pl.reduce((s,p)=>s+(+p.xg||0),0),xa=pl.reduce((s,p)=>s+(+p.xa||0),0);
 const fm=AQ.form(tid,5),fp=fm.reduce((s,r)=>s+(r==="W"?3:r==="D"?1:0),0);
 return{pos:row.pos,pts:row.pts,p:row.p,w:row.w,d:row.d,l:row.l,gf:row.gf,ga:row.ga,cs:st.cs,
  gpg:row.p?row.gf/row.p:0,cpg:row.p?row.ga/row.p:0,xgpg:row.p?xg/row.p:0,xapg:row.p?xa/row.p:0,
  form:fm,formPts:fp}};

// ---- Meetings between two clubs inside this season's snapshot ----
AQ.h2h=(a,b)=>{const list=D.fixtures.filter(f=>AQ.played(f)&&((f.h==a&&f.a==b)||(f.h==b&&f.a==a))).sort((x,y)=>(y.ko||"").localeCompare(x.ko||""));
 let w=0,d=0,l=0,gf=0,ga=0;list.forEach(f=>{const my=f.h==a?f.hs:f.as,op=f.h==a?f.as:f.hs;gf+=my;ga+=op;if(my>op)w++;else if(my<op)l++;else d++});
 return{list,w,d,l,gf,ga}};

})();
