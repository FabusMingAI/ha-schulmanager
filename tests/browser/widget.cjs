// Exercise the real weekly grid, including a delayed HA response and in-app navigation.
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const path=require("node:path");
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||"/usr/bin/chromium",args:["--no-sandbox"]});
 try{
  for(const tag of ["agenda","stundenplan"]){
   const page=await browser.newPage({viewport:{width:390,height:844}});
   const errors=[];
   page.on("pageerror",e=>errors.push(e.message));
   await page.route("https://ha.example.test/**",r=>r.fulfill({contentType:"text/html",body:"<body></body>"}));
   await page.goto("https://ha.example.test/dashboard-schule/0?keep=yes&sm_child=beta&sm_week=2026-12-14#x");
   await page.addScriptTag({path:path.resolve(__dirname,"../../custom_components/eltern_portal_schulmanager/www/eltern-portal-schulmanager-card.js")});
   await page.evaluate(tag=>{
    const data={today:"2026-12-19",children:["alpha","beta"].map(key=>({key,name:key,timetable:[{weekday:1,lesson:1,subject:"M",start:"08:00",end:"08:45"}],events:[],tasks:[],items:[],schedule:[],substitutions:{days:[]}}))};
    const card=document.createElement("eltern-portal-schulmanager-"+tag);
    card.setConfig({view:"day"});
    document.body.append(card);
    card.hass={callWS:async()=>data,connection:{subscribeMessage:async()=>()=>{}}};
    window.card=card;
   },tag);
   await page.waitForFunction(()=>!location.search.includes("sm_week"),null,{timeout:3000}).catch(()=>{throw Error(JSON.stringify(errors))});
   assert(page.url().endsWith("?keep=yes#x"));
   const grid=()=>page.evaluate(()=>{const p=card._planCards?.get("beta")||card;return [p._wkOff.beta,p._isWeek("beta"),p.shadowRoot.textContent.includes("KW 51")]});
   assert.deepEqual(await grid(),[-1,true,true]);
   const navigate=async query=>page.evaluate(q=>{history.pushState({},"","?"+q);window.dispatchEvent(new Event("location-changed"))},query);
   for(const q of ["sm_child=other&sm_week=2026-12-28","sm_child=beta&sm_week=2026-12-29","sm_child=beta&sm_week=2026-02-30"]){
    await navigate(q);assert.deepEqual(await grid(),[-1,true,true]);
   }
   await navigate("sm_child=beta&sm_week=2027-01-04");
   assert.deepEqual(await grid(),[2,true,false]);
   assert.deepEqual(errors,[]);
   await page.close();
   console.log(tag+" weekly navigation OK");
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
