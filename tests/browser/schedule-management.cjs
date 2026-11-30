// Inactive records are archived, with no source mutations and no dead actions.
const {chromium}=require('playwright');const assert=require('node:assert/strict');const path=require('node:path');
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});try{for(const width of [1280,390])for(const type of ['stundenplan','agenda']){
 const p=await b.newPage({viewport:{width,height:1100}});const errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.setContent('<!doctype html><style>body{margin:12px;font:14px sans-serif}ha-card{display:block}</style>');
 await p.addScriptTag({path:path.resolve(__dirname,'../../custom_components/eltern_portal_schulmanager/www/eltern-portal-schulmanager-card.js')});
 await p.evaluate(type=>{
  const record=(uid,date,more={})=>({uid,title:uid,kind:'message',date,status:'confirmed',...more});
  const child={key:'anna',name:'Anna',tasks:[],items:[],events:[],substitutions:{days:[]},timetable:[{weekday:1,lesson:'7',subject:'M',start:'13:20',end:'14:05',hidden:true,schedule_uid:'hidden-lesson'}],schedule:[
   record('ancient','2026-09-01',{details:'Originaltext',sources:[{title:'Originalquelle',url:'https://example.org/archive'}]}),
   record('yesterday','2026-11-29'),record('today','2026-11-30'),record('future','2026-12-02'),
   record('hidden-future','2026-12-02',{hidden:true}),record('cancelled','2026-12-02',{status:'cancelled'}),
   record('proposal','2026-12-02',{status:'proposed'}),record('old-proposal','2026-09-01',{status:'proposed'}),
   record('active-series','2026-09-01',{repeat_until:'2026-12-01'}),record('ended-series','2026-09-01',{repeat_until:'2026-11-29'}),
   record('expired-change','2026-09-01',{kind:'lesson_change',end:'2026-11-29'}),record('active-change','2026-09-01',{kind:'lesson_change',end:'2026-12-23'}),
   record('resume','2026-09-01',{kind:'lesson_change',effect:'resume'}),
   record('past-holiday','2026-09-01',{kind:'holiday'}),record('hidden-holiday','2026-12-24',{kind:'holiday',hidden:true})
  ]};
  window.calls=[];window.fixture={today:'2026-11-30',children:[child]};window.before=JSON.stringify(fixture.children);window.card=document.createElement('eltern-portal-schulmanager-'+type);card.setConfig({child:'anna'});card._data=fixture;card._hass={callService:async(domain,service,data)=>{calls.push({service,data});if(data.action==='restore'){const record=child.schedule.find(e=>e.uid===data.event_id)||child.timetable.find(l=>l.schedule_uid===data.event_id);record.hidden=false;}}};card._subscribe=()=>{};card._load=async()=>{};document.body.append(card);card._render();
 },type);
 const root=p.locator('eltern-portal-schulmanager-'+type);const plan=type==='agenda'?root.locator('eltern-portal-schulmanager-agenda-plan'):root;
 await plan.getByRole('button',{name:'Einträge verwalten',exact:true}).click();
 const titles=()=>plan.locator('[data-schedule-open] b').allTextContents();
 let names=await titles();assert.deepEqual(names.map(s=>s.replace(/^[^ ]+ /,'').replace(' · Vorschlag','')).sort(),['active-change','active-series','future','proposal','resume','today']);
 assert.equal(await plan.locator('[data-schedule-open]').filter({hasText:'proposal'}).count(),1);
 await plan.locator('[data-schedule-view="archive"]').focus();await p.keyboard.press('Enter');
 names=await titles();for(const title of ['ancient','yesterday','hidden-future','cancelled','old-proposal','ended-series','expired-change','hidden-holiday'])assert.ok(names.some(s=>s.endsWith(title)||s.includes(title+' · Vorschlag')),title);
 assert.equal(await plan.getByRole('button',{name:'Ja, relevant',exact:true}).count(),0);
 await plan.locator('[data-schedule-open]').filter({hasText:'ancient'}).click();assert.equal(await plan.getByRole('link',{name:'Originalquelle'}).getAttribute('href'),'https://example.org/archive');
 assert.match(await plan.locator('ha-card').innerText(),/Originaltext/);assert.equal(await plan.locator('[data-uid="ancient"][data-schedule-action]').count(),0);
 await plan.locator('[data-schedule-open]').filter({hasText:'cancelled'}).click();assert.equal(await plan.locator('[data-uid="cancelled"][data-schedule-action]').count(),0);
 assert.equal(await p.evaluate(()=>JSON.stringify(fixture.children)===before),true);assert.deepEqual(await p.evaluate(()=>calls),[]);
 await plan.locator('[data-schedule-open]').filter({hasText:'hidden-future'}).click();await plan.locator('[data-uid="hidden-future"][data-schedule-action="restore"]').click();assert.equal(await plan.locator('[data-schedule-view="active"]').getAttribute('aria-pressed'),'true');assert.ok((await titles()).some(s=>s.includes('hidden-future')));
 await plan.locator('[data-schedule-view="archive"]').click();await plan.locator('[data-uid="hidden-lesson"][data-schedule-action="restore"]').click();assert.equal(await p.evaluate(()=>fixture.children[0].timetable[0].hidden),false);
 await plan.evaluate(el=>{el._data.today='2026-12-01';el._render();});assert.ok(!(await titles()).some(s=>s.endsWith('today')));await plan.locator('[data-schedule-view="archive"]').click();assert.ok((await titles()).some(s=>s.endsWith('today')));
 await plan.getByRole('button',{name:'Einträge verwalten',exact:true}).click();await plan.getByRole('button',{name:'Einträge verwalten',exact:true}).click();assert.equal(await plan.locator('[data-schedule-view="active"]').getAttribute('aria-pressed'),'true');
 await plan.evaluate(el=>{el._data.children[0].schedule_options={messages:false,holidays:true};el._render();});assert.equal((await titles()).length,0);await plan.locator('[data-schedule-view="archive"]').click();assert.ok((await titles()).some(s=>s.endsWith('future')));
 assert.deepEqual(errors,[]);assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);await p.close();console.log(`PASS management archive ${type} ${width}px: inactive/active split, historical sources, restore, rollover and keyboard`);
}}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
