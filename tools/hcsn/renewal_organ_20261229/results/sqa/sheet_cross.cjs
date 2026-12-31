'use strict'
const {W,select,edits}=require('./sheet_types.cjs')
const {train,trial,diff,change}=require('./sheet_edit.cjs')
const {index,signal,push,counts,allowed,verify}=require('./sheet_guard.cjs')
const {variants}=require('./sheet_panel.cjs'),{arithmetic,sha}=require('./sheet_drive.cjs')
const fs=require('node:fs'),P=require('node:path'),J=JSON.stringify
const need=(x,k)=>{if(!x)throw Error(k)}
const control=variants().spec.g6[0]
function eq(a,b){
 for(let j=0;j<a.length;j++)if(a[j]!==b[j])return false
 return true
}
function touch(z,a){return z.pos[a.word]&a.test}
function hit(row,bit){return (row>>bit)&1}
function child(bank,a){return trial(bank,a.k,a.i,a.d)}
function apply(w,a){return change(w,a.k,a.i,a.d)}
function choices(used,bank){
 let out=[]
 for(let [j,k]of Object.keys(W).entries())for(let i=0;i<12;i++){
  if(used.has(k+'.'+i))continue
  for(let d of [-4,4]){
   let a={id:out.length,k,i,d,test:1<<i,word:2*j+(d<0)}
   let g=child(bank,a)
   out.push({...a,g,probe:signal(g)})
  }
 }
 return out
}
function solo(rows,base,a,gold){
 const hit=[],seq=[]
 let witness=-1
 for(let [i,{t,q}]of rows.entries()){
   let steps=base.traces[i],r=steps[0].r.slice(),c=steps[0].c.slice(),bits=0,vs=[]
   for(let [j,p]of q.entries()){
    const z=steps[j]
    let ans
    if(eq(z.r,r)&&eq(z.c,c)&&!touch(z,a)){
      bits|=base.hit[i]&(1<<j);ans=z.ans
    }else{
      ans=select(t,p,a.g,r,c)
      if(J(ans)===gold[i][j])bits|=1<<j
    }
    vs.push(ans)
    push(r,c,ans)
   }
   if(witness===-1&&(base.hit[i]&~bits))witness=i
   hit.push(bits);seq.push(J(vs))
 }
 return {hit,witness,sha256:sha(seq.join('\n')+'\n')}
}
function batch(rows,base,bank,a,b,slots,gold,force=false,retain=false){
 const merged=child(a.g,b),answers=[],bits=[],changes=[0,0,0,0]
 function one(i){
   const {t,q}=rows[i],steps=base.traces[i]
   let r=steps[0].r.slice(),c=steps[0].c.slice(),out=[],val=0
   for(let j=0;j<q.length;j++){
     const z=steps[j],mask=1<<j
     let y,correct
     if(!force&&eq(z.r,r)&&eq(z.c,c)){
       const left=touch(z,a),right=touch(z,b)
       if(!left&&!right){
         y=z.ans;correct=base.hit[i]&mask;changes[0]++
       }else{
         const u=left?a:b,v=left?b:a
         let memo=slots[i][j]
         if(!memo.has(u.id)){
           const h=u.probe(t,q[j],r,c)
           h.correct=J(h.ans)===gold[i][j]
           memo.set(u.id,h)
         }
         const active=memo.get(u.id)
         if(!touch(active,v)){
           y=active.ans;correct=active.correct;changes[1]++
         }else changes[2]++
       }
     }else changes[3]++
     if(y===undefined){
        y=select(t,q[j],merged,r,c)
        correct=J(y)===gold[i][j]
     }
     if(correct)val|=mask
     else if(!retain&&(base.hit[i]&mask))return false
     if(retain)out.push(y)
     push(r,c,y)
   }
   bits[i]=val
   if(retain)answers[i]=J(out)
   return true
 }
 for(let i of [a.single.witness,b.single.witness]){
  if(i<0||bits[i]!==undefined)continue
  if(!one(i))return {failed:1,changes}
 }
 for(let i=0;i<rows.length;i++)if(bits[i]===undefined&&!one(i))return {failed:2,changes}
 return {failed:0,changes,hit:bits,raw:retain?answers.join('\n')+'\n':null}
}
function synergy(rows,base,left,right,dual){
 let ans=[0,1].map(()=>({turns:0,dialogs:0}))
 for(let [i,{q,group}]of rows.entries()){
  let all=(1<<q.length)-1
  let v=[left[i],right[i],base[i]]
  for(let j=0;j<q.length;j++)ans[group].turns+=hit(dual[i],j)&&v.every(x=>!hit(x,j))
  ans[group].dialogs+=dual[i]===all&&v.every(x=>x!==all)
 }
 return ans
}
function space(rows,gold,bank,base,used){
 const candidates=choices(used,bank),log=[],short=[],single=[],summary={witness:0,late:0,full:0,steps:[0,0,0,0]}
 const slots=rows.map(({q})=>q.map(()=>new Map())),cnt=counts(rows,base.hit)
 for(let a of candidates){
   a.single=solo(rows,base,a,gold)
   single.push({k:a.k,i:a.i,d:a.d,sha256:a.single.sha256,delta:diff(rows,base.hit,a.single.hit)})
 }
 for(let a of candidates)for(let b of candidates){
   if(a.id>=b.id||a.k===b.k)continue
   let result=batch(rows,base,bank,a,b,slots,gold)
   let rec=[a.id,b.id,result.failed]
   for(let i=0;i<4;i++)summary.steps[i]+=result.changes[i]
   if(result.failed===1)summary.witness++
   else if(result.failed===2)summary.late++
   else{
    summary.full++
    let delta=diff(rows,base.hit,result.hit),ok=delta.map((d,i)=>allowed(d,d,cnt[i],true))
    need(delta.every(x=>!x.turn_loss&&!x.all_loss),'protection')
    rec.push(delta.map(d=>[d.turn_gain,d.all_gain,d.late_gain,d.positive]),ok.map(Number))
    if(ok[0])short.push({a:a.id,b:b.id,order:log.length,delta,accept:ok[1]})
   }
   log.push(rec)
 }
 short.sort((a,b)=>{
  let x=a.delta[0],y=b.delta[0]
  return y.all_gain-x.all_gain||y.turn_gain-x.turn_gain||y.positive-x.positive||a.order-b.order
 })
 const pick=short.find(x=>x.accept)??null
 summary.memo=slots.reduce((x,arr)=>x+arr.reduce((a,m)=>a+m.size,0),0)
 return {candidates,single,log,pick,summary,eligible:short.length,pass:short.filter(x=>x.accept).length}
}
function run(dir,dst){
 const {rows,gold,obs,parts}=train(dir)
 let w=change(W,'what',4,-4),g={...control,...arithmetic(w)},base=index(rows,g,gold)
 need(sha(base.raw)==='26c52c80148bfa7d1bc32c127be07b034943dcae60b02d8c40f0157e69153341','root')
 fs.mkdirSync(dst,{mode:0o700})
 const save=(name,b)=>{fs.writeFileSync(P.join(dst,name),b,{flag:'wx',mode:0o600});return sha(b)}
 const hist=[],used=new Set(['what.4'])
 for(let gen=1;gen<=3;gen++){
   const z=space(rows,gold,g,base,used)
   const {pick,summary,single,log,candidates}=z
   const rec={gen,eligible:z.eligible,pass:z.pass,pick,summary,count:log.length,
     single:save('single'+gen+'.json',J(single)+'\n'),pairs:save('cross'+gen+'.json',J(log)+'\n')}
   hist.push(rec)
   console.log(gen,log.length,summary.witness,summary.late,summary.full,z.eligible,z.pass,pick?.order)
   if(!pick)break
   const a=candidates[pick.a],b=candidates[pick.b]
   let next=apply(apply(w,a),b),ng={...control,...arithmetic(next)},nb=index(rows,ng,gold)
   const undo=o=>({...o,d:-o.d})
   need(J(apply(apply(next,undo(b)),undo(a)))===J(w),'undo')
   for(let x of [a,b]){
     let state=index(rows,x.g,gold)
     need(sha(state.raw)===x.single.sha256,'single replay')
   }
   need(J(diff(rows,base.hit,nb.hit))===J(pick.delta),'score')
   let projected=verify(next,obs,nb.raw)
   let check=batch(rows,base,g,a,b,rows.map(({q})=>q.map(()=>new Map())),gold,false,true)
   need(check.raw===nb.raw&&J(check.hit)===J(nb.hit),'cache')
   rec.synergy=synergy(rows,base.hit,a.single.hit,b.single.hit,nb.hit)
   for(let x of [a,b])used.add(x.k+'.'+x.i)
   rec.versions=[single[a.id],single[b.id]]
   rec.params=save('x'+gen+'_weights.json',projected)
   rec.output=save('x'+gen+'.jsonl',nb.raw)
   rec.scores=counts(rows,nb.hit)
   console.log('written',a.k,a.i,a.d,b.k,b.i,b.d,J(rec.synergy))
   w=next;g=ng;base=nb
 }
 save('receipt.json',J({parts,hist},null,1)+'\n')
}
if(require.main===module)run(...process.argv.slice(2))
module.exports={choices,solo,batch,space,run}
