'use strict'
function check(x) { if(!x) throw new Error('acceptance experiment') }
const pairs=[[0,1],[0,2],[1,2]]
function classify(xs,refs) {
  const costs=[]
  let d=Infinity
  for(let i=0;i<3;i++) {
    let g=0,loss=0
    for(let k=0;k<2;k++) {
      const x=xs[k]
      if(!x) continue
      const y=refs[3*k+i]
      for(const f of ['ink','svg']) if(x[f]!=null && x[f]!==y[f]) g=1
      for(const f of ['a','t']) for(let j=0;j<x[f].length;j++)
        if(x[f][j]!=null && x[f][j]!==y[f][j]) loss++
    }
    costs.push(loss+g)
  }
  for(const [i,j] of pairs) {
    let g=0,l=0
    for(let k=0;k<2;k++) {
      const x=xs[k]
      if(!x) continue
      const y=refs[3*k+i],z=refs[3*k+j]
      for(const f of ['ink','svg']) if(x[f]!=null && y[f]!==z[f]) g=1
      for(const f of ['a','t']) for(let q=0;q<x[f].length;q++)
        if(x[f][q]!=null && y[f][q]!==z[f][q]) l++
    }
    d=Math.min(d,g+l)
  }
  const m=Math.min(...costs)
  const hard=costs.indexOf(m)===costs.lastIndexOf(m) ? costs.indexOf(m) : 3
  return [hard,2*m<d ? hard : 3]
}

function subsets(n,k) {
  const result=[]
  function rec(start,a) {
    if(a.length===k) { result.push(a); return }
    for(let i=start;i<n;i++) rec(i+1,[...a,i])
  }
  rec(0,[])
  return result
}
function flip(t,indices) {
  const out=t.slice()
  for(const j of indices) {
    const p=16+38*j
    out.fill(t[p+19]===180 ? 0 : 180,p+11,p+27)
  }
  return out
}
function random(seed) {
  let a=seed
  return ()=>{ a=(Math.imul(a,1664525)+1013904223)>>>0;return a/4294967296 }
}
function distorted(slot,rng,warp,noise,jitter) {
  const pcm=new Int16Array(2880),touch=new Uint8Array(360)
  const offset=Math.round((rng()-.5)*240)
  for(let k=0;k<pcm.length;k++) {
    const t=(k-1440)*(1+warp)+1440-offset, a=Math.floor(t), w=t-a
    const v=(slot.pcm[a]||0)*(1-w)+(slot.pcm[a+1]||0)*w
    const x=.6*v+noise*(2*rng()-1)
    pcm[k]=Math.round(Math.max(-4200,Math.min(4200,x)))
  }
  for(let i=0;i<8;i++) {
    const p=16+38*i,w=slot.touch[p+19]===180?27:11
    const length=Math.max(0,Math.min(38,w+Math.round(jitter*(2*rng()-1))))
    touch.fill(180,p,p+length)
  }
  return {pcm,touch}
}

function reserved(slot,p,rng,sign) {
  const rate=1+sign*(p.rateDeviation[0]+rng()*(p.rateDeviation[1]-p.rateDeviation[0]))
  const off=Math.round((rng()*2-1)*p.offsetSamples)
  const dropTone=Math.floor(rng()*3), dropPulse=Math.floor(rng()*8)
  const pcm=new Int16Array(2880),touch=new Uint8Array(360)
  const start=8*(16+104*dropTone)
  const clean=k=>k>=start && k<start+640 ? 0 : (slot.pcm[k]||0)
  for(let i=0;i<2880;i++) {
    const d=i-1440
    const t=1440+rate*d-off+p.warpSineSamples*Math.sin(2*Math.PI*d/p.warpPeriodSamples)
    const j=Math.floor(t),a=t-j
    const x=p.gain*((1-a)*clean(j)+a*clean(j+1))+p.absNoise*(2*rng()-1)
    pcm[i]=Math.round(Math.max(-p.clamp,Math.min(p.clamp,x)))
  }
  for(let i=0;i<8;i++) {
    const j=16+38*i,w=slot.touch[j+19]===180 ? 27 : 11
    const width=w+Math.round((rng()*2-1)*p.pulseJitterMs)
    if(i!==dropPulse) touch.fill(180,j,j+Math.max(0,Math.min(38,width)))
  }
  return {pcm,touch}
}
function trial(program,protocol,M,R) {
  const slots=program.map(row=>M.samples(M.media([row])))
  const reader=R.compile(program,protocol,M)
  const p=protocol.predeclared,stress=random(protocol.legacy.seed),rng=random(p.seed)
  const result={}
  const empty=[7,7,7]
  function remember(name,truth,scores) {
    if(!result[name]) result[name]=protocol.methods.map(()=>Array.from({length:3},()=>[0,0,0,0]))
    scores.forEach((s,j)=>result[name][j][truth][s]++)
  }
  function record(name,truth,a,b,custom) {
    const h=classify([a?M.read(a):null,b?M.read(b):null],reader.refs)
    const q=custom||reader.classify(a,b)
    remember(name,truth,[...h,q.single,q.pair,q.protect])
  }
  for(let i=0;i<3;i++) {
    const s=slots[i], t=slots[i+3]
    record('clean',i,s,t)
    record('cleanNoGeometry',i,{pcm:s.pcm,touch:s.touch},{pcm:t.pcm,touch:t.touch})
    record('allLost',i,null,null)
    record('soundOnly',i,{pcm:s.pcm},{pcm:t.pcm})
    for(let j=0;j<3;j++) if(j!==i) {
      const a=slots[j],b=slots[j+3]
      record('agreementReplay',i,{pcm:a.pcm,touch:a.touch},{pcm:b.pcm,touch:b.touch})
      record('geometryVeto',i,{...s,pcm:a.pcm,touch:a.touch},{...t,pcm:b.pcm,touch:b.touch})
      record('split',i,{pcm:s.pcm,touch:a.touch},{pcm:t.pcm,touch:b.touch})
    }
    for(let k=0;k<protocol.legacy.repsPerStatus;k++) {
      const w=(k%2?1:-1)*(.14+.06*stress())
      record('opposedHeavyDrift',i,distorted(s,stress,w,4200,17),distorted(t,stress,-w,4200,17))
    }
    for(let end=0;end<2;end++) {
      const current=slots[3*end+i]
      function add(name,x,custom) {record(name,i,end?null:x,end?x:null,custom)}
      for(const k of [2,3,4]) for(const ids of subsets(8,k))
        add('touch'+k,{touch:flip(current.touch,ids)})
      for(let k=0;k<p.repsPerStatusPerEnd;k++) {
        const x=reserved(current,p,rng,k%2?1:-1)
        const m=reader.measure(x,end)
        add('nonlinearLoss',x,R.decide(m,empty))
        const touch=slots[3*end].touch
        const t=reader.measure({touch},end)
        add('candidateTouch',{pcm:x.pcm,touch},R.decide([m[0],t[1],7],empty))
      }
    }
  }
  return result
}
function summarize(rows) {
  let n=0,right=0,wrong=0,unknown=0
  for(let i=0;i<3;i++) for(let j=0;j<4;j++) {
    const v=rows[i][j]
    n+=v
    if(i===j) right+=v
    else if(j===3) unknown+=v
    else wrong+=v
  }
  const positives=rows[0].reduce((x,y)=>x+y)
  return {n,right,wrong,unknown,truthCandidate:positives,kept:rows[0][0],
          truthOther:n-positives,falseCandidate:rows[1][0]+rows[2][0]}
}
function run(protocol,old,programs,M,R) {
  const reports={}
  for(const key of protocol.programs) {
    const result=trial(programs[key],protocol,M,R)
    for(const v of result.clean) check(summarize(v).right===3)
    for(const v of result.allLost) check(summarize(v).unknown===3)
    const prior=old.reports[key].table.opposedHeavyDrift
    for(let j=0;j<2;j++) {
      const q=summarize(result.opposedHeavyDrift[j])
      const expected=prior[j?'bounded':'nearest']
      check(q.n===prior.n && q.right===expected[0] && q.wrong===expected[1] &&
            q.unknown===expected[2] && q.falseCandidate===prior.falseProposal[j])
    }
    if(key==='written') check(summarize(result.agreementReplay[4]).falseCandidate===2)
    check(summarize(result.geometryVeto[4]).unknown===6)
    reports[key]=result
  }
  return {classes:protocol.classes,methods:protocol.methods,
          matrix:'method, true status, received status',reports}
}
module.exports={run,summarize}
