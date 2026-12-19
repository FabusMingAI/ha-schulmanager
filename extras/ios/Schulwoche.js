// Variables used by Scriptable.
// icon-color: deep-blue; icon-glyph: calendar-alt;
// Schulwoche 0.22.0 · Scriptable · run once in the app before adding a large widget.
const KEY="ha-schulwoche.0.22"
const colors=["83C6FF","D3ACFF","85E9B3","FFBC83","F6DA75","FF99AD"]
const read=id=>Keychain.contains(id)?Keychain.get(id):""
const saved=()=>JSON.parse(read(KEY)||"null")
const demoProfile={name:"Alex",grade:"7B",key:"demo",color:colors[0]}
const days=["Mo","Di","Mi","Do","Fr"]
const pad=n=>String(n).padStart(2,"0")
const iso=d=>d.toISOString().slice(0,10)
const shift=(s,n)=>iso(new Date(Date.parse(s+"T12:00Z")+86400000*n))
function berlin(d){
 const parts=new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/Berlin",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(d)
 const get=k=>parts.find(p=>p.type===k).value
 return get("year")+"-"+get("month")+"-"+get("day")+"T"+get("hour")+":"+get("minute")
}
function monday(s){return shift(s,-((new Date(s+"T12:00Z").getUTCDay()+6)%7))}
function week(s){return 1+Math.round((Date.parse(s)-Date.parse(monday(shift(s,3).slice(0,4)+"-01-04")))/604800000)}
const fmt=s=>s.slice(8,10)+"."+s.slice(5,7)+"."
const clock=()=>berlin(new Date())

function host(value){
 const v=value.trim().replace(/\/+$/,"")
 if(!/^https:\/\/[a-z0-9.-]+(?::\d{1,5})?$/i.test(v))throw Error("HTTPS-Adresse ohne Pfad eingeben, z. B. https://ha.example.org")
 return v
}
function path(value){
 const p=value.trim()
 if(!/^\/[a-zA-Z0-9_%.-]+(?:\/[a-zA-Z0-9_%.-]+)*$/.test(p)||p.includes(".."))throw Error("Dashboard-Pfad prüfen.")
 return p
}
async function request(cfg,child){
 const r=new Request(host(cfg.host)+"/api/eltern_portal_schulmanager/widget"+(child?"?child="+encodeURIComponent(child):""))
 r.headers={Authorization:"Bearer "+cfg.token}
 r.timeoutInterval=12
 r.onRedirect=()=>null
 let value
 try{value=await r.loadString()}catch(_){throw Error("Home Assistant nicht erreichbar.")}
 const status=r.response.statusCode
 if(status===401||status===403)throw Error("Zugriff verweigert. Token und Rechte prüfen.")
 if(status!==200)throw Error("HA "+status+" · Schulmanager ab 0.22.0 und Entitäten prüfen.")
 try{return JSON.parse(value)}catch(_){throw Error("Keine gültige Antwort von Home Assistant.")}
}
const dict={Chem:"Chem",Bio:"Bio",Engl:"Engl",Franz:"F",Lat:"L",Info:"Info",D:"D",Deutsch:"D",M:"M",Mathe:"M",Mathematik:"M",E:"Engl",Englisch:"Engl",F:"F",Französisch:"F",L:"L",Latein:"L",B:"Bio",Biologie:"Bio",C:"Chem",Chemie:"Chem",Ch:"Chor",Ph:"Ph",Physik:"Ph",G:"G",Geschichte:"G",Ku:"Ku",Kunst:"Ku",Mu:"Mu",Musik:"Mu",Inf:"Info",Informatik:"Info",S:"Sport",Sm:"Sport",Sw:"Sport",Smw:"Sport",Ev:"R/E",K:"R/E",Eth:"R/E",Religion:"R/E",Ethik:"R/E",MbO:"BO",Geographie:"Geo",NuT:"NuT",Spanisch:"Sp"}
function short(s){
 const a=String(s||"?").split("/").map(v=>{
  let p=v.trim().split("_")[0],plus=/^i[A-Z]|Int|Intensiv/.test(p)
  p=p.replace(/^i(?=[A-Z])/,"").replace(/Int.*$|Ü$|\s*\(.*$/,"")
  return (dict[p]||p.slice(0,5))+(plus?"+":"")
 })
 return [...new Set(a)].join("/").replace("L/F","F/L").replace("Ph/Chem","Ph/Ch").replace("Chem/Ph","Ph/Ch")
}

function normalize(raw){
 if(!raw?.today||!Array.isArray(raw.lessons)||!raw.events||!raw.changes)throw Error("Unvollständige Schuldaten.")
 const lessons=raw.lessons.filter(l=>l.weekday>=1&&l.weekday<=5&&Number(l.lesson)>0)
  .map(l=>({wd:Number(l.weekday),n:Number(l.lesson),s:short(l.subject),uid:l.schedule_uid,start:l.start||"–",end:l.end||""}))
 if(!lessons.length)throw Error("Noch kein Wochenplan für dieses Kind.")
 const events=raw.events.map(e=>({...e,sub:e.sub?short(e.sub):""}))
 return {at:Date.now(),today:raw.today,lessons,events,known:raw.known||[],
  changes:raw.changes.map(c=>({...c,n:String(c.n||"")})),
  warn:raw.available?"":"Vertretungsplan nicht verfügbar"}
}
function covers(s,n){
 const r=s.match(/^(\d+)\s*[-–]\s*(\d+)$/)
 return r?n>=+r[1]&&n<=+r[2]:(s.match(/\d+/g)||[]).map(Number).includes(n)
}
function model(data,mon){
 const rows=[...new Set(data.lessons.map(l=>l.n))].sort((a,b)=>a-b)
 const exams=data.events.filter(e=>e.type&&e.date>=mon&&e.date<shift(mon,5)).sort((a,b)=>a.date.localeCompare(b.date))
 const cols=days.map((day,i)=>{
  const date=shift(mon,i),free=data.events.some(e=>e.free&&e.date<=date&&(date===e.date||date<e.end))
  let end="",list=rows.map(n=>{
   const l=data.lessons.find(l=>l.wd===i+1&&l.n===n)
   if(!l||free)return null
   const ch=data.changes.filter(e=>e.date===date&&covers(e.n,n)&&(!e.uid||e.uid===l.uid))
   const gone=ch.some(e=>e.kind==="entfall")
   const test=exams.find(e=>e.date===date&&(e.time?e.time>=l.start&&e.time<l.end:e.sub&&(l.s.replace("+","").replace("Ph/Ch","Ph/Chem").split("/").includes(e.sub)||l.s===e.sub)))
   if(!gone&&l.end>end)end=l.end
   const change=ch[0],tag=gone?"aus":change?(change.kind==="raum"?"Raum":"Vertr."):""
   return {...l,tag,exam:test?.type||""}
  })
  return {date,free,end,list,exams:exams.filter(e=>e.date===date)}
 })
 return {cols,exams,rows:rows.map(n=>data.lessons.find(l=>l.n===n).start)}
}
const palette={SA:"FF808C",Test:"FFB56F",Ex:"F7DA75","Vertr.":"C8ABFF",Raum:"8CDEDC",aus:"404959"}
function draw(profile,data,mon,today,offset,notice){
 const {name,grade,color:a}=profile,w="F5F8FF",g="B7C4D8",bg="111824"
 const d=new DrawContext()
 d.size=new Size(360,378);d.respectScreenScale=true;d.opaque=true
 function box(x,y,width,height,r,color){
  let p=new Path();p.addRoundedRect(new Rect(x,y,width,height),r,r);d.addPath(p);d.setFillColor(new Color("#"+color));d.fillPath()
 }
 function txt(x,y,v,size,color=w,width=54,bold=true){
  v=String(v)
  const font=Math.min(size,width/(Math.max(1,v.length)*.59))
  d.setFont(bold?Font.boldSystemFont(font):Font.systemFont(font));d.setTextColor(new Color("#"+color));d.setTextAlignedCenter()
  d.drawTextInRect(v,new Rect(x-width/2,y-font*.62,width,font*1.6))
 }
 box(0,0,360,378,0,bg);box(15,16,4,22,2,a)
 txt(64,27,name.slice(0,12),20,w,84);txt(127,28,grade.slice(0,7),13,a,38)
 txt(256,19,"KW "+week(mon)+" · "+["Vorwoche","Diese Woche","Nächste Woche","In zwei Wochen"][offset+1],12,a,180)
 txt(256,35,fmt(mon)+" – "+fmt(shift(mon,4)),12,g,155,false)
 const {cols,exams,rows}=model(data,mon)
 const unknown=data.known&&cols.some(c=>c.date>=today&&!c.free&&!data.known.includes(c.date))
 const h=224/(rows.length+.16*Math.floor((rows.length-1)/2)),pos=i=>77+h*(i+.16*Math.floor(i/2))
 txt(32,59,"Zeit",12,g)
 rows.forEach((v,i)=>txt(31,pos(i)+(h-4)/2,v,Math.min(12,h*.58),g,45,false))
 txt(31,315,"Ende",12,g)
 cols.forEach((col,j)=>{
  const x=56+j*58,mid=x+27,active=col.date===today
  if(active)box(x,47,54,26,10,a)
  txt(mid,60,days[j]+" "+col.date.slice(8),12,active?bg:w)
  if(col.exams.length)box(x+7,70,40,3,1,palette[col.exams[0].type])
  if(col.free){box(x,77,54,219,8,"203C40");txt(mid,185,"Frei",13);return}
  for(let i=0;i<rows.length;i++){
   let l=col.list[i],n=col.list[i+1],double=l&&n&&l.s===n.s&&l.tag===n.tag&&l.exam===n.exam&&l.end===n.start
   const y=pos(i),height=h*(double?2:1)-4,cy=y+height/2
   if(!l){box(x,y,54,height,6,"182130");continue}
   const status=l.tag==="aus"?"aus":l.exam||l.tag
   const color=palette[status]||["22364B","243043","203C40","312D47","22364B"][j],fg=status&&status!=="aus"?bg:w
   box(x,y,54,height,6,color)
   const label=l.tag&&l.exam&&l.tag!=="aus"?l.exam+(l.tag==="Raum"?" · R":" · V"):status==="aus"?"entfällt":status
   const sy=cy-(label?height>35?8:5:0)
   txt(mid,sy,l.s,Math.min(label&&!double?11:13,h*.54),fg,50)
   if(label)txt(mid,cy+(height>35?9:5.7),label,Math.min(double?11:9,h*.4),fg,52)
   if(status==="aus")box(mid-15,sy,30,1,0,fg)
   if(double)i++
  }
  txt(mid,315,col.end||"–",12,col.list.some(l=>l?.tag==="aus")?a:w)
 })
 box(16,330,328,1,0,"354052")
 const future=exams.filter(e=>e.date>=today),e=future[0]||exams[0]
 if(e){
  box(17,342,8,8,4,palette[e.type])
  const label={SA:"Schulaufgabe",Ex:"Ex",Test:"Test"}[e.type]
  const day=e.date===today?"heute":e.date===shift(today,1)?"morgen":fmt(e.date)
  txt(185,346,[day,e.sub,label,exams.length>1?"("+exams.length+" diese Woche)":""].filter(Boolean).join(" · "),13,w,309)
 }else txt(180,346,"Keine Prüfung im Kalender erkannt",12,g,325)
 txt(180,362,notice||data.warn||(offset<0?"Vorwoche · regulärer Plan":unknown?"Plan · Änderungen nur teilweise verfügbar":"Abgerufen "+berlin(new Date(data.at)).slice(11)+" Uhr"),10.5,notice||data.warn?"FFBB75":g,325,false)
 return d.getImage()
}

function demo(){
 const lessons=[],mon="2026-03-02",times=["08:00","08:45","09:50","10:35","11:40","12:25"]
 ;["Info Info Bio Bio D D","M M Sport Sport Mu Mu","E E Geo Geo Ku Ku","D D M M G G","L L Ph Ph E E"].forEach((col,j)=>{
  col.split(" ").forEach((v,i)=>{
   const start=times[i],t=Number(start.slice(0,2))*60+Number(start.slice(3))+45
   lessons.push({wd:j+1,n:i+1,s:short(v),start,end:pad(Math.floor(t/60))+":"+pad(t%60)})
  })
 })
 return {at:Date.now(),today:shift(mon,1),lessons,known:[],warn:"",
  events:[{date:shift(mon,2),type:"SA",sub:"Engl"},{date:shift(mon,3),type:"Test",sub:"G"},{date:shift(mon,4),type:"Ex",sub:"L"}],
  changes:[{date:shift(mon,1),kind:"entfall",n:"6"},{date:mon,n:"3-4",kind:"vertretung"}]}
}
function widget(profile,offset,data,note="",server=""){
 const mon=shift(monday(data.today),offset*7),v=new ListWidget()
 v.backgroundColor=new Color("#111824");v.setPadding(0,0,0,0)
 v.backgroundImage=draw(profile,data,mon,data.today,offset,note)
 if(profile.path)v.url="homeassistant://navigate"+path(profile.path)+"?sm_week="+mon+"&sm_child="+encodeURIComponent(profile.key)+(server?"&server="+encodeURIComponent(server):"")
 v.refreshAfterDate=new Date(Date.now()+20*60000)
 return v
}
function cacheId(cfg,profile){return KEY+"."+cfg.generation+"."+encodeURIComponent(profile.key)}
function clear(cfg){
 for(const p of cfg?.profiles||[]){
  const id=cacheId(cfg,p)
  if(Keychain.contains(id))Keychain.remove(id)
 }
 if(Keychain.contains(KEY))Keychain.remove(KEY)
}
async function live(cfg,p,offset,force=false){
 const id=cacheId(cfg,p)
 let cache
 try{cache=JSON.parse(read(id)||"null")}catch(_){}
 const age=cache?Date.now()-cache.at:Infinity
 if(!force&&age>=0&&age<300000&&cache.today===clock().slice(0,10))return widget(p,offset,cache,"",cfg.server)
 let raw
 try{raw=await request(cfg,p.key)}catch(e){
  if(e.message!=="Home Assistant nicht erreichbar."||age<0||age>86400000||cache.today!==clock().slice(0,10))throw e
  return widget(p,offset,cache,"Offline · Stand "+berlin(new Date(cache.at)).slice(11),cfg.server)
 }
 const data=normalize(raw)
 try{Keychain.set(id,JSON.stringify(data))}catch(_){}
 return widget(p,offset,data,"",cfg.server)
}
async function menu(title,items,message=""){
 const a=new Alert();a.title=title;a.message=message;items.forEach(v=>a.addAction(v));a.addCancelAction("Abbrechen");return await a.presentSheet()
}

async function setup(previous){
 const a=new Alert()
 a.title="Home Assistant"
 a.message="Eigene HTTPS-Adresse und Zugriffstoken. Speicherung im Scriptable-Schlüsselbund."
 a.addTextField("https://ha.example.org",previous?.host||"")
 a.addSecureTextField("Langlebiges Zugriffstoken","")
 a.addTextField("App-Servername (optional)",previous?.server||"")
 a.addAction("Kinder suchen");a.addCancelAction("Abbrechen")
 if(await a.presentAlert()<0)return
 const cfg={host:host(a.textFieldValue(0)),token:a.textFieldValue(1).trim(),server:a.textFieldValue(2).trim(),generation:String(Date.now())}
 if(!cfg.token)throw Error("Token fehlt.")
 const res=await request(cfg)
 if(!res.children?.length)throw Error("Kein freigegebenes Kind. Stundenplan, Vertretungen und Schulkalender aktivieren und Leserechte prüfen.")
 cfg.profiles=res.children.map((p,i)=>({...p,path:path(p.path),color:colors[i%colors.length]}))
 const confirm=await menu("Gefundene Kinder",["Speichern"],cfg.profiles.map(p=>p.name+" · "+p.grade+" → "+p.key+":0").join("\n"))
 if(confirm<0)return
 Keychain.set(KEY,JSON.stringify(cfg))
 if(previous)for(const p of previous.profiles){const id=cacheId(previous,p);if(Keychain.contains(id))Keychain.remove(id)}
 await choose(cfg)
}
async function edit(cfg,p){
 const a=new Alert()
 a.title=p.name
 a.addTextField("Farbe RRGGBB",p.color)
 a.addTextField("Dashboard-Pfad",p.path)
 a.addAction("Speichern");a.addCancelAction("Abbrechen")
 if(await a.presentAlert()<0)return
 const color=a.textFieldValue(0).trim().replace(/^#/,"")
 if(!/^[a-f0-9]{6}$/i.test(color))throw Error("Farbe als sechs Hex-Zeichen angeben.")
 p.color=color;p.path=path(a.textFieldValue(1))
 Keychain.set(KEY,JSON.stringify(cfg))
}
async function choose(cfg){
 const i=await menu("Kind wählen",cfg.profiles.map(p=>p.name+" · "+p.grade))
 if(i<0)return
 const p=cfg.profiles[i]
 const n=await menu(p.name,["Diese Woche","Nächste Woche","In zwei Wochen","Vorwoche","Farbe und Dashboard"],"Parameter für das große Widget:\n"+[-1,0,1,2].map(x=>p.key+":"+x).join("\n"))
 if(n===4)return await edit(cfg,p)
 if(n>=0)await (await live(cfg,p,[0,1,2,-1][n],true)).presentLarge()
}
async function main(){
 const cfg=saved()
 if(config.runsInWidget){
  if(!cfg)throw Error("Schulwoche zuerst in Scriptable verbinden.")
  const match=String(args.widgetParameter||"").trim().match(/^(.+):(-1|0|1|2)$/)
  const p=match&&cfg.profiles.find(v=>v.key===match[1])
  if(!p||config.widgetFamily!=="large")throw Error("Großes Widget auswählen. Parameter siehe Scriptable → Kinder.")
  Script.setWidget(await live(cfg,p,Number(match[2])));return
 }
 const act=await menu("Schulwoche",["Verbinden / neu einlesen","Demo",...(cfg?["Kinder und Vorschau","Zugang entfernen"]:[])])
 if(act===0)return await setup(cfg)
 if(act===1)return await widget(demoProfile,0,demo(),"DEMO · keine echten Termine").presentLarge()
 if(act===2)return await choose(cfg)
 if(act===3&&await menu("Gespeicherte Daten entfernen?",["Löschen"])===0)clear(cfg)
}
try{await main()}catch(e){
 const msg=String(e.message||e).slice(0,160)
 if(config.runsInWidget){const v=new ListWidget();v.backgroundColor=new Color("#111824");v.addText("Schulwoche").textColor=Color.white();v.addSpacer(12);v.addText(msg).textColor=Color.white();v.refreshAfterDate=new Date(Date.now()+900000);Script.setWidget(v)}
 else{const a=new Alert();a.title="Schulwoche";a.message=msg;a.addAction("OK");await a.presentAlert()}
}
Script.complete()
