'use strict'
module.exports=(old,current,m,build)=>{
 let key=rows=>rows.map(x=>x[1]).join(',')
 const t=new Set(Object.values(old.panels.R15271).map(key))
 const {panels,inventory}=current
 let {HeptaKernel:k}=panels.R15274
 let drops=0
 for(let name of Object.keys(k)){
    if(k[name].score===0&&t.has(key(panels.R15271[name]))){
       k[name].score=1
       drops++
    }
 }
 let r=m.run(panels),ref={details:{}}
 for(let [n,v] of Object.entries(r.details)){
    let name=(n.startsWith('HeptaKernel')?'warm':'cold')+(n.endsWith('strict')?'/unique':'/all')
    ref.details[name]=v
 }
 let out=build.assess(panels,ref)
 const judge={}
 for(let [label,v] of Object.entries(out)){
    let a=v.metrics.source_safe,b=v.metrics.cold_reset
    let avg=a.file<b.file&&a.micro<=b.micro&&a.hit>=b.hit
    let stable=!a.worse
    judge[label]={avg,stable,enough:v.count>=10,added:a.hit-b.hit,delta:a.file-b.file}
 }
 const promote=Object.values(judge).every(x=>x.avg&&x.stable&&x.enough)
 const counts=inventory.stats.map(([id,n,u],i)=>[id,n,u,+(Object.values(k)[i].score<.6)])
 return {promote,judge,out,drops,counts,empty:inventory.empty,bad:inventory.bad}
}
