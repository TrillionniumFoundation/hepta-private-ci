'use strict'
module.exports=(r,z,inventory)=>{
  const details={}
  let votes={}
  for(let [id,v] of Object.entries(r.details)){
     const [a,g]=id.split('/'),name=(a==='HeptaKernel'?'warm':'cold')+(g==='strict'?'/unique':'/all')
     const {per_file,...summary}=v
     const active=z.panels[id]
     details[name]={...summary,without_clock:active.without_clock,linearized:active.linearize,
                    no_attention:active.no_attention,boundary:active.shared_boundary}
     votes[name]=per_file.map(x=>x.loss[8]/x.n)
  }
  const transfer={}
  for(let group of ['all','unique']){
    const v=votes['warm/'+group].map((x,i)=>x-votes['cold/'+group][i])
    transfer[group]={warm_better:v.filter(x=>x< -1e-10).length,cold_better:v.filter(x=>x>1e-10).length,
                  mean_delta:v.reduce((a,b)=>a+b,0)/v.length}
  }
  const report={inventory:{included:inventory.stats.length,unique:inventory.stats.filter(x=>x[2]).length,
          empty:inventory.empty.length,bad:inventory.bad,positions:inventory.positions,unique_sites:inventory.unique},
        arms:r.arms,prior:r.prior,transfer,details}
  return JSON.parse(JSON.stringify(report,(k,v)=>typeof v==='number'&&!Number.isInteger(v)?Number(v.toFixed(9)):v))
}
