// Run the actual Scriptable renderer with lightweight iOS drawing substitutes.
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict")
const path=require("node:path")
const source=fs.readFileSync(path.resolve(__dirname,"../../extras/ios/Schulwoche.js"),"utf8")
const memory=new Map()
const context={
 console,assert,Size:class{},Rect:class{},Path:class{addRoundedRect(){}},Color:class{},
 Font:{systemFont(){},boldSystemFont(){}},ListWidget:class{setPadding(){}},
 DrawContext:class{
  addPath(){} setFillColor(){} fillPath(){} setFont(){} setTextColor(){}
  setTextAlignedCenter(){} drawTextInRect(){} getImage(){return 1}
 },
 Keychain:{contains:k=>memory.has(k),get:k=>memory.get(k),set:(k,v)=>memory.set(k,v),remove:k=>memory.delete(k)}
}
vm.createContext(context)
vm.runInContext(source.split("try{await main()")[0],context)
vm.runInContext("Object.assign(globalThis,{shift,clock})",context)
const data=context.demo()
assert.equal(context.model(data,"2026-03-02").cols[1].end,"12:25")
assert.equal(context.model(data,"2026-03-02").cols[2].list[0].exam,"SA")
assert.equal(context.model(data,"2026-03-02").cols[0].list[2].tag,"Vertr.")
assert.equal(context.week("2026-12-28"),53)
assert.equal(context.week("2027-01-04"),1)
assert.equal(context.monday("2027-01-03"),"2026-12-28")
assert.throws(()=>context.host("http://test.invalid"))
assert.throws(()=>context.host("https://test.invalid?x=3"))
assert.throws(()=>context.path("//test.invalid"))
assert.equal(context.short("Sm/Sw"),"Sport")
assert.equal(context.short("Ev/K/Eth"),"R/E")
for(const key of ["alpha","beta","gamma"])for(const n of [-1,0,1,2]){
 const p={key,name:key,grade:"6D",color:"AAAAFF",path:"/dashboard-schule/0"}
 const v=context.widget(p,n,data,"","My home")
 assert.equal(v.backgroundImage,1)
 assert.equal(v.url,"homeassistant://navigate/dashboard-schule/0?sm_week="+context.shift("2026-03-02",7*n)+"&sm_child="+key+"&server=My%20home")
}
const raw={today:"2026-03-03",lessons:[{weekday:1,lesson:1,subject:"M",start:"08:00",end:"08:45",schedule_uid:"a"}],
 events:[{free:true,date:"2026-03-03",end:"2026-03-04"}],changes:[{date:"2026-03-02",n:1,uid:"b",kind:"entfall"}]}
const grid=context.model(context.normalize(raw),"2026-03-02")
assert.equal(grid.cols[0].end,"08:45")
assert(grid.cols[1].free&&!grid.cols[2].free)
let status=200
context.Request=class{
 constructor(url){assert.equal(url,"https://ha.example.org/api/eltern_portal_schulmanager/widget?child=alpha")}
 async loadString(){
  assert.equal(this.onRedirect(),null)
  this.response={statusCode:status}
  if(!status)throw Error()
  return JSON.stringify({...raw,today:context.clock().slice(0,10)})
 }
}
;(async()=>{
 const p={key:"alpha",grade:"",name:"Alex",path:"/dashboard-schule/alpha",color:"FFFFFF"}
 const cfg={host:"https://ha.example.org",profiles:[p],generation:"demo",token:"fixture"}
 await context.live(cfg,p,0,true)
 assert.equal(memory.size,1)
 status=0
 await context.live(cfg,p,0,true)
 status=403
 await assert.rejects(context.live(cfg,p,0,true),/Zugriff/)
 context.clear(cfg)
 assert.equal(memory.size,0)
 console.log("Scriptable widget tests passed")
})().catch(err=>{console.error(err);process.exitCode=1})
