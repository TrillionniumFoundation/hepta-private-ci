'use strict'
// Table maps each holdout name to scan(source, rows.map(v=>v[0])).
// The stream adapter passes no labels to offer() or account.post(null).
function score(scenario,m,panel,table,strict,support){
 const {project,direct,typed,shadow,top,ALL,PAIR}=support
 const need=b=>{if(!b)throw Error('support scoring invariant')}
 const hold=panel.R15271,meta=panel.R15274.HeptaKernel
 const names=Object.keys(hold).filter(k=>!strict||meta[k].score<.60)
 const coverage=[0,0,0],atleast=[0,0,0],outside=[0,0,0]
 const stats=['parent','both','direct','one'].map(name=>({name,files:0,better:0,worse:0,
   positions:0,hits:0,new_hits:0,lost_hits:0,changed:0,top_changes:0,strict:0,
   position:0,file:0,peak_prefix:0,evidenced_gain:0,worst_gain:0}))
 let f=0,i=0,account=null,pending=null,loss,seen
 function offer(base,candidate){
   need(!pending&&f<names.length)
   if(i===0){
    account=shadow(m)
    loss=stats.map(()=>0)
    seen=[0,0,0]
   }
   const n=table[names[f]][i],mask=typed(n,true),p=m.simplex(base),q=m.simplex(candidate)
   const both=account.offer(p,q,mask),one=project(p,n?PAIR:ALL)
   const x=[p,both.x,direct(p,mask),one.x]
   need(both.control.every((a,j)=>a===p[j]))
   pending={p,n,x}
   const lower=[0,Math.log(both.num/both.den),Math.log(Math.min(...x[2].map((a,j)=>(mask>>j)&1?a/p[j]:Infinity))),Math.log(one.num/one.den)]
   coverage[n]++;seen[n]++
   for(let a=0;a<stats.length;a++){
     const s=stats[a]
     s.strict+=+(lower[a]>0)
     s.worst_gain+=lower[a]
     s.changed+=+x[a].some((v,j)=>p[j]!==v)
     s.top_changes+=+(top(x[a])!==top(p))
   }
   need(account.post(null)===m.K)
 }
 function reveal(y){
   need(pending&&Number.isInteger(y)&&y>=0&&y<6)
   const {p,n,x}=pending
   if(y>=2)outside[n]++
   for(let a=0;a<stats.length;a++){
     const s=stats[a],r=x[a]
     const hit=top(r)===y,before=top(p)===y
     s.hits+=+hit;s.new_hits+=+(hit&&!before);s.lost_hits+=+(before&&!hit)
     s.positions++
     const cost=-Math.log(r[y]/m.U)
     s.position+=cost;loss[a]+=cost
     s.peak_prefix=Math.max(s.peak_prefix,loss[a]-loss[0])
     s.evidenced_gain+=Math.log(r[y]/p[y])
   }
   i++;pending=null
 }
 function end(){
   need(!pending&&i===table[names[f]].length&&i===hold[names[f]].length&&account.archive().steps===i)
   seen.forEach((v,k)=>atleast[k]+=+(v>0))
   for(let a=0;a<stats.length;a++){
    const s=stats[a]
    s.file+=loss[a]/i
    s.files++;s.better+=+(loss[a]<loss[0]-1e-10);s.worse+=+(loss[a]>loss[0]+1e-10)
   }
   i=0;f++
 }
 const ref=scenario(panel.R14888,hold,meta,strict,{offer,reveal,end})
 need(f===names.length&&i===0&&ref.past===stats[0].positions)
 for(const s of stats){
   s.file/=f;s.position/=s.positions
   s.violation=(s.name==='parent'?0:outside[2]+(s.name==='one'?outside[1]:0))>0||
       s.lost_hits!==0||s.peak_prefix>1e-9||s.worse>0||s.evidenced_gain+1e-9<s.worst_gain
 }
 return {coverage,outside,atleast,stats}
}
module.exports=score
