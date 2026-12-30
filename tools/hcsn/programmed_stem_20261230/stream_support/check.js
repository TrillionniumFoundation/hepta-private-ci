'use strict'
const {project,direct,shadow,typed,top,inside,ALL,PAIR}=require('./project.js')
const {Machine,Q,interpolate}=require('./stages.js')
const scan=require('./scan.js')
const cash=require('../stream_allowance/cash.js')
const optimize=require('../stream_allowance/optimize.js')
const extract=require('../stream_third/extract.js')
const score=require('./score.js')
const scenario=require('../stream_fork/lineage.js')().scenario
const need=x=>{if(!x)throw Error('invariant')}
const same=(x,y)=>x.length===y.length&&x.every((v,i)=>v===y[i])
let reject=0
function no(f){try{f()}catch{reject++;return}throw Error('accepted unexpected operation')}
function rows(n,dim=6){
 if(dim===1)return [[n]]
 const a=[]
 for(let i=1;i<=n-dim+1;i++)for(const tail of rows(n-i,dim-1))a.push([i,...tail])
 return a
}
function optimal(){
 const result={states:0,competitors:0,admissible_labels:0,changed:0,uniform_gain:0,beats_direct_min:0,top_switches:0}
 for(let U=6;U<=10;U++){
  const list=rows(U)
  for(const p of list)for(let mask=1;mask<=ALL;mask++){
   result.states++
   const S=inside(mask),z=project(p,mask),x=z.x,a=direct(p,mask)
   const slack=p.reduce((s,k,i)=>s+(((mask>>i)&1)?0:k-1),0)
   need((slack>=S.length)===(z.num>z.den))
   need(top(x)===top(a))
   need((slack>0)===!same(x,p))
   need(same(x,project(x,mask).x))
   for(const j of S){
    need(x[j]>=p[j]&&a[j]>=p[j])
    need(top(p)!==j||(top(x)===j&&top(a)===j))
    result.admissible_labels++
   }
   // Search every strictly positive integer distribution. A better row would be strictly
   // better in every component of the certified support than the claimed minimum ratio.
   for(const y of list){
    result.competitors++
    need(S.some(i=>y[i]*z.den<=p[i]*z.num))
   }
   result.uniform_gain+=+(z.num>z.den)
   result.beats_direct_min+=+S.some(i=>a[i]*z.den<p[i]*z.num)
   result.changed+=+!same(x,p)
   result.top_switches+=+(top(x)!==top(p))
   let prior=p
   for(const g of [1,1024,Q/4,Q/2,Q*3/4,Q-1,Q]){
    const v=interpolate(p,mask,g)
    need(S.every(i=>v[i]>=prior[i])&&v.reduce((k,t)=>k+t,0)===U)
    prior=v
   }
   need(same(prior,x))
  }
 }
 let seed=48297
 const pick=n=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed%n}
 let large=0
 for(let k=0;k<2048;k++){
  const U=2**21-pick(2000),p=[],mask=1+pick(63)
  let rest=U
  for(let i=0;i<5;i++){let x=1+pick(rest-(5-i));p.push(x);rest-=x}
  p.push(rest)
  const u=project(p,mask),S=inside(mask)
  // To strictly improve the minimum, every coordinate would require one more unit
  // than the floor of its target at the reported rational ratio.
  const strict=S.reduce((v,i)=>v+1n+(BigInt(p[i])*BigInt(u.num))/BigInt(u.den),BigInt(6-S.length))
  need(strict>BigInt(U)&&S.every(i=>BigInt(u.x[i])*BigInt(u.den)>=BigInt(p[i])*BigInt(u.num)))
  large++
 }
 result.bigint_checks=large
 return result
}
function account(){
 const grid=rows(10),m=cash(10,8,optimize)
 let decisions=0,steps=0,missing=0
 for(let cost of [8,10,16])for(let k=0;k<grid.length;k++){
    const p=grid[k],q=grid[(k*71+11)%grid.length]
    for(let mask=1;mask<=ALL;mask++){
     const S=inside(mask)
     for(let j of [null,...S]){
       const b=shadow(m,cost,16),base=m.branch(cost,16)
       const before=base.offer(p,q),after=b.offer(p,q,mask)
       need(same(before,after.control))
       need(S.every(i=>after.x[i]>=before[i]))
       const v=b.post(j)
       need(v===base.post(j)&&b.archive().steps===1)
       const events=j===null?S:[j]
       for(let i of events){need(v*p[i]<=cost*after.x[i]);steps++}
       if(j===null)missing++
       decisions++
     }
    }
 }
 const p=grid[0],q=grid[1],b=shadow(m)
 no(()=>b.post(0));no(()=>b.offer(p,q,0));b.offer(p,q,PAIR)
 no(()=>b.offer(p,q,PAIR));no(()=>b.archive())
 no(()=>b.post(2));no(()=>b.post(null));no(()=>b.archive())
 no(()=>project([1,1,0,1,2,3],3));no(()=>project(p,64))
 no(()=>project([1,1,1,1,1,2**21],3))
 return {decisions,known:decisions-missing,missing,inequalities:steps}
}
function stages(){
 const w=new Machine(),p=[119200,118900,400000,310000,60600,39876]
 need(p.reduce((v,i)=>v+i,0)===Q)
 const untouched=w.current(),base=w.image(),seq=[]
 let last=p
 for(let i=1;i<=21;i++){
   const before=w.current()
   w.promote(before,7,2,true)
   const x=w.read(7,p,2,true),weights=w.image()
   need(x[0]>=last[0]&&x[1]>=last[1])
   need(same(p,w.read(7,p,1,true))&&same(p,w.read(7,p,2)))
   for(let n=0;n<32;n++)if(n!==7)need(same(p,w.read(n,p,2,true)))
   seq.push({step:i,gate:new DataView(weights.buffer).getUint32(28,true),x,
          gain_0:x[0]>last[0],gain_1:x[1]>last[1]})
   weights.fill(0);need(same(x,w.read(7,p,2,true)))
   last=x
 }
 need(same(last,project(p,3).x))
 const t=w.current()
 need(w.promote(t,7,2,true)===t)
 need(w.promote(t,9,2,false)===t)
 no(()=>w.undo(untouched))
 for(let j=20;j>=0;j--){
  w.undo(w.current())
  need(same(w.read(7,p,2,true),j?seq[j-1].x:p))
 }
 need(same(w.image(),base)&&w.current()!==untouched)
 no(()=>w.promote(untouched,7,2,true))
 no(()=>w.undo(w.current()))
 return {p,bytes:base.length,sequence:seq,restored:true}
}
function syntax(){
 const types=['eq','ne','lt','ge','gt','le'],hold={},table={},meta={}
 let checked=0
 for(let i=0;i<6;i++)for(let j=0;j<6;j++){
  const name='sample_'+i+'_'+j
  const a=['block pair(a:u64,b:u64,c:u64,d:u64)',
     '  u:bool = compare.'+types[i]+'(a,b)',
     '  v:bool = compare.'+types[j]+'(c,d)',
     '  r:bool = compare.'+types[(i+j)%2]+'(u,v)']
  const r=extract(a.join('\n')),lines=r.map(x=>x[0])
  const base=scan(a.join('\n'),lines)
  need(same(base,[0,0,2]))
  for(const n of lines)for(const op of types){
    const prefix=a.slice(0,n)
    prefix[n-1]=prefix[n-1].replace(/compare\.\w+/,'compare.'+op)
    prefix.push('  u:bool = const() {"value":false}')
    need(scan(prefix.join('\n'),[n])[0]===base[lines.indexOf(n)])
    checked++
  }
  hold[name]=r;table[name]=base;meta[name]={score:0}
 }
 // A bare type on a parameter, an unrelated producer or a name in an earlier block cannot license a change.
 const t=['block first(a:bool,b:bool)','  p:bool = compare.eq(a,b)','block next(a:bool,b:bool)',
   '  v:bool = unrelated(a,b)','  r:bool = compare.eq(v,p)','  t:bool = bool.or(a,b)',
   '  u:bool = const() {"value":true}','  w:bool = compare.eq(t,u)']
 need(same(scan(t.join('\n'),[2,5,8]),[0,0,2]))
 need(same(scan(t.join('\n'),[5,5]),[0,0]))
 no(()=>require('./checked.js')(t.join('\n'),[5,5]))
 need(typed(2)===63&&typed(2,true)===3)
 const panel={R14888:{},R15271:hold,R15274:{HeptaKernel:meta}}
 const result=score(scenario,cash(),panel,table,false,require('./project.js'))
 need(result.stats.every(s=>!s.violation))
 return {mutations:checked,duplicate_in_frozen_adapter:true,wrapper_rejects_duplicate:true,synthetic:result}
}
function witnesses(){
 const p=[2,2,6,1,1,1],x=project(p,PAIR).x
 const lost=2
 need(top(p)===lost&&top(x)!==lost&&x[lost]<p[lost])
 const stale=project([7,1,1,1,1,2],PAIR).x
 const now=[1,7,1,1,1,2]
 need(stale[1]<now[1]&&top(now)===1&&top(stale)!==1)
 const merged=project(x,4).x
 need(merged[0]<x[0]&&merged[1]<x[1])
 const wrongEquality=project([1,6,4,1,1,1],1).x
 need(wrongEquality[1]===1)
 const over=[2,1,4,1,1,1],r=project(over,PAIR).x,b=direct(over,PAIR)
 need(r[0]<b[0]&&r[1]>b[1])
 return {direct_better_on_class_zero:{over,r,b},invalid_contract:{p,x,lost},reused_fixed_row:{stale,now},unprotected_reassignment:{x,merged},
         false_singleton:{wrongEquality,legal_ne:1}}
}
const z={optimum:optimal(),ledger:account(),gates:stages(),tests:syntax(),witnesses:witnesses()}
z.refusals=reject
console.log(JSON.stringify(z,(k,v)=>typeof v==='number'&&!Number.isInteger(v)?Number(v.toFixed(9)):v,1))
