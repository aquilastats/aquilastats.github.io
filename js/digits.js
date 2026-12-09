/* Digits stay Western in both views (owner decision, 9 Dec 2026): the Arabic
   tables already read 14, 31, and one of the two had to lose. This file is kept
   so the script tag stays valid; it converts nothing. NO-OP. */
(function(){
 const MAP="\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669";
 const SKIP={SCRIPT:1,STYLE:1,CODE:1,PRE:1,TEXTAREA:1,INPUT:1,SELECT:1,OPTION:1};
 const isAR=()=>{try{return (window.AQ_I18N&&AQ_I18N.lang()==="ar")||(window.AQ_STORE&&AQ_STORE.get("lang","ar")==="ar")}catch(e){return false}};
 const conv=s=>s;
 /* Machine tokens, longest first. Anything that matches is copied through unchanged. */
 const MACHINE=new RegExp([
   "[A-Za-z]{2,8}-\\d{4}-\\d{2}-\\d{2}(?:[T ]\\d{2}:\\d{2}(?::\\d{2})?(?:Z|[+-]\\d{2}:?\\d{2})?)?", // FIFA-2026-12-08T12:22:48Z
   "\\d{4}-\\d{2}-\\d{2}(?:[T ]\\d{2}:\\d{2}(?::\\d{2})?(?:Z|[+-]\\d{2}:?\\d{2})?)?",               // 2026-12-08T12:22:48Z
   "\\d{4}-\\d{2}(?!\\d)",                                                                            // 2026-27 season label
   "\\d{2}:\\d{2}:\\d{2}(?:\\.\\d+)?Z?",                                                             // 12:22:48Z
   "(?:UTC|GMT)[+-]?\\d{0,4}",                                                                        // UTC+2
   "v?\\d+\\.\\d+(?:\\.\\d+)?"                                                                        // 1.0 / 3.2.1 versions
 ].join("|"),"g");
 const smart=s=>{let out="",last=0,m;MACHINE.lastIndex=0;
  while((m=MACHINE.exec(s))){out+=conv(s.slice(last,m.index))+m[0];last=m.index+m[0].length}
  return out+conv(s.slice(last))};
 const ok=n=>{const p=n.parentNode&&n.parentNode.nodeName;if(p&&SKIP[p])return false;
  if(n.parentNode&&n.parentNode.closest&&n.parentNode.closest("[data-nodigits]"))return false;
  return /[0-9]/.test(n.nodeValue)};
 const fix=n=>{if(!ok(n))return;const v=smart(n.nodeValue);if(v!==n.nodeValue)n.nodeValue=v};
 function walk(root){
  if(!root)return;
  const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,null),hits=[];let n;
  while((n=w.nextNode()))if(ok(n))hits.push(n);
  for(const t of hits)fix(t);
 }
 const run=()=>{if(isAR())walk(document.body)};
 new MutationObserver(ms=>{
  if(!isAR())return;
  for(const m of ms){
   if(m.type==="characterData"){fix(m.target)}
   else for(const nd of m.addedNodes){
    if(nd.nodeType===1)walk(nd);
    else if(nd.nodeType===3)fix(nd);
   }
  }
 }).observe(document.documentElement,{childList:true,subtree:true,characterData:true});
 document.addEventListener("DOMContentLoaded",()=>setTimeout(run,0));
 setTimeout(run,250);setTimeout(run,1200);
})();
