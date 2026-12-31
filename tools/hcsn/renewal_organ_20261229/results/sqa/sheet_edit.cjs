'use strict'
// CPU coordinate edits. Only the scorer receives TRAIN gold. No dev/test reader.
const {weights,planes,arithmetic,sha}=require('./sheet_drive.cjs')
const {action,staticRead,session}=require('./sheet_model.cjs')
const {describe}=require('./sheet_terms.cjs')
const {locate}=require('./sheet_parse.cjs')
const fs=require('node:fs'),path=require('node:path'),J=JSON.stringify
const ensure=(ok,x)=>{if(!ok)throw Error(x)}
const parse=(d,p,h)=>{
 let b=fs.readFileSync(path.join(d,p+'.jsonl'))
 ensure(sha(b)===h,p);return b.toString('utf8').trimEnd().split('\n').map(x=>JSON.parse(x))
}
function train(dir){
 const obs=parse(dir,'input','79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2')
 const gold=parse(dir,'key','ff4c5d32025e337c4d5e4b34b4594082a73eed8a7038f807a8c14acdd0844c28')
 const tables=new Map(),rows=[],parts=[new Set(),new Set()]
 for(let [i,[b,qs]] of obs.entries()){
  let h=sha(J(b)),j=parseInt(h.slice(0,2),16)&1;parts[j].add(h)
  if(!tables.has(h))tables.set(h,describe(b))
  let t=tables.get(h)
  rows.push({t,q:qs.map(x=>locate(t,x)),group:j,tab:h})
 }
 ensure(tables.size===692&&rows.length===4257&&gold.length===4257,'train')
 return {obs,rows,gold:gold.map(a=>a.map(J)),parts:parts.map(s=>s.size)}
}
function fixed(rows,g){return rows.map(({t,q})=>q.map(p=>staticRead(t,p,g)))}
function one({t,q},g,cache){
 const rr=Array(t.n).fill(0),cc=Array(t.cols.length).fill(0),out=[]
 for(let j=0;j<q.length;j++){
  const xy=action(t,q[j],g,rr,cc,null,cache?.[j])
  for(let i=0;i<rr.length;i++)rr[i]>>=1
  for(let i=0;i<cc.length;i++)cc[i]>>=1
  for(const [i,k]of xy){rr[i]|=128;cc[k]|=128}
  out.push(xy)
 }
 return out
}
function score(rows,gold,g,cache=null,retain=false){
 const all=[],files=[]
 for(let i=0;i<rows.length;i++){
  const y=one(rows[i],g,cache?.[i])
  if(retain)files.push(J(y))
  let byte=0
  for(let j=0;j<y.length;j++)if(J(y[j])===gold[i][j])byte|=1<<j
  all.push(byte)
 }
 return {hit:all,raw:retain?files.join('\n')+'\n':null}
}
function count(x){let z=0;for(;x;x&=x-1)z++;return z}
function diff(rows,old,next){
 let m=[0,1].map(()=>({turn_gain:0,turn_loss:0,all_gain:0,all_loss:0,late_gain:0,late_loss:0,positive:0,negative:0})),tab=new Map()
 for(let i=0;i<rows.length;i++){
  if(old[i]===next[i])continue
  const {group,tab:key,q}=rows[i],par=m[group],complete=(1<<q.length)-1
  const a=old[i],b=next[i],win=+(b===complete),loss=+(a===complete)
  par.turn_gain+=count(b&~a);par.turn_loss+=count(a&~b)
  par.late_gain+=count(b&~a&~1);par.late_loss+=count(a&~b&~1)
  par.all_gain+=win;par.all_loss+=loss
  if(win||loss)tab.set(key,(tab.get(key)||0)+win-loss)
 }
 for(let [k,z]of tab){let p=m[parseInt(k.slice(0,2),16)&1];p.positive+=z>0;p.negative+=z<0}
 return m
}
const good=(x,strict)=>x.all_gain>x.all_loss&&x.turn_gain>x.turn_loss&&x.late_gain>=x.late_loss&&
 x.positive>x.negative&&x.all_gain>=2*x.all_loss&&x.turn_gain>=2*x.turn_loss&&(!strict||!x.turn_loss)
function rank(p,q){
 const f=x=>[x.all_gain-2*x.all_loss,x.turn_gain-2*x.turn_loss,x.positive-x.negative,x.late_gain-x.late_loss,-x.turn_loss]
 let a=f(p.delta[0]),b=f(q.delta[0])
 for(let j=0;j<a.length;j++)if(a[j]!==b[j])return b[j]-a[j]
 return p.order-q.order
}
function change(w,k,i,d){return {...w,[k]:w[k].map((x,j)=>x+(i===j?d:0))}}
function trial(g,k,i,d){
 const h=g[k].slice()
 for(let j=0;j<h.length;j++)if(j>>i&1)h[j]+=d
 return {...g,[k]:h}
}
function certify(model,obs,expect){
 const raw=obs.map(([b,qs])=>{const v=session(b,'hcsn',model.bank);return J(qs.map(x=>v.turn(x)))}).join('\n')+'\n'
 ensure(expect===raw,'replay disagreement')
 return sha(raw)
}
function run(dir,dst,strict=true,max=6){
 fs.mkdirSync(dst,{mode:0o700})
 const {rows,obs,gold,parts}=train(dir),save=(n,x)=>fs.writeFileSync(path.join(dst,n),x,{flag:'wx'})
 let w=weights,used=new Set(),g=arithmetic(w),versions=[],trials=[]
 let base=score(rows,gold,g,null,true)
 ensure(sha(base.raw)==='b5af053383f648af99b6ba5194eedd4fcca514e5ae41c9c8bdfb36f3881c6fcc','seed mismatch')
 let root=base.hit
 function record(name,pick=null){
  let model=planes(w),output=certify(model,obs,base.raw),table=J(model.projection)+'\n'
  save(name+'.jsonl',base.raw);save(name+'_weights.json',table)
  const totals=base.hit.reduce((x,a,i)=>[x[0]+count(a),x[1]+(a===(1<<rows[i].q.length)-1)],[0,0])
  let rec={name,output,parameters:sha(table),totals,pick,versus_root:diff(rows,root,base.hit)}
  versions.push(rec);console.log(name,...totals,pick?.k,pick?.i,pick?.d)
 }
 record('seed')
 for(let gen=1;gen<=max;gen++){
  const cache=fixed(rows,g),cases=[]
  for(let k in w)for(let i=0;i<12;i++){
   if(used.has(k+'.'+i))continue
   for(let d of [-8,8]){
    const newg=trial(g,k,i,d)
    const changedStatic=k==='cell'||k==='ask'||k==='measure'
    const b=score(rows,gold,newg,changedStatic?null:cache)
    const delta=diff(rows,base.hit,b.hit)
    cases.push({order:cases.length,k,i,d,delta})
   }
  }
  const proposal=cases.filter(o=>good(o.delta[0],strict)).sort(rank)
  const best=proposal.find(o=>good(o.delta[1],strict))
  trials.push({gen,count:cases.length,proposal:proposal.map(x=>x.order),selected:best?.order??null,cases})
  console.log('tested',gen,cases.length,proposal.length,best?.order)
  if(!best)break
  const {k,i,d}=best,keep=w
  w=change(w,k,i,d);used.add(k+'.'+i)
  ensure(J(change(w,k,i,-d))===J(keep),'rollback')
  g=arithmetic(w)
  let v=score(rows,gold,g,null,true)
  ensure(J(diff(rows,base.hit,v.hit))===J(best.delta),'rescore')
  base=v;record('g'+gen,best)
 }
 let trace=J(trials)+'\n';save('edits.json',trace)
 save('generations.json',J({parts,strict,max,versions,trace:sha(trace),
  count:trials.reduce((z,x)=>z+x.count,0),sessions:rows.length,turns:12276},null,1)+'\n')
}
if(require.main===module){
 const [dir,dst,mode]=process.argv.slice(2)
 ensure(['strict','bounded'].includes(mode),'mode');run(dir,dst,mode==='strict')
}
module.exports={train,one,score,fixed,diff,good,rank,change,trial,certify}
