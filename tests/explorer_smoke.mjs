import {spawn} from "node:child_process";
import {mkdtemp,readFile,writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {createServer} from "node:http";
import assert from "node:assert/strict";
if (!process.argv[2]) throw new Error("Usage: node tests/explorer_smoke.mjs /path/to/chromium");
const root=process.cwd(), dir=await mkdtemp(join(tmpdir(),"ah-explorer-"));
const types={html:"text/html",css:"text/css",js:"text/javascript",json:"application/json"};
const server=createServer(async(req,res)=>{
 const path=new URL(req.url,"http://localhost").pathname;
 const file=path==="/"?"index.html":path.slice(1);
 if(!/^(index\.html|explorer\/(app\.js|style\.css)|results\/[a-z0-9-]+\.json)$/.test(file)){res.writeHead(404).end();return;}
 try {const bytes=await readFile(join(root,file));res.writeHead(200,{"Content-Type":types[file.split(".").at(-1)]});res.end(bytes);}catch{res.writeHead(404).end();}
});
await new Promise(r=>server.listen(0,"127.0.0.1",r));
const browser=spawn(process.argv[2],["--headless","--disable-gpu","--no-first-run","--remote-debugging-port=0","--user-data-dir="+dir,"about:blank"],{stdio:"ignore"});
let ws;
try{
 let port;
 for(let i=0;i<100;i++){try{port=(await readFile(join(dir,"DevToolsActivePort"),"utf8")).split("\n")[0];break;}catch{await new Promise(r=>setTimeout(r,100));}}
 assert(port,"browser debug port");
 const tabs=await (await fetch("http://127.0.0.1:"+port+"/json")).json();
 ws=new WebSocket(tabs.find(t=>t.type==="page").webSocketDebuggerUrl);
 await new Promise((r,j)=>{ws.addEventListener("open",r,{once:true});ws.addEventListener("error",j,{once:true});});
 let id=0;const pending=new Map(),errors=[];
 ws.addEventListener("message",e=>{const m=JSON.parse(e.data);if(m.id){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(new Error(JSON.stringify(m.error))):p.resolve(m.result);}else if(m.method==="Runtime.exceptionThrown")errors.push(m.params.exceptionDetails);});
 const c=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));});
 const ev=async expression=>{const r=await c("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});assert(!r.exceptionDetails,JSON.stringify(r.exceptionDetails));return r.result.value;};
 await c("Runtime.enable");await c("Page.enable");
 await c("Emulation.setDeviceMetricsOverride",{width:1440,height:1100,deviceScaleFactor:1,mobile:false});
 await c("Page.navigate",{url:"http://127.0.0.1:"+server.address().port});
 for(let i=0;i<100;i++){if(await ev('document.querySelector("#experiments")?.getAttribute("aria-busy")==="false"'))break;await new Promise(r=>setTimeout(r,100));}
 assert.equal(await ev('document.querySelectorAll(".experiment table").length'),6);
 assert.equal(await ev('document.querySelectorAll("#matrix button").length'),132);
 assert.equal(await ev('document.querySelector("#pair h3").textContent'),"Bengali (Dhaka) → Japanese (kanji and hiragana)");
 assert(await ev('document.querySelector("#pair").textContent.includes("0.01603641%")'));
 const change=(id,v)=>ev(`(()=>{let x=document.getElementById(${JSON.stringify(id)});x.value=${JSON.stringify(v)};x.dispatchEvent(new Event("change"));return true})()`);
 for(const d of ["dictionary","frequency","dictionary_segmental","frequency_segmental"]){
   await change("design",d);
   assert.equal(await ev('document.querySelectorAll("#matrix button").length'),d.startsWith("frequency")?90:132);
   for(const m of ["literal","canonical","relaxed"]){await change("mode",m);assert.equal(await ev('document.querySelectorAll("#matrix button[aria-pressed=true]").length'),1);}
 }
 await change("design","dictionary");await change("mode","canonical");await change("scale","linear");
 await ev('document.querySelector("[data-source=es][data-target=pt]").click()');
 assert(await ev('document.querySelector("#pair").textContent.includes("0.4678067%")'));
 for(const i of await ev('[...document.querySelectorAll(".experiment select")].map((_,i)=>i)')){
  await ev(`(()=>{const x=document.querySelectorAll(".experiment select")[${i}];for(const o of x.options){x.value=o.value;x.dispatchEvent(new Event("change"));}return true})()`);
 }
 assert.equal(await ev('document.querySelectorAll(".experiment table").length'),6);
 assert.equal(await ev('document.querySelectorAll(".experiment .notice").length'),6);
 assert.equal(await ev('document.documentElement.scrollWidth <= innerWidth'),true);
 const shot=async(name)=>{const r=await c("Page.captureScreenshot",{format:"png",captureBeyondViewport:false});await writeFile(join(dir,name),Buffer.from(r.data,"base64"));};
 await change("scale","sqrt");
 await shot("desktop.png");
 await ev('window.scrollTo(0,document.querySelector("#matrix-heading").getBoundingClientRect().top+scrollY-16)');
 await shot("matrix-desktop.png");
 await ev('window.scrollTo(0,document.querySelector("#history-heading").getBoundingClientRect().top+scrollY-16)');
 await shot("experiments-desktop.png");
 await c("Emulation.setEmulatedMedia",{features:[{name:"prefers-color-scheme",value:"dark"}]});
 await shot("experiments-dark.png");
 await c("Emulation.setEmulatedMedia",{features:[{name:"prefers-color-scheme",value:"light"}]});
 await c("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await ev('window.scrollTo(0,document.querySelector("#matrix-heading").getBoundingClientRect().top+scrollY-16)');
 assert.equal(await ev('document.documentElement.scrollWidth <= innerWidth'),true);
 assert.equal(await ev('document.querySelector("#matrix").scrollWidth > document.querySelector("#matrix").clientWidth'),true);
 await shot("mobile.png");
 assert.deepEqual(errors,[]);
 console.log("Browser smoke: 4 designs × 3 modes, cell selection, all experiment controls, desktop/mobile overflow, no runtime exceptions: PASS");
 console.log("QA screenshots:",dir);
}finally{ws?.close();browser.kill();server.close();}
