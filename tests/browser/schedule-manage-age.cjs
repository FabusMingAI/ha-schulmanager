// A bounded management list must keep the cutoff inclusive and preserve history.
const {chromium}=require('playwright');const assert=require('node:assert/strict');const path=require('node:path');
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});try{for(const width of [1280,390])for(const type of ['stundenplan','agenda']){
 const p=await b.newPage({viewport:{width,height:1100}});const errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.setContent('<!doctype html><style>body{margin:12px;font:14px sans-serif}ha-card{display:block}</style>');
 await p.addScriptTag({path:path.resolve(__dirname,'../../custom_components/eltern_portal_schulmanager/www/eltern-portal-schulmanager-card.js')});
 await p.evaluate(type=>{
  const record=(uid,date,more={})=>({uid,title:uid,kind:'message',date,hidden:true,status:'confirmed',...more});
  const child={key:'anna',name:'Anna',tasks:[],items:[],events:[],substitutions:{days:[]},timetable:[{weekday:1,lesson:'7',subject:'M',start:'13:20',end:'14:05',hidden:true,schedule_uid:'hidden-lesson'}],schedule:[
   record('expired','2026-10-29'),record('boundary','2026-10-30'),record('recent','2026-11-28'),record('future','2026-12-02',{sources:[{sent:'2025-01-01'}]}),
   record('old-proposal','2026-09-01',{status:'proposed',hidden:false}),record('ended-series','2026-09-01',{repeat_until:'2026-10-29'}),
   record('active-series','2026-09-01',{repeat_until:'2026-12-01'}),record('span-boundary','2026-10-01',{end:'2026-10-30'}),
   record('expired-change','2026-09-01',{kind:'lesson_change',end:'2026-10-29'}),record('active-change','2026-09-01',{kind:'lesson_change',hidden:false,end:'2026-12-23'})
  ]};
  window.calls=[];window.fixture={today:'2026-11-29',children:[child]};window.before=JSON.stringify(fixture.children);window.card=document.createElement('eltern-portal-schulmanager-'+type);card.setConfig({child:'anna'});card._data=fixture;card._hass={callService:async(domain,service,data)=>{calls.push({service,data})}};card._subscribe=()=>{};card._load=async()=>{};document.body.append(card);card._render();
 },type);
 const root=p.locator('eltern-portal-schulmanager-'+type);const plan=type==='agenda'?root.locator('eltern-portal-schulmanager-agenda-plan'):root;
 await plan.getByRole('button',{name:'Einträge verwalten',exact:true}).click();const text=await plan.locator('ha-card').innerText();
 for(const title of ['expired','old-proposal','ended-series','expired-change'])assert.doesNotMatch(text,new RegExp(title));
 for(const title of ['boundary','recent','future','active-series','span-boundary','active-change'])assert.ok(text.includes(title),title);
 assert.equal(await plan.locator('[data-uid="hidden-lesson"][data-schedule-action="restore"]').count(),1);assert.match(text,/Mathematik.*Mo.*Stunde 7/);
 // The next day moves the boundary forward, including multi-day end dates.
 await plan.evaluate(el=>{el._data.today='2026-11-30';el._render();});const next=await plan.locator('ha-card').innerText();assert.doesNotMatch(next,/boundary/);assert.match(next,/recent/);
 assert.equal(await p.evaluate(()=>JSON.stringify(fixture.children)===before),true);await plan.locator('[data-uid="hidden-lesson"][data-schedule-action="restore"]').click();assert.deepEqual(await p.evaluate(()=>calls.at(-1)),{service:"timetable_entry",data:{child:"anna",event_id:"hidden-lesson",action:"restore"}});assert.deepEqual(errors,[]);
 assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);await p.close();console.log(`PASS managed-entry age ${type} ${width}px: cutoff, rollover, series, changes and retained history`);
}}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
