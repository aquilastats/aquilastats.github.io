// Local test helper, same behaviour as worker.js. Run: node proxy/dev-proxy.js  (listens on :8787)
const http=require("http"),https=require("https");
const ok=[/^\/api\/bootstrap-static\/$/,/^\/api\/fixtures\/$/,/^\/api\/event\/\d{1,2}\/live\/$/,/^\/api\/element-summary\/\d{1,4}\/$/];
http.createServer((q,r)=>{const u=new URL(q.url,"http://x"),h={"access-control-allow-origin":"*"};
 if(!ok.some(x=>x.test(u.pathname))){r.writeHead(404,h);return r.end("not found")}
 https.get("https://fantasy.premierleague.com"+u.pathname+u.search,{headers:{"user-agent":"aquila-dev-proxy"}},p=>{r.writeHead(p.statusCode,{...h,"content-type":"application/json"});p.pipe(r)}).on("error",()=>{r.writeHead(502,h);r.end()});
}).listen(8787,()=>console.log("dev proxy on :8787"));
