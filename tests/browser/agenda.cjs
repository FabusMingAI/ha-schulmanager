// Exercise the shipped unified card, using only fictional browser-local data.
const {chromium}=require('playwright');const assert=require('node:assert/strict');const path=require('node:path');
(async()=>{const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});try{for(const width of [1280,820,390]){
 const page=await browser.newPage({viewport:{width,height:1000}});page.setDefaultTimeout(10000);const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.setContent('<!doctype html><style>body{margin:12px;max-width:550px;--primary-color:#03a9f4;--primary-text-color:#eee;--secondary-text-color:#aaa;--divider-color:#444;--card-background-color:#222;--secondary-background-color:#333;color:#eee;background:#111;font:14px sans-serif}ha-card{display:block}</style>');
 await page.addScriptTag({path:path.resolve(__dirname,'agenda-fixture.js')});
 await page.addScriptTag({path:path.resolve(__dirname,'../../custom_components/eltern_portal_schulmanager/www/eltern-portal-schulmanager-card.js')});
 await page.evaluate(()=>{
  window.fixture=makeSchoolDashboardFixture();window.calls=[];window.offline=false;window.subscriptions=0;
  for(const c of fixture.children)for(const i of c.items){i.body=i.text;i.text='';i.files=0;}
  const hass={connection:{subscribeMessage:async()=>{subscriptions++;return ()=>{};}},callWS:async msg=>{
   if(msg.type.endsWith('/data')){if(offline)throw Error('offline');const d=structuredClone(fixture);if(msg.child)d.children=d.children.filter(c=>c.key===msg.child);return d;}
   if(msg.type.endsWith('/item'))return {...structuredClone(fixture.children.flatMap(c=>c.items).find(i=>i.uid===msg.item_id)),files:[]};
   if(msg.type.endsWith('/task'))return {...structuredClone(fixture.children.flatMap(c=>c.tasks).find(t=>t.id===msg.task_id)),item:null,calendar:{}};
   if(msg.type.endsWith('/event_links'))return {ics:'#ics',google:'#google'};
   return {};
  },callService:async(domain,service,data)=>{
   calls.push({service,data});
   if(service==='update_task')Object.assign(fixture.children.flatMap(c=>c.tasks).find(t=>t.id===data.task_id),data);
   if(service==='archive_event'||service==='unarchive_event')fixture.children.find(c=>c.key===data.child).events.find(e=>e.uid===data.event_id).archived=service==='archive_event';
   if(service==='mark_read'||service==='update_item')for(const c of fixture.children)for(const i of c.items)if(i.uid===data.item_id){if(service==='mark_read')i.read=data.read!==false;else{i.status=data.status;if(data.status==='erledigt')i.read=true;}}
   queueMicrotask(()=>document.querySelector('eltern-portal-schulmanager-agenda')._load(true));
  }};
  window.card=document.createElement('eltern-portal-schulmanager-agenda');card.setConfig({});document.body.append(card);card.hass=hass;
 });
 const card=page.locator('eltern-portal-schulmanager-agenda');const view=card.getByRole('combobox',{name:'Ansicht',exact:true});await card.locator('[data-ag-filter="timetable"][aria-pressed="true"]').waitFor();
 assert.equal(await card.locator('[data-ag-filter]').first().innerText(),'Stundenplan');
 await card.getByRole('button',{name:'Stundenplan',exact:true}).focus();await page.keyboard.press('Enter');
 const plans=card.locator('eltern-portal-schulmanager-agenda-plan');await plans.nth(1).locator('.wk').waitFor();assert.equal(await plans.count(),2);assert.equal(await card.locator('.ag-entry').count(),0);assert.equal(await view.isVisible(),false);
 assert.equal(await card.getByRole('button',{name:'Stundenplan',exact:true}).getAttribute('aria-pressed'),'true');
 assert.equal(await page.evaluate(()=>subscriptions),1);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
 await plans.first().getByRole('button',{name:'Woche vor',exact:true}).click();await plans.first().locator('[data-date="2026-12-07"][data-lesson="1"]').click();await plans.first().locator('.les').first().waitFor();
 await card.locator('[data-ag-filter="tasks"]').click();assert.equal(await plans.count(),0);
 await card.getByRole('button',{name:'Stundenplan',exact:true}).click();await plans.first().locator('.les').first().waitFor();assert.equal(await plans.first().locator('.wk').count(),0);
 await page.evaluate(async()=>{fixture.children[0].timetable[0].room='999';await card._load();});assert.equal(await plans.first().locator('.wk').count(),0);assert.match(await plans.first().locator('.les').first().innerText(),/999/);
 await plans.first().getByRole('button',{name:'Zur Wochenansicht'}).click();assert.match(await plans.first().locator('.wk').textContent(),/07.12./);
 assert.equal(await page.evaluate(()=>subscriptions),1);
 await card.locator('[data-ag-shortcut="unread"]').click();assert.equal(await plans.count(),0);assert.equal(await card.locator('[data-item]').count(),3);
 await view.selectOption('upcoming');
 assert.equal(await card.locator('[data-item]').count(),4);assert.equal(await card.locator('[data-ag-entry="task:max:max-trip"]').count(),1);assert.equal(await card.locator('[data-ag-entry*="max-deadline"]').count(),0);assert.equal(await card.locator('h1,.ag-note').count(),0);
 assert.ok(await card.locator('.ag-shortcuts').evaluate(e=>e.getBoundingClientRect().height)<=88);
 await card.locator('[data-ag-shortcut="tasks"]').click();assert.equal(await card.locator('[data-item],[data-ag-open]').count(),0);
 await card.locator('[data-ag-shortcut="events"]').focus();await page.keyboard.press('Enter');assert.equal(await card.locator('[data-toggle],[data-item]').count(),0);assert.equal(await card.locator('.ag-entry').count(),5);
 await card.locator('[data-ag-shortcut="unread"]').click();assert.equal(await card.locator('[data-item]').count(),3);assert.equal(await view.inputValue(),'unread');
 await card.locator('[data-item="max-ski"]').click();await card.getByRole('dialog').waitFor();assert.match(await card.getByRole('dialog').innerText(),/Liebe Eltern/);await card.locator('.close2').click();await page.waitForFunction(()=>document.querySelector('eltern-portal-schulmanager-agenda').shadowRoot.querySelectorAll('[data-item]').length===2);
 await view.selectOption('upcoming');await card.locator('[data-ag-filter="messages"]').click();assert.equal(await card.locator('[data-item]').count(),4);
 await card.locator('[data-item="max-ski"]').click();await card.getByRole('button',{name:'Erledigt',exact:true}).click();await card.getByRole('dialog').waitFor({state:'hidden'});await view.selectOption('done');assert.equal(await card.locator('[data-item="max-ski"]').count(),1);
 await card.locator('[data-item="max-ski"]').click();await card.getByRole('button',{name:'Offen',exact:true}).click();await card.locator('.close2').click();
 await card.locator('[data-ag-shortcut="tasks"]').click();await card.getByRole('button',{name:'Busfahrt bezahlen: Als erledigt markieren'}).click();assert.equal(await card.locator('[data-group="overdue"]').count(),0);
 await view.selectOption('done');await card.getByRole('button',{name:'Busfahrt bezahlen: Wieder öffnen'}).click();await card.locator('[data-ag-shortcut="tasks"]').click();assert.equal(await card.locator('[data-group="overdue"]').count(),1);
 await card.locator('[data-task="probe-undated"]').click();await card.getByRole('dialog').waitFor();await card.locator('.close2').click();
 await card.locator('[data-ag-shortcut="events"]').click();await card.locator('[data-ag-open="erika:probe-evening"]').click();await card.getByRole('link',{name:'📅 In Kalender eintragen',exact:true}).waitFor();await card.getByRole('button',{name:'Termin ausblenden',exact:true}).click();assert.equal(await card.locator('[data-ag-entry="event:erika:probe-evening"]').count(),0);
 await view.selectOption('hidden');await card.getByRole('button',{name:'Wieder anzeigen',exact:true}).click();await view.selectOption('upcoming');assert.equal(await card.locator('[data-ag-entry="event:erika:probe-evening"]').count(),1);
 await card.getByRole('button',{name:'Spätere Einträge (1)',exact:true}).click();assert.equal(await card.locator('[data-ag-entry="task:erika:probe-later"]').count(),1);
 await page.evaluate(async()=>{card.setConfig({child:'max'});await card._load();});assert.equal(await card.locator('[data-ag-entry*="erika:"]').count(),0);assert.equal(await card.locator('[data-item]').count(),2);
 await card.getByRole('button',{name:'Stundenplan',exact:true}).click();await plans.locator('.wk').waitFor();assert.equal(await plans.count(),1);assert.equal(await plans.first().evaluate(e=>e._config.child),'max');await card.locator('[data-ag-filter="all"]').click();
 await page.evaluate(async()=>{offline=true;await card._load();});assert.match(await card.getByRole('alert').innerText(),/offline/);assert.equal(await card.locator('[data-item]').count(),2);
 await page.evaluate(async()=>{offline=false;clearTimeout(card._retry);await card._load();});assert.equal(await card.getByRole('alert').count(),0);
 await page.evaluate(()=>{card._data.children[0].items[0].title='<img src=x onerror=alert(1)>';card._render();});assert.equal(await card.locator('img').count(),0);assert.match(await card.locator('ha-card').innerText(),/<img src=x/);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);assert.deepEqual(errors,[]);
 for(const config of [{},{child:'max'}]){
  await page.evaluate(config=>{const hass=card._hass;card.remove();window.card=document.createElement('eltern-portal-schulmanager-agenda');card.setConfig(config);document.body.append(card);card.hass=hass;},config);
  await plans.first().locator('.wk').waitFor();assert.equal(await plans.count(),config.child?1:2);assert.equal(await card.locator('[data-ag-filter="timetable"]').getAttribute('aria-pressed'),'true');
  await card.locator('[data-ag-filter="all"]').click();await page.evaluate(()=>card._load());assert.equal(await card.locator('[data-ag-filter="all"]').getAttribute('aria-pressed'),'true');
 }
 assert.deepEqual(errors,[]);await page.close();console.log(`PASS unified agenda ${width}px: child scope, shortcuts, filters, dedup, read/done, task complete/reopen, archive/restore, dialogs, calendar, outage, escaping, default timetable/reopen/refresh/tab/state/subscription and overflow`);
}}finally{await browser.close()}})().catch(e=>{console.error(e);process.exit(1)});
