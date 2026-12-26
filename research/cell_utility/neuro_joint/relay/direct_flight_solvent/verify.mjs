// Independent proof checker. Exchange ordering plus prefix/suffix selection.
import {readFileSync} from 'node:fs'
import {deepStrictEqual} from 'node:assert'
const receipt = JSON.parse(readFileSync(new URL('../direct_flight_availability/results.json',import.meta.url)))
const result = JSON.parse(readFileSync(new URL('results.json',import.meta.url)))
const policy = JSON.parse(readFileSync(new URL('../direct_flight_regret/results.json',import.meta.url)))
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


function profile(rows,rule,clock,contract) {
  const cost={status:11,implicit:11,explicit:12,gross:13}[contract]
  let peak=0,loss=0
  for(let bits=0;bits<(1<<rows.length);bits++) {
    let debt=0,token=0,path=[]
    for(let j=0;j<rows.length;j++) {
      let [t,L,R,amount]=rows[j]
      path.push(6*(clock?t:0)+2*token+Number(L===6))
      let yes=rule==='double'?L===6:rule==='continue'?L===6||token===2:rule.has(path.join('/'))
      token=0
      if(yes) {
        debt+=cost
        peak=Math.max(peak,debt)
        let good=(bits>>j)&1
        if(contract!=='status')debt-=good*amount
        token=good+1
      }
    }
    loss=Math.max(loss,debt)
  }
  return [peak,loss]
}

const desc=(a,b)=>b-a
function choose(rows,a,b) {
  let top=0
  for(let i=a;i<=rows.length-b;i++) {
    const left=rows.slice(0,i).map(v=>v[0]).sort(desc).slice(0,a)
    const right=rows.slice(i).map(v=>v[1]).sort(desc).slice(0,b)
    top=Math.max(top,[...left,...right].reduce((x,y)=>x+y,0))
  }
  return top
}
function assignment(table) {
  const n=table.length
  return table.map((x,i)=>{
    const rows=table.filter((_,k)=>i!==k).map(v=>v.map(s=>s[1]))
    rows.sort(([a,b],[c,d])=>(c-d)-(a-b))
    const memo=new Map()
    return (a,b,r)=>{
      const tag=n*a+b
      if(!memo.has(tag))memo.set(tag,choose(rows,a,b))
      return memo.get(tag)+x[r][0]
    }
  })
}
let checks=0
for(const role of ['original','exchanged'])for(const key of ['gate','matched','local']) {
  const [old,...fresh]=receipt[role].observed.panels.map(p=>p.methods[key].rows)
  for(const view of ['clock','sizes']) {
    const timed=view==='clock'
    const cert=policy[role][key][view][15].certificate
    const routes=cert.support.map(v=>decode(v.route,timed))
    for(const method of ['double','continue','phase']) {
      const [a,b=1]=String(method==='phase'?cert.support[0].probability:1).split('/').map(Number)
      const bank=method==='phase'?routes:[method]
      for(const mode of ['status','implicit','explicit','gross']) {
        for(const [label,trials] of [['old',[old]],['fit',fresh]]) {
          const summary=result[role][key][view][method][mode][label]
          const table=trials.map(t=>[0,1].map(r=>profile(t,bank[r]??bank[0],timed,mode)))
          const solve=assignment(table)
          deepStrictEqual(summary.count,b)
          for(let h=0;h<b;h++) {
            let count=0,fixed=0,worst=0,total=0
            for(let j=0;j<table.length;j++) {
              const r=(j+h)%b<a?0:1
              worst=Math.max(worst,...solve.map(f=>f(count,j-count,r)))
              fixed=Math.max(fixed,total+table[j][r][0])
              total+=table[j][r][1]
              if(r===0)count++
            }
            deepStrictEqual(fixed,summary.fixed[h])
            deepStrictEqual(worst,summary.worst[h])
            checks++
          }
        }
      }
    }
  }
}
console.log('paired reserve bounds verified',checks)
