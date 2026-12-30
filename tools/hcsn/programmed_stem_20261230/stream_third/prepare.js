'use strict'
module.exports=(read,inputs,list,extract)=>{
 const warm=Object.fromEntries(['R14888','R14889'].flatMap((k,i)=>Object.entries(inputs[k]).map(([p,r])=>[String(i)+'/'+p,r])))
 const key=r=>r.map(x=>x[1]).join(',')
 const taken=new Set(Object.values(warm).map(key)), hold={},audit={}, empty=[],bad=[],stats=[]
 let positions=0,unique=0
 for(let row of list.trim().split('\n').slice(1)){
    const [oid,size,go,path]=row.split('\t')
    if(go!=='1')continue
    const s=read(oid,Number(size))
    let values
    try{values=extract(s)}catch(e){bad.push([path,e.message]);continue}
    if(!values.length){empty.push(path);continue}
    const words=key(values),keep=!taken.has(words)
    taken.add(words)
    hold[path]=values
    audit[path]={n:values.length,score:keep?0:1}
    stats.push([oid,values.length,+keep])
    positions+=values.length
    if(keep)unique+=values.length
 }
 const panels={R14888:warm,R14889:{},R15271:hold,R15272:hold,R15274:{HeptaKernel:audit,'Trillionnium-Chain':audit}}
 return {panels,inventory:{bad,empty,stats,positions,unique}}
}
