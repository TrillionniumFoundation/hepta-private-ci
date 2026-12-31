'use strict'
// Per-dialog causal replay with exact skipping by accessed address and visible state.
// Only TRAIN can be decoded. Mutate a single integer at a time, never the base file.
const {W,edits,select}=require('./sheet_types.cjs')
const {train,diff,change,trial}=require('./sheet_edit.cjs')
const {variants,build}=require('./sheet_panel.cjs')
const {arithmetic,sha}=require('./sheet_drive.cjs')
const fs=require('node:fs'),P=require('node:path'),J=JSON.stringify
function need(x,k){if(!x)throw Error(k)}
const heads=Object.keys(W),keys=Object.fromEntries(heads.map((k,j)=>[k,2*j]))
const control=variants().spec.g6[0]
function signal(g){
 const bank={...g}
 let pos,common
 for(let k of heads){
   const gate=['use','pair','valid'].includes(k),j=keys[k]
   bank[k]=new Proxy(g[k],{get(a,key){
    const n=+key,s=a[n]
    if(gate){
      if(s>-4&&s<=0)pos[j]|=n
      if(s>0&&s<=4)pos[j+1]|=n
    }else{
      pos[j]|=n;common[j]&=n
    }
    return s
   }})
 }
 function scan(t,p,r,c){
   pos=new Uint16Array(16);common=new Uint16Array(16).fill(4095)
   const ans=select(t,p,bank,r,c)
   for(let k of ['what','unit','eq'])pos[keys[k]]&=~common[keys[k]]
   if(!c.some(x=>x&128))pos[keys.owner]=0
   for(let k of ['what','owner','unit','eq','anchor'])pos[keys[k]+1]=pos[keys[k]]
   return {ans,pos}
 }
 return scan
}
function push(r,c,y){
 for(let i=0;i<r.length;i++)r[i]=(r[i]&128)>>1
 c.fill(0)
 for(let [i,j]of y){r[i]|=128;c[j]=128}
}
function index(rows,g,gold){
 const scan=signal(g),hit=[],traces=[],bytes=[]
 for(let [i,{t,q}]of rows.entries()){
  const r=t.rows.map(()=>0),c=t.cols.map(()=>0),seq=[]
  let bits=0
  for(let j=0;j<q.length;j++){
    let {ans,pos}=scan(t,q[j],r,c)
    if(J(ans)===gold[i][j])bits|=1<<j
    seq.push({r:r.slice(),c:c.slice(),ans,pos})
    push(r,c,ans)
  }
  hit.push(bits);traces.push(seq);bytes.push(J(seq.map(z=>z.ans)))
 }
 return {hit,traces,raw:bytes.join('\n')+'\n'}
}
function same(a,b){
 for(let i=0;i<a.length;i++)if(a[i]!==b[i])return false
 return true
}
function replay(src,model,gold,idx,op,retain=false,force=false){
 const {i,k,d}=op,mask=1<<i,id=keys[k]+(d<0),hit=[],answers=[]
 let calls=0,history=0,skip=0
 for(let u=0;u<src.length;u++){
   let seq=idx.traces[u],r=seq[0].r.slice(),c=seq[0].c.slice(),val=0,y=[]
   let {t,q}=src[u]
   for(let j=0;j<seq.length;j++){
     let z=seq[j],ans
     if(!force&&!(mask&z.pos[id])&&same(r,z.r)&&same(c,z.c)){
       val|=idx.hit[u]&(1<<j);ans=z.ans;skip++
     }else{
       calls++;history+=!same(r,z.r)||!same(c,z.c)
       ans=select(t,q[j],model,r,c)
       if(J(ans)===gold[u][j])val|=1<<j
     }
     if(retain)y.push(ans)
     push(r,c,ans)
   }
   if(retain)answers.push(J(y));hit.push(val)
 }
 return {stats:{calls,history,skip},hit,raw:retain?answers.join('\n')+'\n':null}
}
function counts(rows,hit){
 let v=[0,1].map(()=>({dialogs:0,turns:0,first:0,later:0}))
 for(let [i,{group,q}]of rows.entries()){
   let a=hit[i],s=v[group]
   s.dialogs+=a===(1<<q.length)-1;s.first+=a&1
   for(let j=0;j<q.length;j++)s.turns+=a>>j&1
   s.later=s.turns-s.first
 }
 return v
}
function allowed(delta,prior,initial,safe){
 const a=delta.all_gain,b=delta.all_loss,x=delta.turn_gain,y=delta.turn_loss,l=delta.late_gain-delta.late_loss
 if(!(a>b&&x>y&&x-y>=l&&l>=0&&delta.positive>delta.negative))return false
 if(safe)return !y
 return a>=3*b&&x>=3*y&&50*prior.all_loss<=initial.dialogs&&50*prior.turn_loss<=initial.turns
}
function rank(x,y){
 const value=v=>[v.all_gain-3*v.all_loss,v.turn_gain-3*v.turn_loss,v.positive-v.negative,-v.turn_loss]
 const a=value(x.delta[0]),b=value(y.delta[0])
 for(let i=0;i<a.length;i++)if(a[i]!==b[i])return b[i]-a[i]
 return x.order-y.order
}
function verify(w,obs,raw){
 const {bank,projection}=edits(w)
 const spec={z:[{...control,...bank},'hcsn','hcsn',255,255,()=>select]}
 const actual=obs.map(([t,q])=>{
  let f=build(t,spec)
  return J(q.map(text=>f(text).z))
 }).join('\n')+'\n'
 need(actual===raw,'projected address and state replay')
 return J(projection)+'\n'
}
function run(train_dir,dst,path){
 const {obs,rows,gold,parts}=train(train_dir)
 need(path==='guard'||path==='safe','mode')
 fs.mkdirSync(dst,{mode:0o700})
 const save=(k,b)=>fs.writeFileSync(P.join(dst,k),b,{flag:'wx',mode:0o600})
 const versions=[],trace=[],used=new Set()
 let w=W,bank={...control,...arithmetic(w)},base=index(rows,bank,gold)
 const root=base.hit.slice(),initial=counts(rows,root)
 need(sha(base.raw)==='dc5ebf22e3fc60f5931369fc0d946fc71c7f1a8804c2773cf42d92ed910ac144','initial')
 function capture(tag,pick=null){
   const data=verify(w,obs,base.raw),scores=counts(rows,base.hit)
   save(tag+'_weights.json',data);save(tag+'.jsonl',base.raw)
   versions.push({tag,pick,scores,root:diff(rows,root,base.hit),parameters:sha(data),predictions:sha(base.raw)})
   console.log(tag,pick?.k,pick?.i,pick?.d,scores[0].dialogs+scores[1].dialogs,scores[0].turns+scores[1].turns)
 }
 capture('parent')
 for(let gen=1;gen<=8;gen++){
   const options=[]
   for(let k of heads)for(let i=0;i<12;i++){
     if(used.has(k+'.'+i))continue
     for(let d of [-4,4]){
       const op={order:options.length,k,i,d},g=trial(bank,k,i,d)
       const y=replay(rows,g,gold,base,op)
       const delta=diff(rows,base.hit,y.hit),old=diff(rows,root,y.hit)
       need(y.stats.calls+y.stats.skip===12276,'count')
       const ok=[0,1].map(j=>allowed(delta[j],old[j],initial[j],path==='safe'))
       options.push({...op,delta,old,ok,work:y.stats})
     }
   }
   const proposals=options.filter(v=>v.ok[0]).sort(rank),picked=proposals.find(v=>v.ok[1])
   let triallog={gen,count:options.length,proposals:proposals.map(v=>v.order),picked:picked?.order??null,options}
   trace.push(triallog)
   console.log('trials',gen,options.length,proposals.length,picked?.order)
   if(!picked)break
   const {k,i,d}=picked,neww=change(w,k,i,d)
   const next={...control,...arithmetic(neww)},full=index(rows,next,gold),partial=replay(rows,trial(bank,k,i,d),gold,base,picked,true)
   need(partial.raw===full.raw&&J(partial.hit)===J(full.hit),'counterfactual mismatch')
   need(J(diff(rows,base.hit,full.hit))===J(picked.delta),'delta')
   need(J(change(neww,k,i,-d))===J(w),'rollback')
   used.add(k+'.'+i)
   bank=next;base=full;w=neww;capture('v'+gen,picked)
 }
 const traceFiles=trace.map(z=>{
   const raw=J(z)+'\n',n='trials_'+z.gen+'.json';save(n,raw)
   return [n,sha(raw),z.count,z.picked]
 })
 const report={parts,versions,path,traceFiles}
 save('receipt.json',J(report,null,1)+'\n')
}
if(require.main===module)run(...process.argv.slice(2))
module.exports={signal,push,index,replay,counts,allowed,rank,verify,run}
