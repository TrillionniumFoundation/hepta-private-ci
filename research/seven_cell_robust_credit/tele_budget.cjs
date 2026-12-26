'use strict'

// A same-window financial comparison against every fixed route. Input = published numbers only.
function check(x, why) {
  if (!x) throw Error(why)
}
const eq = (x, y) => JSON.stringify(x) === JSON.stringify(y)
const sum = a => a.reduce((x, y) => x + y, 0)
const indices = n => Array.from({length:n}, (_,j) => j)
const events = [0,0,1,1,2,3,3,4,4,5]
const pairs = [[0,1],[0,2],[1,0],[1,2],[2,0],[2,1],[0,3],[3,0]]
const used = [2,5,6]
const locked = [0,1,3,4]

// Enumerate a superset of physical states permitted by the public tool contract.
// For each possible path record calls, price, and net score. There is no task lookup.
function menus() {
  const out = new Map()
  for (let width = 1; width <= 8; ++width)
    for (const line of [1,2,3]) for (const first of [1,2,3])
      for (const last of first === 3 ? [1,2] : [first]) for (const goal of [0,12,16]) {
        const paths = indices(4).map(r => {
          const a = r === 0 || r === 3 || (first !== 2 && !(r === 1 && last === 2))
          const b = !(r === 0 && line === 3)
          const c = first === 3 && (r === 1 || (line !== 3 && r !== 3))
          const calls = 1 + width*Number(a) + Number(b) + 2*Number(c)
          const cost = 64*calls + 192*Number(c)
          const card = c ? last : first
          const vote = (a && line === 3) || (b && card === 2) ? 16 : line === 2 ? 12 : 0
          return {calls, cost, reset:Number(c), net:10000*Number(vote === goal) - cost}
        })
        if (paths.some(x => x.calls > 10 || x.cost > 832)) continue
        const key = JSON.stringify(paths.map(p => p.net - paths[0].net))
        if (!out.has(key)) out.set(key, new Map())
        out.get(key).set(JSON.stringify(paths.map(x => [x.calls,x.reset,x.net])), paths)
      }
  return out
}

// Invert the signed, unrounded integer scores. Check every repeated observation, reverse
// edge and triangle, then check the actual trajectory in the upstream simulator.
function reconstruct(signed, replay, w) {
  const edges = new Map(), cold = [], rows = []
  function remember(route, score) {
    check(Number.isInteger(score) && (cold[route] == null || cold[route] === score), 'cold')
    cold[route] = score
  }
  for (const [j,[l,r]] of pairs.entries()) {
    const idx = 8*w+j, {host:h,cold:c} = signed.records[idx], z = replay.items[idx]
    check(eq(z.slice(0,6), [w,j,...h.adopted,...h.recovered]) && z.length === 9, 'axis')
    check(h.actions.length === 10 && h.scores.length === 10 && h.recovered.length === 2 &&
      [...h.actions,...h.recovered].every(v => v === 0 || v === 1), 'bits')
    check(h.actions[4] === h.recovered[0] && h.actions[9] === h.recovered[1], 'execution')
    const diff = []
    for (const [i,t] of events.entries()) {
      const d = (h.scores[i] - 2**31)*(2*h.actions[i]-1)/65536
      check(Number.isSafeInteger(d) && d%16 === 0 && (diff[t] == null || diff[t] === d), 'Q32')
      diff[t] = d
    }
    edges.set(4*l+r,diff)
    remember(l,c[2]-z[8])
    remember(h.recovered[1] === 1 ? r : l,c[2])
    rows.push({h,z,l,r,choice:[...h.recovered,h.recovered[1]].map(x => x ? r : l)})
  }
  check(indices(4).every(r => Number.isInteger(cold[r])), 'coverage')
  const states = indices(6).map(t => [0,...[1,2,3].map(r => edges.get(r)[t])])
  states.push(cold.map(v => v-cold[0]))
  for (const {z,l,r,choice} of rows) {
    check(edges.get(4*l+r).every((v,t) => v === states[t][r]-states[t][l]), 'network')
    check(eq(z.slice(6),used.map((t,i) => states[t][choice[i]]-states[t][l])), 'observed')
  }
  return {rows,states,cold}
}

// Use the public replay totals to constrain unknown widths jointly across all windows.
// Key = running calls on the acted, matched and cold branches. The objective prices
// only non-use calls, leaving the cost of the 144 actual deployments in their net scores.
function bounds(data, counts, reverse = false) {
  const options = menus()
  const target = [counts.used,counts.matched,counts.cold]
  let frontier = new Map([['0,0,0',Array(8).fill(0)]]), peak = 1, checks = 0
  const groups = []
  let ambiguous = 0
  for (const {states,rows,cold} of data) for (const [t,s] of states.entries()) {
    const key = JSON.stringify(s), admissible = new Map()
    for (const menu of (options.get(key) || new Map()).values()) {
      if (t === 6 && !eq(menu.map(p => p.net),cold)) continue
      const n = [0,0,0], z = [0,0,0]
      let extra = 0
      function pay(id,r,charge) {
        const p = menu[r]
        n[id] += p.calls
        z[id] += p.reset
        if (charge) extra += p.cost
      }
      for (const {h,l,r,choice} of rows) {
        if (t === 6) pay(2,choice[2],false)
        for (const [i,slot] of events.entries()) if (slot === t) {
          pay(0,h.actions[i] ? r : l,locked.includes(t))
          pay(1,h.actions[i] ? l : r,true)
        }
      }
      admissible.set(JSON.stringify([n,z,extra]),{n,z,extra})
    }
    const pieces = [...admissible.values()]
    check(pieces.length, 'state shape')
    ambiguous += Number(pieces.some(p => !eq(p.z,pieces[0].z)))
    groups.push(pieces)
  }
  if (reverse) groups.reverse()
  const interval = groups.map(parts => [0,1,2].map(i => {
    const a = parts.map(p => p.n[i])
    return [Math.min(...a),Math.max(...a)]
  }))
  for (const [t,parts] of groups.entries()) {
    const next = new Map(), tail = interval.slice(t+1)
    const lo = target.map((v,i) => v-sum(tail.map(a => a[i][1])))
    const hi = target.map((v,i) => v-sum(tail.map(a => a[i][0])))
    for (const [k,prior] of frontier) {
      const start = k.split(',').map(Number)
      for (const {n,z,extra} of parts) {
        checks++
        const q = n.map((v,i) => v+start[i])
        if (q.some((v,i) => reverse ? v > target[i] : (v < lo[i] || v > hi[i]))) continue
        const item = q.join(','), val = [extra,...z]
        const total = prior.map((x,i) => x+val[i >> 1])
        const prev = next.get(item)
        next.set(item,prev ? total.map((x,i) => i%2 ? Math.max(prev[i],x) : Math.min(prev[i],x)) : total)
      }
    }
    frontier = next
    peak = Math.max(peak,frontier.size)
  }
  const intervalFee = frontier.get(target.join(','))
  check((reverse || frontier.size === 1) && intervalFee && intervalFee[0] >= 18*48*128, 'calls')
  const resets = target.map((_,i) => intervalFee.slice(2+2*i,4+2*i))
  const bill = target.map((v,i) => resets[i].map(z => 64*v+192*z))
  return {target,resets,bill,extra:intervalFee.slice(0,2),ambiguous,peak,checks}
}

function analyze(data, group) {
  const rows = data.flatMap(({states,rows}) => rows.filter((_,j) => group.includes(j)).map(row => {
    const {l,r,choice} = row
    const use = used.map(t => states[t])
    const chosen = use.map((a,i) => a[choice[i]])
    const fixed = indices(4).map(route => sum(use.map(x => x[route])))
    const ceiling = sum(use.map(x => Math.max(...x)))
    function carry(routes) {
      return Math.max(...routes.map(k => use[0][k])) +
        Math.max(...routes.map(k => use[1][k]+use[2][k]))
    }
    return {chosen,fixed,initial:fixed[l],ceiling,carry:carry(indices(4)),
      pair:carry([l,r]),single:Math.max(fixed[l],fixed[r])}
  }))
  const fold = k => sum(rows.map(row => row[k]))
  const chosen = indices(3).map(i => sum(rows.map(row => row.chosen[i])))
  const fixed = indices(4).map(i => sum(rows.map(row => row.fixed[i])))
  const relative = fixed.map(f => sum(chosen)-f)
  const utility = sum(chosen), best = Math.max(...fixed)
  return {n:rows.length,chosen,utility,initial:fold('initial'),gain:utility-fold('initial'),
    fixed,relative,single:fold('single'),pair:fold('pair'),carry:fold('carry'),
    ceiling:fold('ceiling'),headroom:fold('ceiling')-best,restricted:fold('pair')-best}
}

function verify(signed,replay,inputs) {
  check(signed.records.length === 48 && replay.n === 48 && replay.verified_remote &&
    eq(inputs.alternatives,pairs) && signed.input === inputs.inputs &&
    signed.source === replay.code['tele_live.py'], 'receipt')
  const data = indices(6).map(w => reconstruct(signed,replay,w))
  const all = analyze(data,indices(8))
  const equal = analyze(data,indices(6))
  const byPair = pairs.map((_,i) => analyze(data,[i]))
  const withoutOne = data.map((_,i) => analyze(data.filter((_,j) => i !== j),indices(8)))
  check(all.gain === sum(Object.values(replay.deltas)), 'aggregate')
  const cost = bounds(data,replay.uses)
  return {all,equal,byPair,withoutOne,cost}
}

// Independent state machine and exhaustive comparisons of legal two-choice decisions.
function regress(signed,replay,inputs) {
  const direct = new Map()
  let paths = 0
  function replayCalls(route,width,line,first,last,goal) {
    let a = 0, b = 0, calls = 1, reset = 0, vote = null
    for (let step = 0; step < 4; ++step) {
      let op
      if (route === 3 && !a) op = 32
      else if (route === 3 && !b) op = 33
      else if (a === 3 || b === 2) op = 16
      else if (route === 0 && !a) op = 32
      else if (!b) op = 33
      else if (b === 3 && (route === 1 || (a && route !== 3))) op = 34
      else if (!a) op = 32
      else op = a === 2 ? 12 : 0
      if (op === 32) { a = line; calls += width }
      else if (op === 33) { b = first; calls++ }
      else if (op === 34) { b = last; calls += 2; reset++ }
      else { vote = op; break }
    }
    check(vote !== null && reset <= 1,'finite replay')
    paths++
    const cost = 64*(calls-reset)+256*reset
    return {calls,cost,reset,net:(vote === goal ? 10000 : 0)-cost}
  }
  for (const [first,last] of [[1,1],[2,2],[3,1],[3,2]])
    for (const line of [1,2,3]) for (const goal of [0,12,16]) for (let width = 1; width <= 8; ++width) {
      const ps = indices(4).map(r => replayCalls(r,width,line,first,last,goal))
      if (ps.some(p => p.calls > 10 || p.cost > 832)) continue
      const key = JSON.stringify(ps.map(p => p.net-ps[0].net))
      if (!direct.has(key)) direct.set(key,new Set())
      direct.get(key).add(JSON.stringify(ps))
    }
  const values = menus()
  check(direct.size === values.size,'menu size')
  for (const [key,ref] of direct) {
    const table = values.get(key)
    check(table && table.size === ref.size &&
      [...table.values()].every(p => ref.has(JSON.stringify(p))),'full menu')
  }
  const report = verify(signed,replay,inputs)
  const blocks = indices(6).map(w => reconstruct(signed,replay,w))
  const reverse = bounds(blocks,replay.uses,true)
  for (const k of ['resets','extra','bill']) check(eq(reverse[k],report.cost[k]),'order')
  let exhaustive = 0, attainable = 0, base = 0, proposals = 0
  for (const {states,rows} of blocks) for (const {l,r} of rows) {
    const best = (routes,tie) => {
      let value = -Infinity
      for (const f of routes) for (const s of routes) for (const c of routes) {
        if (tie && s !== c) continue
        value = Math.max(value,states[2][f]+states[5][s]+states[6][c])
        proposals++
      }
      return value
    }
    exhaustive += best(indices(4),false)
    attainable += best(indices(4),true)
    base += best([l,r],true)
  }
  check(eq([exhaustive,attainable,base],[report.all.ceiling,report.all.carry,report.all.pair]),'oracles')
  const bad = [
    s => s.records[0].host.scores[1]++,
    s => s.records[2].host.scores[4] += 1048576,
    s => s.records[3].host.actions[9] ^= 1,
    s => s.records[8].cold[2] += 16,
    (_,p) => p.items[9][6]++,
    (_,p) => p.uses.cold++,
    (_,p) => p.verified_remote = false,
    (_,p) => p.items[13][4] ^= 1,
    (_,p,i) => i.alternatives.reverse()
  ]
  for (const change of bad) {
    const args = JSON.parse(JSON.stringify([signed,replay,inputs]))
    change(...args)
    let rejected = false
    try { verify(...args) } catch (e) { rejected = e instanceof Error }
    check(rejected,'unrecognized inconsistency')
  }
  return {...report,checks:{reverse:reverse.checks,frontier:reverse.peak,paths,menus:direct.size,proposals,rejected:bad.length}}
}

function run(read) {
  const args = ['tele_signed','tele_actual','tele_tapes'].map(name => JSON.parse(read(name+'.json')))
  const result = regress(...args)
  const three = result.all
  const maxFixed = Math.max(...three.fixed)
  const charged = result.cost.extra
  const deployment = three.utility-maxFixed
  const minOverhead = 8*2*48*128
  const upper = three.pair-maxFixed
  check(upper > 0 && upper < minOverhead,'amortization domain')
  const simple = {
    actualVsFixed:deployment,
    netReplayRange:[deployment-charged[1],deployment-charged[0]],
    trainEvalFloor:minOverhead,
    minBatches:Math.floor(minOverhead/upper)+1,
    sharedFloor:6*4*128,
    sharedHeadroom:(three.carry-maxFixed)/8,
    sharedRelaxed:(three.ceiling-maxFixed)/8
  }
  return JSON.stringify({...result,simple},null,2)+'\n'
}

if (typeof require === 'function' && require.main === module) {
  const fs = require('node:fs')
  const path = require('node:path')
  process.stdout.write(run(name => fs.readFileSync(path.join(__dirname,name),'utf8')))
}
