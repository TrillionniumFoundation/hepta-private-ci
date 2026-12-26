'use strict'

// Independent enumeration over effective and redundant scalar questions in B.
function enumerate(m,s,base,need,prices) {
  const histogram = Array(10001).fill(0)
  const totals = prices.map(price => ({price,adopt:0,stop:0,earliest:Infinity,uses:0}))
  let count = 0
  function walk(t,k,cost,cap,hits) {
    if (t === m) {
      count++
      histogram[cap]++
      for (const r of totals) {
        r.adopt += Number(cap >= r.price)
        let j = 0
        for (; j <= m; j++) {
          if (hits[j] >= need && cost[j] >= r.price*j) {
            r.stop++
            r.earliest = Math.min(r.earliest,j)
            break
          }
          const optimistic = hits[j]+m-j
          if (optimistic < need || base+optimistic*10000 < r.price*m) break
        }
        if (j>m) throw Error('state')
        r.uses += j
      }
      return
    }
    for (let z=0; z<=1; z++) if (k+z<=s && s-(k+z)<=m-t-1) {
      const v = (k+z)*10000+base
      cost[t+1] = v
      hits[t+1] = k+z
      walk(t+1,k+z,cost,k+z>=need ? Math.max(cap,Math.floor(v/(t+1))) : cap,hits)
    }
  }
  walk(0,0,[base],0,[0])
  if (totals.some(r => r.adopt!==r.stop)) throw Error('order dependency')
  return {
    n:count,
    frontier:histogram.flatMap((t,i) => t ? [[i,t]] : []),
    record:totals.map(({price,adopt,uses,earliest}) => [price,adopt,uses,adopt?earliest:null])
  }
}

function main(read) {
  const tables = JSON.parse(read('sharp_verify.json')).results
  const audit = JSON.parse(read('sharp_audit.json')).phases.B
  const costs = [0,64,256,1000,2000,2305,2500,3000,3221,3222,3500,4000,4500,5000,5204,5205,6000,10000]
  const out = {}
  for (const key of ['open','closed']) {
    const data = tables['B.'+key], arm = audit[key].arms.majority
    const need = -arm.worst.hits
    if (arm.worst.weighted < 0 || data.returned['0'] !== data.qualified ||
        data.returned['10000']+data.qualified !== data.available) throw Error('assumptions')
    out[key] = enumerate(data.available,data.qualified,arm.worst.gap-39000,need,costs)
  }
  return JSON.stringify(out)+'\n'
}

if (typeof require === 'function' && require.main === module) {
  const fs = require('node:fs')
  const path = require('node:path')
  process.stdout.write(main(name => fs.readFileSync(path.join(__dirname,name),'utf8')))
}
