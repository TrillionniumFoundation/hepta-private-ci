import {openJoint} from '../modal_joint/joint.mjs'
import {penFeatures} from './state.mjs'

const digit=d=>Number.isInteger(d) && d>=0 && d<=9
function need(ok) {if(!ok) throw new TypeError('invalid edit input')}

// Native eight-point UCI convention: x right, y up, both in [0,100].
// No source or writer identifiers are inputs to inference.
export async function openEncoder() {
  const eye=await openJoint()
  return function encode(path,raw=false) {
    need(Array.isArray(path) && path.length===8)
    for(const pair of path) {
      need(Array.isArray(pair) && pair.length===2)
      for(const v of pair) need(Number.isFinite(v) && v>=0 && v<=100)
    }
    const xy=path.map(([x,y])=>[x/50-1,y/50-1])
    const h=raw?Float64Array.from(xy.flat()):penFeatures(xy)
    const base=eye.read([path.map(([x,y])=>[x,100-y])]).digit
    return {h,base}
  }
}

function dist(a,b) {
  let d=0
  for(let i=0;i<a.length;i++) d+=(a[i]-b[i])**2
  return d
}

// A local readout is affine on [h, ||h||^2, 1]. The last ten weights
// project its positive response onto a digit. Start with 140 silent rows.
export function makeBank(width=192) {
  need(width===192 || width===16)
  const capacity=140,stride=width+12
  const w=new Float64Array(capacity*stride)
  let used=0
  function validate({h,base}) {
    need(h instanceof Float64Array && h.length===width && h.every(Number.isFinite))
    need(base===null || digit(base))
  }
  function forward({h,base},detail=false) {
    let ss=0,top=0,result=base
    for(const v of h) ss+=v*v
    for(let j=0;j<used;j++) {
      const k=j*stride
      let z=w[k+width+1]+ss*w[k+width]
      for(let t=0;t<width;t++) z+=h[t]*w[k+t]
      if(z<=0) continue
      for(let d=0;d<10;d++) {
        const s=z*w[k+width+2+d]
        if(s>top) {top=s;result=d}
        else if(s===top && s>0 && d!==result) result=null
      }
    }
    return detail?{result,top}:result
  }
  function row(c,r2,label) {
    const v=new Float64Array(stride)
    let b=r2
    for(let i=0;i<width;i++) {
      v[i]=2*c[i]
      b-=c[i]*c[i]
    }
    v[width]=-1
    v[width+1]=b
    v[width+2+label]=1
    return v
  }
  function checkpoint() { return w.slice() }
  function restore(snapshot) {
    need(snapshot instanceof Float64Array && snapshot.length===w.length &&
         snapshot.every(Number.isFinite))
    let active=0
    for(let i=0;i<capacity;i++) {
      const k=i*stride
      if(snapshot[k+width]===-1) {
        need(i===active)
        const out=snapshot.subarray(k+width+2,k+stride)
        need(out.filter(v=>v===1).length===1 && out.every(v=>v===0||v===1))
        active++
      } else need(snapshot.subarray(k,k+stride).every(v=>v===0))
    }
    w.set(snapshot);used=active
  }
  // Each current event is {h,base,target}. The caller supplies only
  // feedback it actually received and its older protected observations.
  function apply(events,archive,support=[],{guard=true}={}) {
    need(Array.isArray(events) && Array.isArray(archive) && Array.isArray(support))
    for(const x of archive) validate(x)
    for(const x of [...events,...support]) {validate(x);need(digit(x.target))}
    const locked=archive.map(x=>forward(x))
    const groups=Array.from({length:10},()=>[])
    for(const x of [...support,...events]) groups[x.target].push(x.h)
    const details=events.map(x=>forward(x,true)),old=details.map(x=>x.result)
    const proposal=[]
    for(const [i,seed] of events.entries()) {
      const d=seed.target,near=groups[d]
      if(d===old[i] || near.length<4) continue
      const closest=near.map(h=>({h,dd:dist(h,seed.h)})).sort((a,b)=>a.dd-b.dd).slice(0,4)
      const c=new Float64Array(width)
      for(const {h} of closest) for(let j=0;j<width;j++) c[j]+=h[j]/4
      let r2=closest.reduce((t,p)=>t+dist(c,p.h),0)/2
      if(guard) for(let j=0;j<archive.length;j++) if(locked[j]!==d)
        r2=Math.min(r2,.98*dist(c,archive[j].h))
      for(const p of events) if(p.target!==d) r2=Math.min(r2,.98*dist(c,p.h))
      if(r2<=dist(c,seed.h)+details[i].top+1e-9) continue
      const hits=[]
      for(const [j,p] of events.entries())
        if(p.target===d && old[j]!==d && dist(c,p.h)+details[j].top<r2-1e-9) hits.push(j)
      proposal.push({hits,v:row(c,r2,d)})
    }
    const before=checkpoint()
    const fixed=new Set()
    let written=0
    while(written<20 && used<capacity) {
      let best=null,gain=0
      for(const p of proposal) {
        let add=0
        for(const j of p.hits) if(!fixed.has(j)) add++
        if(add>gain) {best=p;gain=add}
      }
      if(!best) break
      for(const j of best.hits) fixed.add(j)
      w.set(best.v,used*stride)
      used++;written++
    }
    const historyChanges=archive.reduce((t,p,i)=>t+Number(forward(p)!==locked[i]),0)
    const now=events.map(p=>forward(p))
    const lost=events.filter((p,i)=>old[i]===p.target && now[i]!==p.target).length
    const gained=events.filter((p,i)=>old[i]!==p.target && now[i]===p.target).length
    if((guard && historyChanges) || lost || gained!==fixed.size) {
      restore(before)
      return {written:0,used,gained:0,historyChanges:0,reverted:true}
    }
    return {written,used,gained,historyChanges,reverted:false}
  }
  return Object.freeze({apply,checkpoint,restore,read:x=>{validate(x);return forward(x)}})
}
