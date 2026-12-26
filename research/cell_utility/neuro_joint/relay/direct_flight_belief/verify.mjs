// Independent forward subset recursion over the released availability table.
// No learned policy objects, status table builder, or Python trace calls.
import {readFileSync} from 'node:fs'
import {deepStrictEqual} from 'node:assert'
const receipt = JSON.parse(readFileSync(new URL('../direct_flight_availability/results.json',import.meta.url)))
const result = JSON.parse(readFileSync(new URL('results.json',import.meta.url)))
const number = x => typeof x === 'number' ? x : x.split('/').map(Number).reduce((a,b)=>a/b)
const sum = xs => xs.reduce((a,b)=>a+b,0)

function worlds(tape,law) {
  let cases=[]
  const append=(z,m)=>{ if(m)cases.push({tape,z,m}) }
  if (law==='persistent' || law==='load') {
    const b=tape.map(row=> Number(law==='load' && row[3]>=12))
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

function value(cases,view,rule,j=0) {
  const active = cases.filter(w=>w.tape.length>j)
  const nodes = partition(active,w=>w.tape[j].slice(view==='clock'?0:1,3).join(','))
  return sum(nodes.map(group=>{
    const decline=value(group,view,rule,j+1)
    const charge=9+2*Number(rule==='gross')
    const gain=sum(group.map(({m,tape,z})=>m*(z[j]*tape[j][3]-tape[j][2]-charge)))
    if(rule==='blind')return decline+Math.max(0,gain)
    if(rule==='myopic'&&gain<=0)return decline
    const seen=partition(group,w=>w.z[j]?('yes'+(rule==='gross'?w.tape[j][3]:'')):'no')
    const ask=gain+sum(seen.map(f=>value(f,view,rule,j+1)))
    return rule==='myopic'?ask:Math.max(decline,ask)
  }))
}

let checks=0
for(const role of ['original','exchanged']) {
  for(const key of ['matched','gate','local']) {
    const rows=receipt[role].observed.panels.slice(1).map(p=>p.methods[key].rows)
    for(const view of ['clock','sizes']) {
      for(const law of ['p0','p1','p2','p3','p4','persistent','load','spread']) {
        const cases=rows.flatMap(tape=>worlds(tape,law))
        for(const rule of ['best','blind','gross','myopic']) {
          const expected=result[role][key][view][law+'/'+law].fit[rule][0]
          deepStrictEqual(value(cases,view,rule),1280*number(expected))
          checks++
        }
      }
    }
  }
}
console.log('independent fitted gain checks',checks)
