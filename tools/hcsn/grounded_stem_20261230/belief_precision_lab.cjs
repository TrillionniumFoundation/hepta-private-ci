function trial(L,C){
  const {sum,need,exampleKernels,reduced,propagate,checkPoint,bounds,Q}=L
  const H=512
  const results={}
  function run(name,K,plan){
    let x=Array.from({length:8},(_,i)=>1n<<BigInt(i)),st=C.start(x,plan,H)
    let max=0,changes=0,probes=0,events=0,payload=0,previous=null,counts={}
    for(let t=0;t<=H;t++){
      if(t>0){
        const k=K[(t+(t>>2))%2],y=(t*11+Math.floor(t/5)+Math.floor(t/19))%4
        x=reduced(propagate(x,k,y))
        st=C.next(st,k,y)
      }
      probes+=st.probes
      if(st.status!=='updated')return {events,failedAt:t,status:st.status,probes}
      const [n,d]=checkPoint(x,st,bounds(st.m,16,512))
      need(n*1000000n<=d,'actual error')
      changes+=Number(previous!==null&&previous!==st.m)
      previous=st.m
      counts[st.m]=(counts[st.m]||0)+1
      payload+=st.payload
      max=Math.max(max,st.payload)
      events++
    }
    return {events,changes,probes,payload,peak:max,counts}
  }
  for(let name of ['sparse','dense']){
    const K=exampleKernels(name==='dense')
    results[name]={}
    for(let plan of ['fixed24','fixed28','fixed48','greedy','ramp','reserve32','reserve48']){
      results[name][plan]=run(name,K,plan)
    }
  }
  return {limit:String(C.top-Q),delta32:String(C.cost(32)),delta48:String(C.cost(48)),results}
}
function diagnostic(L,C){
  const {need,reduced,propagate,checkPoint,bounds,Q}=L
  function diagonal(d){return d.map((x,i)=>[x,257-x].map(a=>d.map((_,j)=>BigInt(i===j?a:0))))}
  const rows=[]
  for(let j=1;j<=6;j++){
    const d=Array.from({length:8},(_,i)=>251-i*j)
    const K=diagonal(d),arms={}
    let x=Array.from({length:8},(_,i)=>1n<<BigInt(i))
    for(let key of ['fixed24','fixed28','fixed48','greedy','ramp','reserve32','reserve48'])
      arms[key]={s:C.start(x,key,512),n:0,total:0,probes:0,peak:0,violations:0,max:0}
    for(let t=0;t<=512;t++){
      if(t)x=reduced(propagate(x,K,0))
      for(const r of Object.values(arms)){
        if(r.s.status!=='updated')continue
        if(t)r.s=C.next(r.s,K,0)
        r.probes+=r.s.probes
        if(r.s.status!=='updated')continue
        const [a,b]=checkPoint(x,r.s,bounds(r.s.m,16,512))
        r.violations+=Number(a*1000000n>b)
        r.max=Math.max(r.max,r.s.m)
        r.n++;r.total+=r.s.payload;r.peak=Math.max(r.peak,r.s.payload)
      }
    }
    for(let a of Object.values(arms)){
      need(a.violations===0,'unsafe drift')
      a.status=a.s.status
      delete a.s
    }
    rows.push({j,arms})
  }
  return rows
}
const L=require('./belief_ratio.cjs'),C=require('./belief_precision.cjs')
function main(){
  const out={old:trial(L,C),diagonal:diagnostic(L,C)}
  process.stdout.write(JSON.stringify(out,null,2)+'\n')
}
main()
