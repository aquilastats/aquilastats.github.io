/* Runs in <head> before first paint: language direction and theme, so nothing flashes. */
(function(){var g=function(k,d){try{var v=localStorage.getItem("aq."+k);return v==null?d:JSON.parse(v)}catch(e){return d}};
var q=new URLSearchParams(location.search);["lang","theme"].forEach(function(k){var v=q.get(k);if(v&&/^(ar|en|dark|light|system)$/.test(v)){try{localStorage.setItem("aq."+k,JSON.stringify(v))}catch(e){}}});
var l=g("lang","ar"),t=g("theme","light"),h=document.documentElement;
if(t==="system")t=window.matchMedia&&matchMedia("(prefers-color-scheme: light)").matches?"light":"dark";
h.lang=l;h.dir=l==="ar"?"rtl":"ltr";h.setAttribute("data-theme",t)})();
