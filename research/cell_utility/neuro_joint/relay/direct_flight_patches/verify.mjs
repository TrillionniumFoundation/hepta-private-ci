// Independent forward subset recursion over the released availability table.
// No learned policy objects, status table builder, or Python trace calls.
import {readFileSync} from 'node:fs'
import {deepStrictEqual} from 'node:assert'
const receipt = JSON.parse(readFileSync(new URL('../direct_flight_availability/results.json',import.meta.url)))
const result = JSON.parse(readFileSync(new URL('results.json',import.meta.url)))
const sum = xs => xs.reduce((a,b)=>a+b,0)

function worlds(tape,law,cut) {
  let cases=[]
  const append=(z,m)=>{ if(m)cases.push({tape,z,m}) }
  if (law==='persistent' || law==='load') {
    const b=tape.map(row=> Number(law==='load' && row[3]>=cut))
    append(b,640)
    append(b.map(x=>1-x),640)
  } else {
    for(let p=0;p<=4;p++) {
      if(law!=='spread' && law!=='p'+p)continue
      function extend(z,m) {
        if(z.length===tape.length)return append(z,m)
        extend(z.concat(0),m*(4-p)/4)
        extend(z.concat(1),m*p/4)
      }
      extend([],law==='spread'?256:1280)
    }
  }
  deepStrictEqual(sum(cases.map(c=>c.m)),1280)
  return cases
}

function partition(items,tag) {
  const groups = new Map()
  for(const item of items) {
    const key = tag(item)
    if(!groups.has(key))groups.set(key,[])
    groups.get(key).push(item)
  }
  return Array.from(groups.values())
}



const numeric=x=>String(x).split('/').map(Number).reduce((a,b)=>a/b)
const dominates=(a,b)=>a.every((x,j)=>x>=b[j])
function pareto(candidates) {
  const kept=[]
  for(const row of candidates) {
    if(kept.some(x=>dominates(x,row)))continue
    for(let j=kept.length-1;j>=0;j--)if(dominates(row,kept[j]))kept.splice(j,1)
    kept.push(row)
  }
  return kept
}
function merge(a,b) {
  return pareto(a.flatMap(p=>b.map(q=>p.map((x,j)=>x+q[j]))))
}
const empty=[[0,0,0,0,0]]
function frontier(cases,view,k=0) {
  const active=cases.filter(x=>x.tape.length>k)
  const groups=partition(active,w=>w.tape[k].slice(view==='clock'?0:1,3).join(','))
  let total=empty
  for(const part of groups) {
    const defaultAsk=part[0].tape[k][1]===6
    const cost=(k+1)*(view==='clock'?2:1)
    const decline=merge([[0,0,0,0,defaultAsk?-cost:0]],frontier(part,view,k+1))
    let g=[0,0,0,0,defaultAsk?0:-cost]
    for(const row of part)g[row.law]+=row.m*(row.z[k]*row.tape[k][3]-11)
    let ask=[g]
    for(const child of partition(part,w=>w.z[k]))ask=merge(ask,frontier(child,view,k+1))
    total=merge(total,pareto(decline.concat(ask)))
  }
  return total
}
let checks=0
for(const role of ['original','exchanged'])for(const key of ['matched','local','gate']) {
  const rows=receipt[role].observed.panels.slice(1).map(p=>p.methods[key].rows)
  for(const view of ['clock','sizes'])for(const cut of [12,15]) {
    const cases=result.laws.flatMap((law,i)=>rows.flatMap(t=>worlds(t,law,cut).map(w=>({...w,law:i}))))
    const choices=frontier(cases,view)
    const score=result[role][key][view][cut].fit
    const opt=score.upper.map(x=>1280*numeric(x))
    const base=score.vectors[0].values[0].map(x=>1280*numeric(x))
    deepStrictEqual(choices.length,score.frontiers[0][2])
    for(const [name,idx] of Object.entries(score.ids)) {
      if(['double','continue'].includes(name))continue
      const [goal,term,write]=name.split('-')
      const scale=term==='free'||term==='fresh'?1:Number(term)
      const frequency=term==='free'?0:term==='fresh'?16:1
      const bench=goal==='margin'?base:opt
      const objective=([a,b,c,d,negativeSize])=>{
        const delta=Math.max(...[a,b,c,d].map((v,j)=>bench[j]-v))
        const fee=negativeSize?7-negativeSize+Number(write):0
        return delta*scale+fee*frequency*1280
      }
      const vector=score.vectors[idx]
      const actual=vector.values[0].map(x=>1280*numeric(x)).concat(Math.min(0,7-vector.setup[0]))
      deepStrictEqual(objective(actual),Math.min(...choices.map(objective)))
      checks++
    }
  }
}
console.log('checked deterministic objectives',checks)
