'use strict'
const a=require("node:assert/strict"),c=require("node:crypto")
const cap=require("./redial_capacity.json")
const train=require("./redial_train.json")
const fit=require("./redial_fit.json")
const main=require("./redial_physical.json")
const wide=require("./redial_expanded.json")
function checkPhysical(r,data){
  const o=data.oracle
  a.equal(r.parent,'3d27fff5a036e58ecdd8817b25c5a637d6c813a1bf1448c8fdc223683d15f57c')
  a.equal(r.points,data.points)
  a.equal(r.restored,17)
  a.equal(r.protected,1017*1024)
  a.equal(r.controller.program,'f20cb143cc7535152a42ab82ae7fab68f77c74ab194079430b4f0133fc681427')
  a.equal(r.controller.good,16+64*(r.grouped?r.grouped.reduce((s,x)=>s+x.trace.length,0):17))
  a.equal(r.controller.denied,12)
  a.equal(r.policy.sha256,'6702d2086796752e5362489445c562fddb1ad947f4e49b63d3456b05867cfc71')
  a.equal(r.policy.success,128)
  a.equal(r.policy.denied,0)
  a.equal(new Set(r.steps.map(s=>s.pin)).size,17)
  a(r.steps.every(s=>Number.isFinite(s.err)&&s.err>=0&&s.err<.25&&
    typeof s.pin==='string'&&/^[a-f0-9]{64}$/.test(s.pin)))
  a.deepEqual(r.steps.map(({tag,writes})=>({tag,writes})),o.steps)
  a.equal(r.wrote,o.wrote)
  a.deepEqual(r.folds,o.folds)
  a.equal(r.trace,o.trace)
  for(const k of Object.keys(o.forecasts))a.equal(r.forecasts[k],o.forecasts[k])
  a.equal(r.readout,o.readout)
  return {points:r.points,steps:r.steps.length,writes:r.wrote,folds:r.folds.length,readout:r.readout}
}

function grouped(raw){
  const totals=Array(8).fill(0),rows=[]
  for(const [i,b] of train.extended.entries()){
    for(let j=0;j<64;j++)totals[j>>3]+=b.full[j][0]
    if(!i)continue
    const trace=[]
    for(let k=0;k<8;k++){
      if(!trace.length||trace.at(-1)[1]+totals[k]>65536)trace.push([[],0])
      trace.at(-1)[0].push(k)
      trace.at(-1)[1]+=totals[k]
      a.ok(trace.at(-1)[1]<=65536)
    }
    rows.push(trace,trace)
  }
  rows.push(rows.at(-1))
  a.deepEqual(raw.grouped.map(v=>v.trace),rows)
  a.deepEqual([...new Set(raw.grouped.map(v=>v.graph))],["996002563f736d997bd9e5a1b52c4d0a711485662c546e402ba421a4d58116d9"])
  return rows.filter(t=>t.length>1).length
}
for(const [r,k] of [[main,"main"],[wide,"extended"]])
 for(const [key,h] of Object.entries(r.forecasts))
  a.equal(c.createHash("sha256").update(JSON.stringify(fit[k].forecasts[key])).digest("hex"),h)
a.equal(grouped(wide),5)
a.equal(wide.controller.good,1424)
a.equal(main.controller.good,1104)
a.throws(()=>grouped({...wide,grouped:wide.grouped.slice(1)}))
a.throws(()=>checkPhysical({...wide,trace:main.trace},cap.extended))
console.log(JSON.stringify({main:checkPhysical(main,cap.main),extended:checkPhysical(wide,cap.extended),grouped:grouped(wide)}))
