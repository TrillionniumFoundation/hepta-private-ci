"use strict"
// Independently audit the projection, mutation controls and denominators.
// A separate --replay also executes the complete frozen simulator.
function audit(P,T,examples,data,replay=false){
  const eq=(a,b,why)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(why)}
  const check=(x,m)=>{if(!x)throw Error(m)}
  const modes=["fixed","clock","pilot","full"]
  eq(examples.modes,modes,"head names")
  eq(examples.vectors.length,2,"vectors")
  const codes=["44111","41411","41141","41114","14411","14141","14114","11441","11414","11144"]
  let rejected=0
  function refused(f){
    let bad=false
    try{f()}catch{bad=true}
    check(bad,"undetected single flip")
    rejected++
  }
  for(const v of examples.vectors){
    const d=v.draft
    const q=z=>z===null?"000":"1"+String(z).padStart(2,"0")
    const digits=d.tx.slice(1)+d.date.replace("-","")+(d.time?"1"+d.time.replace(":",""):"00000")+
      q(d.people)+q(d.rooms)+q(d.nights)
    const w=Array.from(digits,Number)
    w.push(w.reduce((a,b)=>a+b,0)%10)
    eq(v.digits,digits,"digits")
    eq(v.word,w.map(a=>codes[a]).join(""),"reference projection")
    const pcm=P.emit(d,1),seen=P.receive(pcm)
    check(seen&&seen.word===v.word&&P.same(d,seen.draft),"projection")
    eq(pcm.length,3200+896*v.bytes,"time")
    for(let j=0;j<110;j++){
      const s=v.word.slice(0,j)+(v.word[j]==="4"?"1":"4")+v.word.slice(j+1)
      refused(()=>P.uncoded(s))
    }
    const payload=P.pack(d,1)
    for(let j=0;j<8*v.bytes;j++){
      const copy=payload.slice()
      copy[j>>3]^=1<<(j&7)
      refused(()=>P.unpack(copy))
    }
  }
  eq(data.tests,{drafts:12,assertions:372},"assertions")
  eq(data.runs.map(u=>u.scheme),["none","quiet","fast","slow","bandEcho","joint","stress"],"schemes")
  const ordinary=dict(),stress=dict()
  function dict(){return Object.fromEntries(modes.map(k=>[k,0]))}
  let sum=0,max=0,min=Infinity,good=true,seen=0,wrong=0
  for(const r of data.runs){
    const challenge=r.scheme==="stress"
    eq(r.count,12,"count")
    const x=r.stats
    check(x.minSamples>0&&x.maxSamples>=x.minSamples&&x.sumSamples>=12*x.minSamples&&
      x.sumSamples<=12*x.maxSamples&&x.maxN<=72,"samples")
    if(!challenge){
      sum+=x.sumSamples
      max=Math.max(max,x.maxSamples)
      min=Math.min(min,x.minSamples)
    }
    for(const m of modes){
      const y=r.rows[m]
      check([y.received,y.reverse,y.returned,y.refusedForward,y.refusedReturn,y.wrong,
        y.wrongReceipt].every(z=>Number.isInteger(z)&&z>=0),"negative")
      eq(y.returned+y.refusedForward+y.refusedReturn,12,"closed loop")
      eq(y.received,y.returned+y.refusedReturn,"first leg")
      check(y.returned<=y.reverse&&y.reverse<=12&&y.wrong+y.received+y.reverse<=24,"reverse")
      if(!y.received&&!y.reverse&&!y.wrong)eq(y.minMargin,null,"no estimates")
      if(m==="full"){
        good=good&&(challenge||y.returned===12)&&!y.wrong&&!y.wrongReceipt
        seen+=y.received+y.reverse
        wrong+=y.wrong
      }
      const target=challenge?stress:ordinary
      target[m]+=y.returned
    }
  }
  eq(data.pass,good,"eligibility")
  eq(data.release,false,"scope")
  if(replay){
    const run=T(P)
    eq(run.dev(),examples,"development replay")
    eq(run.trial(),data,"trial replay")
  }
  return {ordinary,stress,good,wrong,seen,refused:168-seen-wrong,rejected,
    waveformSeconds:{min:min/16000,max:max/16000,mean:sum/(16000*72)},replay,release:false}
}
if(typeof module!=="undefined"){
  module.exports=audit
  if(require.main===module)console.log(JSON.stringify(audit(require("./pilot_receipt.cjs"),
    require("./pilot_receipt_test.cjs"),require("./pilot_receipt_dev.json"),
    require("./pilot_receipt_first.json"),process.argv[2]==="--replay")))
}
