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


function pair(x) {
  const [n,d='1']=String(x).split('/')
  return [BigInt(n),BigInt(d)]
}

function whole(xs) {
  const pairs=xs.map(pair)
  const scale=pairs.reduce((a,b)=>a*b[1],1n)
  const weights=pairs.map(([n,d])=>n*(scale/d))
  deepStrictEqual(weights.reduce((x,y)=>x+y),scale)
  return [scale,weights]
}

function same(n,d,value) {
  const [a,b]=pair(value)
  deepStrictEqual(n*b,a*d)
}

function optimal(cases,view,j=0) {
  const active = cases.filter(w=>w.tape.length>j)
  const groups = partition(active,w=>w.tape[j].slice(view==='clock'?0:1,3).join(','))
  let total=0n
  for(const group of groups) {
    const decline=optimal(group,view,j+1)
    let ask=0n
    for(const {tape,z,m} of group)ask+=m*BigInt(z[j]*tape[j][3]-11)
    for(const part of partition(group,w=>w.z[j]))ask+=optimal(part,view,j+1)
    total+=ask>decline?ask:decline
  }
  return total
}

function decode(hex,clock) {
  const wire=hex.match(/../g).map(x=>parseInt(x,16))
  deepStrictEqual(wire[4],64+Number(clock))
  deepStrictEqual(wire[2]*256+wire[3],wire.length-4)
  const words=[]
  for(let j=5;j<wire.length;j+=clock?2:1)words.push(clock?256*wire[j]+wire[j+1]:wire[j])
  const out=new Set(),unit=clock?16384:64
  for(let j=0;j<words.length;) {
    const len=1+Math.floor(words[j]/unit)
    const prefix=words.slice(j,j+len)
    deepStrictEqual(prefix.length,len)
    prefix[0]%=unit
    out.add(prefix.join('/'))
    j+=len
  }
  return out
}

function replay(worlds,table,clock) {
  let total=0n
  for(const {m,tape,z} of worlds) {
    const history=[]
    let previous=0
    for(const [j,[t,l,r,g]] of tape.entries()) {
      history.push((clock?6*t:0)+previous*2+(l===6?1:0))
      previous=0
      if(table.has(history.join('/'))) {
        total+=m*BigInt(z[j]*g-9-r)
        previous=1+z[j]
      }
    }
  }
  return total
}

let checks=0
for(const role of ['original','exchanged']) {
  for(const key of ['matched','gate','local']) {
    const rows=receipt[role].observed.panels.slice(1).map(p=>p.methods[key].rows)
    for(const view of ['clock','sizes']) {
      for(const cut of [12,15]) {
        const summary=result[role][key][view][cut]
        const c=summary.certificate
        const [D,P]=whole(c.law)
        const [Q,X]=whole(c.support.map(t=>t.probability))
        const routes=c.support.map(t=>decode(t.route,view==='clock'))
        let baseline=0n,worst=0n
        const mixed=[]
        for(const [j,law] of result.laws.entries()) {
          const cases=rows.flatMap(t=>worlds(t,law,cut)).map(w=>({...w,m:BigInt(w.m)}))
          const value=optimal(cases,view)
          same(value,1280n,c.opt[j])
          baseline+=P[j]*value
          for(const w of cases)if(P[j])mixed.push({...w,m:w.m*P[j]})
          let achieved=0n
          for(let i=0;i<X.length;i++) {
            const gain=replay(cases,routes[i],view==='clock')
            same(gain,1280n,c.support[i].gain[j])
            achieved+=gain*X[i]
          }
          same(achieved,1280n*Q,summary.fit.robust[0][j])
          const gap=value*Q-achieved
          if(gap>worst)worst=gap
        }
        same(worst,1280n*Q,c.regret)
        same(baseline-optimal(mixed,view),1280n*D,c.regret)
        checks++
      }
    }
  }
}
console.log('exact upper and lower certificates',checks)
