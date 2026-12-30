"use strict"
function tests(P){
  const {FS,S,emit,receive,same,endpoint}=P
  const channels=["none","quiet","fast","slow","bandEcho","joint","stress"]
  const modes=["fixed","clock","pilot","full"]
  function prng(seed){
    let x=seed|0
    return ()=>{x^=x<<13;x^=x>>>17;x^=x<<5;return (x>>>0)/4294967296}
  }
  const filter=Array.from({length:129},(_,j)=>{
    const t=j-64
    function low(f){return t?Math.sin(2*Math.PI*f*t/FS)/(Math.PI*t):2*f/FS}
    return (low(3400)-low(300))*(.54+.46*Math.cos(Math.PI*t/64))
  })
  function simulate(pcm,scheme,seed){
    const rng=prng(seed)
    let gain=1,speed=1,echo=0,delay=304,snr=Infinity,pad=0,drift=0
    if(scheme==="quiet")gain=.14
    if(scheme==="fast")speed=1.073
    if(scheme==="slow")speed=.919
    if(scheme==="bandEcho"){echo=.32;snr=20}
    if(scheme==="joint"||scheme==="stress"){
      gain=.12+.54*rng()
      speed=.915+.17*rng()
      echo=(rng()<.5?-1:1)*(.20+.13*rng())
      delay=208+Math.floor(rng()*97)
      snr=18;pad=Math.floor(rng()*13)
      if(scheme==="stress"){drift=.033;echo=.76;delay=512;snr=9}
    }
    const x=new Float64Array(pcm.length)
    if(echo){
      for(let i=0;i<x.length;i++){
        let z=0
        for(let h=-64;h<=64;h++)if(i+h>=0&&i+h<x.length)z+=filter[h+64]*pcm[i+h]
        x[i]=z
      }
      for(let i=x.length-1;i>=delay;i--)x[i]+=echo*x[i-delay]
    }else x.set(pcm)
    const n=Math.ceil(x.length/speed),out=new Int16Array(n+pad),a=new Float64Array(n)
    let power=0
    for(let i=0;i<n;i++){
      const t=i*speed+drift*x.length/(2*Math.PI)*Math.sin(2*Math.PI*i/n)
      const q=Math.floor(t)
      a[i]=gain*((1-(t-q))*(x[q]||0)+(t-q)*(x[q+1]||0))
      power+=a[i]*a[i]
    }
    const sigma=Math.sqrt(power/n)*10**(-snr/20)
    for(let i=0;i<n;i++){
      const noise=sigma?Math.sqrt(-2*Math.log(1-rng()))*Math.cos(2*Math.PI*rng()):0
      out[i+pad]=Math.max(-32768,Math.min(32767,Math.round(a[i]+sigma*noise)))
    }
    return {pcm:out,speed,gain,delay,echo,snr,pad}
  }
  function dev(){
    const drafts=[
      {tx:"D426",scope:"draft_only",session:531,epoch:2,domain:"hotel",venue:"云海湾 8",
       date:"12-31",time:null,people:4,rooms:2,nights:3},
      {tx:"D127",scope:"draft_only",session:42,epoch:7,domain:"restaurant",venue:"Silver Orchard 2",
       date:"07-11",time:"13:20",people:9,rooms:null,nights:null}]
    const rows=[]
    for(const [j,d] of drafts.entries())for(const [i,k] of channels.entries()){
      const a=simulate(emit(d),k,10419+j*1307+i*712)
      const seen=modes.map(m=>{
        const b=receive(a.pcm,m)
        return b?(same(b.draft,d)&&b.phase===1?"ok":"wrong"):"refused"
      })
      rows.push({j,k,seen})
    }
    const vectors=drafts.map(d=>{
      const value=receive(emit(d))
      return {draft:value.draft,bytes:P.pack(d,1).length,word:value.word,digits:P.projection(d)}
    })
    return {modes,rows,vectors}
  }

  function newDraft(j){
    const x=prng(77412089+193731*j)
    const pick=m=>Math.floor(x()*m)
    const pad=n=>String(n).padStart(2,"0")
    const hotel=j%2===1
    const pool=((j>>1)%2?"旭云山河金光音原丛林湖岩亭舍":"ACDFGHJLMPQRTUVWXYZ")
    const name=Array.from({length:3+pick(10)},()=>pool[pick(pool.length)]).join("")
    return {tx:"D"+String(pick(1000)).padStart(3,"0"),scope:"draft_only",session:2000+j,
      epoch:1+pick(61000),domain:hotel?"hotel":"restaurant",venue:name+" "+(10+pick(90)),
      date:pad(1+pick(12))+"-"+pad(1+pick(28)),time:hotel?null:pad(pick(24))+":"+pad(pick(60)),
      people:1+pick(99),rooms:hotel?1+pick(99):null,nights:hotel?1+pick(99):null}
  }
  function checks(d){
    const fail={}
    function check(label,value){
      if(!value)throw Error("unexpected acceptance "+label)
      fail[label]=true
    }
    const bad=emit(d),size=bad.length
    const malformed=[{...d,date:"02-30"},{...d,people:100},{...d,scope:"book"},
      {...d,venue:""},{...d,tx:"D1"},{...d,epoch:0},{...d,rooms:d.rooms?null:1},
      {...d,other:false}]
    for(const [j,row] of malformed.entries())check("format"+j,emit(row)===null)
    const half=bad.slice();half.fill(0,0,P.P)
    const swapped=bad.slice()
    swapped.set(bad.slice(P.P,2*P.P));swapped.set(bad.slice(0,P.P),P.P)
    const erased=bad.slice();erased.fill(0,2*P.P+10*S,2*P.P+11*S)
    const tamper=P.pack(d,1);tamper[23]^=1
    const r=prng(7431131+d.session)
    const invalid=[new Int16Array(size),Int16Array.from(bad,()=>Math.floor(4000*r())-2000),
      Int16Array.from(bad,(_,i)=>Math.round(6000*Math.sin(2*Math.PI*i*900/FS))),
      half,swapped,erased,P.waveform(tamper),bad.slice(0,-S),new Int16Array(size+S)]
    invalid.at(-1).set(bad)
    for(const [i,f] of invalid.entries())check("signal"+i,receive(f)===null)
    const peer=allowed=>endpoint(d,allowed,"receiver")
    const send=()=>endpoint(d,true,"sender")
    const other={...d,venue:d.venue+"X"}
    const wrong=emit(other),reply=emit(d,2)
    check("sameProjection",P.projection(other)===P.projection(d)&&same(receive(wrong).draft,other))
    check("senderOff",endpoint(d,false,"sender").begin()===null)
    check("receiverOff",peer(false).answer(bad)===null)
    check("changedVenue",peer(true).answer(wrong)===null)
    check("stale",peer(true).answer(emit({...d,epoch:d.epoch+1}))===null)
    check("phase",peer(true).answer(reply)===null)
    const one=send(),two=peer(true)
    check("unissued",one.finish(reply)===false)
    const request=one.begin(),answer=two.answer(request)
    check("finishOk",one.finish(answer))
    check("replay",two.answer(request)===null&&one.finish(answer)===false&&one.begin()===null)
    const dropped=send()
    dropped.begin()
    check("failedReturn",!dropped.finish(half)&&!dropped.finish(reply))
    const changed=send()
    changed.begin()
    check("otherReturn",!changed.finish(emit(other,2)))
    const cancelled=send()
    cancelled.begin();cancelled.close()
    check("cancelled",!cancelled.finish(reply))
    const expired=peer(true)
    expired.close()
    check("closed",expired.answer(bad)===null)
    const consumed=peer(true)
    check("firstBad",consumed.answer(half)===null&&consumed.answer(bad)===null)
    return Object.keys(fail).length
  }
  function group(scheme){
    const ix=channels.indexOf(scheme)
    if(ix<0)throw Error("scheme")
    const rows={},stats={minSamples:1e9,maxSamples:0,sumSamples:0,maxN:0},count=12
    for(const m of modes)rows[m]={received:0,reverse:0,wrong:0,returned:0,wrongReceipt:0,
      refusedForward:0,refusedReturn:0,maxRoughPpm:0,maxRatePpm:0,minMargin:1e9}
    for(let j=0;j<count;j++){
      const d=newDraft(j),seed=903541+170123*j+39971*ix
      const send=emit(d,1),back=emit(d,2)
      const a=simulate(send,scheme,seed),b=simulate(back,scheme,seed+99817)
      const travel=a.pcm.length+b.pcm.length
      stats.maxN=Math.max(stats.maxN,P.pack(d,1).length)
      stats.sumSamples+=travel
      stats.minSamples=Math.min(stats.minSamples,travel);stats.maxSamples=Math.max(stats.maxSamples,travel)
      for(const m of modes){
        const row=rows[m],x=receive(a.pcm,m),y=receive(b.pcm,m)
        for(const [z,obs,phase] of [[x,a,1],[y,b,2]])if(z){
          if(!same(z.draft,d)||z.phase!==phase)row.wrong++
          else if(phase===1)row.received++
          else row.reverse++
          row.maxRoughPpm=Math.max(row.maxRoughPpm,Math.ceil(Math.abs(z.rough/obs.speed-1)*1e6))
          row.maxRatePpm=Math.max(row.maxRatePpm,Math.ceil(Math.abs(z.rate/obs.speed-1)*1e6))
          row.minMargin=Math.min(row.minMargin,Math.floor(z.minGap*1e6))
        }
        const f=x&&x.phase===1&&same(x.draft,d)
        const ok=y&&y.phase===2&&same(y.draft,d)
        if(!f)row.refusedForward++
        else if(!ok)row.refusedReturn++
        else row.returned++
        if(m==="full"){
          const A=endpoint(d,true,"sender"),B=endpoint(d,true,"receiver")
          const q=A.begin()
          const r=B.answer(a.pcm)
          if(!q.every((v,i)=>send[i]===v)||!!r!==!!f)throw Error("outbound")
          if(r&&!r.every((v,i)=>back[i]===v))throw Error("echo")
          const done=A.finish(r?b.pcm:null)
          if(done!==!!(f&&ok))row.wrongReceipt++
        }
      }
    }
    for(const a of Object.values(rows))if(a.minMargin===1e9)a.minMargin=null
    return {scheme,count,stats,rows}
  }
  function controls(){
    let assertions=0
    for(let j=0;j<12;j++)assertions+=checks(newDraft(j))
    return {drafts:12,assertions}
  }
  function trial(){
    const tests=controls(),runs=channels.map(group)
    const pass=runs.every(g=>!g.rows.full.wrong&&!g.rows.full.wrongReceipt&&
      (g.scheme==="stress"||g.rows.full.returned===12))
    return {tests,runs,pass,release:false}
  }
  return {group,controls,dev,trial,checks}
}
if(typeof module!=="undefined"){
  module.exports=tests
  if(require.main===module){
    const test=tests(require("./pilot_receipt.cjs"))
    const what=process.argv[2]
    if(what!=="dev"&&what!=="trial")throw Error("choose dev or trial")
    console.log(JSON.stringify(test[what]()))
  }
}
