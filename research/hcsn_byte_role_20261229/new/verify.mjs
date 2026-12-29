import fs from 'node:fs'
import {join} from 'node:path'
// Paired contrasts, recomputed from the 16-window arrays using direct differences.
function recheck(rows,judged) {
 const fail=(x,why)=>{if(!x)throw Error(why)}
 const mean=x=>x.reduce((u,v)=>u+v,0)/x.length
 const groupNames=[...new Set(rows.map(r=>r.f.group))].sort()
 const order=judged.arms
 const windows=[0,32,128,256]
 const main=['whole',128,256]
 fail(rows.length===judged.files&&groupNames.length===judged.groups,'panels')
 fail(new Set(rows.map(x=>x.f.language)).size===rows.length,'languages')
 const stats={directions:0,moments:0,maximum_absolute_error:0}
 const exact=(a,b)=>{
  const err=Math.abs(a-b)
  fail(err<2.e-12,'agreement')
  stats.maximum_absolute_error=Math.max(stats.maximum_absolute_error,err)
  stats.moments++
 }
 const names=order.slice(0,order.indexOf('role'))
 const gains={}
 const source=rows.map(r=>{
   fail(r.arms.join(',')===order.join(',')&&r.scores.whole.length===order.length,'names')
   const a={whole:[r.scores.whole]}
   for(const k of windows){
    fail(r.raw[k].length===16,'windows')
    a[k]=[0,1,2].map(i=>order.map((_,j)=>mean(r.raw[k].map(row=>row[i][j]))))
    for(let p=0;p<3;p++)for(let j=0;j<order.length;j++)exact(a[k][p][j],r.scores[k][p][j])
   }
   return a
 })
 for(const target of ['role','native','mass']){
  const q=order.indexOf(target)
  const data=judged.decisions[target]
  const joint=[]
  for(const axis of ['language','script']){
    const layer=data[axis]
    const weak=[]
    const less=[]
    for(const k of ['whole',...windows]){
      const choices=k==='whole'?[...names,'extra_fast']:[...names,'extra_fast','wrong','absent']
      for(const name of choices){
        const j=order.indexOf(name)
        const diff=source.map(r=>{
          const gain=name==='wrong'?r[k][1][q]:name==='absent'?r[k][2][q]:r[k][0][j]
          return gain-r[k][0][q]
        })
        const v=axis==='language'?diff:groupNames.map(g=>mean(diff.filter((_,i)=>rows[i].f.group===g)))
        const entry=layer.gains[k][name]
        const n=v.length,t=v.filter(x=>x>0).length
        const sorted=v.slice().sort((a,b)=>a-b)
        const mid=(sorted[(n-1)>>1]+sorted[n>>1])/2
        const ok=mean(v)>0&&t*2>n
        fail(entry.positive===t&&entry.passed===ok,'direction')
        exact(mean(v),entry.mean)
        exact(mid,entry.median)
        exact(mean(sorted.slice(0,-Math.ceil(n/10))),entry.trim_top)
        stats.directions++
        if(main.includes(k)&&!ok)(name==='extra_fast'?less:weak).push([k,name])
        if(target==='role'&&main.includes(k)){
          const trim=mean(sorted.slice(0,-Math.ceil(n/10)))
          gains[[axis,k,name].join('/')]={
            minimum:sorted[0],maximum:sorted[n-1],trim,
            worst_leave_one_out:mean(sorted.slice(0,-1)),
            adverse_after_trim:trim<=0,
            adverse_if_one_omitted:mean(sorted.slice(0,-1))<=0
          }
        }
      }
    }
    fail(layer.passed===(weak.length===0)&&layer.expanded===(!weak.length&&!less.length),'judgment')
    joint.push(layer)
  }
  fail(data.primary===joint.every(x=>x.passed)&&data.expanded===joint.every(x=>x.expanded),'overall')
 }
 return {stats,gains}
}
const folder=process.argv[2]
const read=name=>JSON.parse(fs.readFileSync(join(folder,name),'utf8'))
const totals=read('JUDGED.json')
const rows=Array.from({length:totals.files},(_,i)=>read(String(i).padStart(2,'0')+'.json'))
console.log(JSON.stringify(recheck(rows,totals)))
