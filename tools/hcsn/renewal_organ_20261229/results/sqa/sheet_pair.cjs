'use strict'
const {W,edits,select}=require('./sheet_types.cjs')
const {train,change,trial,diff}=require('./sheet_edit.cjs')
const {index,verify,counts,push,allowed}=require('./sheet_guard.cjs')
const {sha,arithmetic}=require('./sheet_drive.cjs'),{variants}=require('./sheet_panel.cjs')
const fs=require('node:fs'),P=require('node:path'),J=JSON.stringify
const keys=Object.keys(W),control=variants().spec.g6[0]
function need(x,k){if(!x)throw Error(k)}
function *ops(used){
 let legal=(k,i)=>!used.has(k+'.'+i)
 let order=0
 for(let n of [1,2])for(let [j,k]of keys.entries())for(let i=0;i<12;i++)if(legal(k,i)){
  if(n===1)for(let d of [-4,4])yield {k,j,steps:[[i,d]],order:order++}
  if(n===2)for(let a=i+1;a<12;a++)if(legal(k,a))for(let d of [-4,4])for(let b of [-4,4])
    yield {k,j,steps:[[i,d],[a,b]],order:order++}
 }
}
function high(rows,bank,gold){
 const probe={...bank},budget=[]
 for(let j of [4,6,7]){
  let k=keys[j]
  need(['use','valid','pair'].includes(k),'gate')
  probe[k]=new Proxy(bank[k],{get(g,idx){
    const n=+idx,s=g[n]
    if(-8<s&&s<=0)budget[2*j]|=n
    if(0<s&&s<=8)budget[2*j+1]|=n
    return s
  }})
 }
 let base=index(rows,bank,gold),total=0
 // The replay decision has no access to labels.
 for(let [i,{t,q}]of rows.entries())for(let [j,p]of q.entries()){
   const z=base.traces[i][j];budget.length=0
   let a=select(t,p,probe,z.r,z.c)
   need(J(a)===J(z.ans),'probe')
   for(let k=0;k<budget.length;k++)z.pos[k]|=(budget[k]||0)
   total++
 }
 return base
}
function equal(a,b){for(let i=0;i<a.length;i++)if(a[i]!==b[i])return false;return true}
function forward(rows,g,gold,base,op,whole=false,force=false){
 const {k,j,steps}=op
 const v=steps.reduce((b,[i,d])=>trial(b,k,i,d),g)
 let u=0,h=0
 for(let [i,d]of steps){if(d>0)u|=1<<i;else h|=1<<i}
 let hit=[],calls=0,skip=0,history=0,changed=0,out=[]
 for(let a=0;a<rows.length;a++){
   const seq=base.traces[a],{t,q}=rows[a]
   let bits=0,r=seq[0].r.slice(),c=seq[0].c.slice(),y=[]
   for(let z=0;z<q.length;z++){
    const b=seq[z],flag=1<<z
    let ans
    if(!force&&!(b.pos[2*j]&u)&&!(b.pos[2*j+1]&h)&&equal(r,b.r)&&equal(c,b.c)){
      ans=b.ans;bits|=base.hit[a]&flag;skip++
    }else{
      calls++;history+=!equal(r,b.r)||!equal(c,b.c)
      ans=select(t,q[z],v,r,c)
      let encoded=J(ans)
      if(encoded===gold[a][z])bits|=flag
      else if(!whole&&(base.hit[a]&flag))return {fail:true,calls,skip,history}
      changed+=encoded!==J(b.ans)
    }
    if(whole)y.push(ans)
    push(r,c,ans)
   }
   hit.push(bits)
   if(whole)out.push(J(y))
 }
 return {fail:false,calls,skip,history,changed,hit,raw:whole?out.join('\n')+'\n':null}
}
function run(trainDir,dst,max=6){
 let {rows,gold,obs,parts}=train(trainDir)
 fs.mkdirSync(dst,{mode:0o700})
 const save=(name,data)=>fs.writeFileSync(P.join(dst,name),data,{flag:'wx',mode:0o600})
 const used=new Set(['what.4']),generations=[],tally=[]
 let w=change(W,'what',4,-4),g={...control,...arithmetic(w)},base=high(rows,g,gold)
 need(sha(base.raw)==='26c52c80148bfa7d1bc32c127be07b034943dcae60b02d8c40f0157e69153341','root')
 function report(name,op,mid=[]){
   let proj=verify(w,obs,base.raw)
   save(name+'_weights.json',proj);save(name+'.jsonl',base.raw)
   let score=counts(rows,base.hit)
   generations.push({name,op,mid,score,params:sha(proj),predictions:sha(base.raw)})
   console.log(name,op?.k,J(op?.steps),score[0].dialogs+score[1].dialogs,score[0].turns+score[1].turns)
 }
 report('start',null)
 for(let gen=1;gen<=max;gen++){
  let before=counts(rows,base.hit),records=[],cases=[]
  for(let op of ops(used)){
    let a=forward(rows,g,gold,base,op)
    let v=[op.k,op.steps,a.calls,a.skip,a.history]
    if(!a.fail){
     let delta=diff(rows,base.hit,a.hit)
     let pass=delta.map((x,j)=>allowed(x,x,before[j],true))
     v.push(a.changed,delta.map(x=>[x.turn_gain,x.all_gain,x.late_gain,x.positive]),pass)
     if(pass[0])cases.push({op,delta,pass})
    }
    records.push(v)
  }
  cases.sort((a,b)=>{
   let x=a.delta[0],y=b.delta[0]
   return y.all_gain-x.all_gain||y.turn_gain-x.turn_gain||y.positive-x.positive||
     a.op.steps.length-b.op.steps.length||a.op.order-b.op.order
  })
  let pick=cases.find(v=>v.pass[1])??null
  const file='pair_'+gen+'.json',trace=J(records)+'\n';save(file,trace)
  tally.push({file,count:records.length,sha256:sha(trace),lossStop:records.filter(x=>x.length===5).length,eligible:cases.length,both:cases.filter(v=>v.pass[1]).length,winner:pick?.op.order??null})
  console.log('enumerated',gen,records.length,cases.length,pick?.op.order)
  if(!pick)break
  const {op}=pick,{k,j,steps}=op
  let full=forward(rows,g,gold,base,op,true),mid=[]
  if(steps.length===2){
    let alt=steps.map(step=>forward(rows,g,gold,base,{k,j,steps:[step]},true,true))
    let joint=[0,1].map(()=>({turns:0,dialogs:0}))
    for(let [u,row]of rows.entries()){
      let v=joint[row.group],mask=(1<<row.q.length)-1
      for(let x=1;x<=mask;x<<=1)v.turns+=!!(full.hit[u]&x)&&!((alt[0].hit[u]|alt[1].hit[u]|base.hit[u])&x)
      v.dialogs+=full.hit[u]===mask&&base.hit[u]!==mask&&alt.every(y=>y.hit[u]!==mask)
    }
    mid={separate:alt.map(y=>({sha256:sha(y.raw),delta:diff(rows,base.hit,y.hit)})),joint}
  }
  const apply=(state,direction)=>steps.reduce((m,[i,d])=>change(m,k,i,d*direction),state)
  let next=apply(w,1)
  need(J(w)===J(apply(next,-1)),'undo')
  let b={...control,...arithmetic(next)},z=high(rows,b,gold)
  need(z.raw===full.raw&&J(diff(rows,base.hit,z.hit))===J(pick.delta),'accept')
  w=next;g=b;base=z
  for(let [i]of steps)used.add(k+'.'+i)
  report('p'+gen,op,mid)
 }
 save('pair_receipt.json',J({generations,tally,parts},null,1)+'\n')
}
if(require.main===module)run(...process.argv.slice(2))
module.exports={high,ops,forward,run}
