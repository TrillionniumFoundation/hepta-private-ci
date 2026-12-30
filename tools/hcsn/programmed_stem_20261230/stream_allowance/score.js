'use strict'
function testLedger(cell,makeCash) {
 const m=makeCash()
 const cost=(p,y)=>-Math.log(p[y]/m.U)
 const arg=p=>p.indexOf(Math.max(...p))
 const check=x=>{if(!x)throw Error('ledger failure')}
 const plans=[['parent',0],['candidate',null],['small',256],['cap',16384],['carry',16384],['missing',16384],['tenth',16384],['large',131072]]
 const source=Object.fromEntries(plans.map(([name,units])=>[name,{
     units,limit:name==='carry'?m.K*2:m.K+(units||0),position:0,file:0,hits:0,files:0,wins:0,
     losses:0,changed:0,edits:0,prefix:0,closed:0,missing:0,reversed:0,new_hits:0,lost_hits:0}]))
 let live=null,index=0,count=0,cache
 function start(){
    live=plans.map(([name,u])=>({name,u,s:source[name],loss:0,n:0,trace:[],
         account:u==null?null:m.branch(m.K+u,source[name].limit)}))
 }
 function offer(base,candidate){
    if(!live)start()
    if(cache)throw Error('feedback missing')
    const p=m.simplex(base),q=m.simplex(candidate)
    cache={p,q}
    for(let arm of live){
       const r=arm.account?arm.account.offer(p,q):q
       arm.r=r;arm.guess=arg(r)
       arm.s.changed+=+r.some((x,i)=>x!==p[i])
       arm.s.edits+=+(arm.guess!==arg(p))
    }
 }
 function reveal(y){
    const old=arg(cache.p)===y
    for(let arm of live){
       const {r,s,account,name,u}=arm
       const hidden=name==='missing'||(name==='tenth'&&index%10!==0)
       if(hidden)s.missing++
       const value=cost(r,y)
       arm.loss+=value
       arm.n++
       s.position+=value
       s.hits+=+(arm.guess===y)
       s.new_hits+=+(!old&&arm.guess===y)
       s.lost_hits+=+(old&&arm.guess!==y)
       const excess=arm.loss-live[0].loss
       s.prefix=Math.max(s.prefix,excess)
       if(account){
          account.post(hidden?null:y)
          check(excess<=Math.log((m.K+u)/account.value)+1e-7)
          s.closed+=+(account.value===m.K)
       }
    }
    cache=null
    count++;index++
 }
 function end(){
    check(live&&!cache)
    for(let arm of live){
       let s=arm.s
       s.file+=arm.loss/arm.n
       s.wins+=+(arm.loss<live[0].loss-1e-10)
       s.losses+=+(arm.loss>live[0].loss+1e-10)
       s.files++
       if(arm.account){
          check(arm.account.archive().steps===arm.n)
          s.reversed+=arm.n
       }
    }
    live=null
    index=0
 }
 function run(warm,hold,audit,strict){
    const parent=cell(warm,hold,audit,strict,{offer,reveal,end})
    check(parent.past===count)
    for(const arm of Object.values(source)){
       check(arm.files===parent.count)
       arm.file/=arm.files;arm.position/=count
       check(arm.hits===source.parent.hits+arm.new_hits-arm.lost_hits)
    }
    check(source.parent.changed===0)
    return {count,files:parent.count,source}
 }
 return {run}
}
if(typeof module!=='undefined')module.exports=testLedger
