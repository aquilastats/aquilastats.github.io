/* Browser-only storage: favourites, recent searches, language, theme. No server, no account. */
(function(){
const mem={};
const S={
 get(k,d){try{const v=localStorage.getItem("aq."+k);return v==null?d:JSON.parse(v)}catch(e){return k in mem?mem[k]:d}},
 set(k,v){try{localStorage.setItem("aq."+k,JSON.stringify(v))}catch(e){mem[k]=v}}
};
/* Numeric ids stay numbers (a club, a player); competition codes such as "eng.1" are strings
   and stay strings, so one favourite store serves both without the page coercing either. */
const norm=id=>/^-?\d+$/.test(String(id))?+id:String(id);
const same=(a,b)=>String(a)===String(b);
const fav={
 list(kind){return S.get("fav."+kind,[])},
 has(kind,id){return fav.list(kind).some(x=>same(x,id))},
 toggle(kind,id){const v=norm(id),was=fav.has(kind,v);
  const a=fav.list(kind).filter(x=>!same(x,v));
  S.set("fav."+kind,was?a:a.concat(v));
  document.dispatchEvent(new CustomEvent("aq-fav",{detail:{kind,id:v,on:!was}}));
  return !was},
 clear(kind){S.set("fav."+kind,[]);document.dispatchEvent(new CustomEvent("aq-fav",{detail:{kind,on:false}}))}
};
window.AQ_STORE=S;window.AQ_FAV=fav;
})();
