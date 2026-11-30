// Temporary cancellations use lesson identity, original source and bounded dates.
const {chromium}=require('playwright');const assert=require('node:assert/strict');const path=require('node:path');
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});try{for(const width of [1280,390]){
 const p=await b.newPage({viewport:{width,height:1100}});p.setDefaultTimeout(10000);const errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.setContent('<!doctype html><style>body{margin:12px;font:14px sans-serif;--primary-color:#03a9f4;--primary-text-color:#eee;--secondary-text-color:#aaa;--divider-color:#444;--card-background-color:#222;--secondary-background-color:#333;color:#eee;background:#111}ha-card{display:block}</style>');
 await p.addScriptTag({path:path.resolve(__dirname,'../../custom_components/eltern_portal_schulmanager/www/eltern-portal-schulmanager-card.js')});
 await p.evaluate(()=>{
  window.calls=[];const timetable=[{weekday:3,lesson:'2',subject:'L',schedule_uid:'regular',start:'08:45',end:'09:30',room:'101'}, {weekday:3,lesson:'7',subject:'LInt',schedule_uid:'intensive',start:'13:20',end:'14:05',room:'102'}, {weekday:3,lesson:'7',subject:'L',schedule_uid:'parallel-regular',start:'13:20',end:'14:05',room:'103'}];
  const sources=[{item_uid:'source',title:'Keine Latein-Intensivierung bis zu den Weihnachtsferien',url:'https://example.org/cancellation'}];
  const change={uid:'change',kind:'lesson_change',effect:'cancel',date:'2026-11-28',end:'2026-12-23',status:'confirmed',lesson_uids:['intensive'],subjects:['LInt'],sources,details:'Die Lateinintensivierung in der 9d wird bis zu den Weihnachtsferien pausiert.'};
  window.child={key:'erika',name:'Erika',classname:'9d',timetable,events:[],schedule:[change],substitutions:{available:true,days:[]},schedule_options:{messages:true,holidays:true}};
  window.fixture={today:'2026-11-28',children:[child]};
  function update(){child.substitutions.days=change.status==='confirmed'&&!change.hidden&&child.schedule_options.messages?['2026-12-02','2026-12-09','2026-12-16','2026-12-23'].filter(d=>d>=change.date&&d<=change.end).map(date=>({date,entries:[{uid:'cancel-'+date,lesson:'7',lesson_uid:'intensive',subject:'LInt',kind:'entfall',lesson_change_uid:'change',sources,info:'Unterrichtspause bis 23.12.2026'}]})):[];}
  update();window.card=document.createElement('eltern-portal-schulmanager-stundenplan');card.setConfig({child:'erika',view:'week'});document.body.append(card);
  card.hass={connection:{subscribeMessage:async()=>()=>{}},callWS:async msg=>msg.type.endsWith('/data')?structuredClone(fixture):{},callService:async(domain,service,data)=>{
   calls.push({service,data});if(service==='timetable_entry'){if(data.action==='confirm'){Object.assign(change,{status:'confirmed',date:data.start,end:data.end,lesson_uids:data.lesson_uids});}else change.hidden=data.action==='hide';}
   if(service==='timetable_options')Object.assign(child.schedule_options,data);update();
  }};
 });
 const card=p.locator('eltern-portal-schulmanager-stundenplan');await card.locator('.wk').waitFor();assert.equal(await card.locator('.wk .chg-entfall').count(),1);assert.equal(await card.locator('.schedule-all-day').count(),0);
 const lesson=card.locator('[data-date="2026-12-02"][data-lesson="7"]');await lesson.click();await card.locator('.les.entfall').waitFor();assert.equal(await card.locator('.les.entfall').count(),1);assert.equal(await card.locator('.les[data-daylesson="2"]').evaluate(e=>e.classList.contains('entfall')),false);assert.equal(await card.locator('.les[data-daylesson="7"]').nth(1).evaluate(e=>e.classList.contains('entfall')),false);
 const link=card.getByRole('link',{name:'Keine Latein-Intensivierung bis zu den Weihnachtsferien',exact:true});assert.equal(await link.getAttribute('href'),'https://example.org/cancellation');
 await card.getByRole('button',{name:'Unterrichtsänderung entfernen',exact:true}).click();assert.equal(await card.locator('.les.entfall').count(),0);assert.equal(await p.evaluate(()=>child.timetable.length),3);
 await card.getByRole('button',{name:'Einträge verwalten',exact:true}).click();await card.locator('[data-schedule-view="archive"]').click();await card.locator('[data-schedule-open]').first().click();await card.getByRole('button',{name:'Wiederherstellen',exact:true}).click();assert.equal(await card.locator('.les.entfall').count(),1);
 await card.getByRole('button',{name:'Zur Wochenansicht'}).click();
 await p.evaluate(async()=>{const change=child.schedule[0];Object.assign(change,{status:'proposed',end:null,needs_period:true,hidden:false});child.substitutions.days=[];await card._load();});
 assert.equal(await card.locator('.wk .chg-entfall').count(),0);await card.getByRole('button',{name:'Unterrichtsänderung übernehmen',exact:true}).click();assert.equal(await p.evaluate(()=>calls.filter(c=>c.data.action==='confirm').length),0);
 await card.getByLabel('Unterrichtsänderung ab',{exact:true}).fill('2026-11-30');await card.getByLabel('Unterrichtsänderung bis',{exact:true}).fill('2026-12-18');
 await card.getByRole('button',{name:'Unterrichtsänderung übernehmen',exact:true}).click();await card.locator('.wk .chg-entfall').waitFor();assert.deepEqual(await p.evaluate(()=>calls.find(c=>c.data.action==='confirm').data),{child:'erika',event_id:'change',action:'confirm',start:'2026-11-30',end:'2026-12-18',lesson_uids:['intensive']});
 // At a later week the original lessons remain, with no cancellation decoration.
 await p.evaluate(()=>{card._wkOff={erika:6};card._render();});assert.equal(await card.locator('.wk .chg-entfall').count(),0);assert.ok(await card.locator('.wk [data-lesson="7"]').count());
 assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);assert.deepEqual(errors,[]);await p.close();console.log(`PASS message lesson changes ${width}px: exact lesson, source, remove/restore, date confirmation, expiry and overflow`);
}}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
