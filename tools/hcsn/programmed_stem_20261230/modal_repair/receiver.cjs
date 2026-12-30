'use strict'
// Symbols, not pixels or voltages. Inputs in one aligned slot:
// ink = 18 motor words, svg = sorted set of undirected edge codes,
// tone = three 0..7 notes, touch = eight 0/1 widths. Null/absent = lost.
const fields = ['ink','svg','tone','touch']
function need(ok) {
  if (!ok) throw new Error('invalid receiver profile')
}

function index(v, i) {
  if (v == null) return null
  need(Array.isArray(v) && v.length <= 18)
  const n = [18,null,3,8][i], lim = [1023,65535,7,1][i]
  need(n == null || v.length === n)
  for (let k=0;k<v.length;k++) {
    need(Number.isInteger(v[k]) && 0 <= v[k] && v[k] <= lim)
    if (i === 1 && k) need(v[k-1] < v[k])
  }
  if (i < 2) return v.join(',')
  return i === 2 ? v[0]+8*v[1]+64*v[2] :
    v.reduce((sum,b,k) => sum+(b<<k),0)
}

function frame(row, mask=15) {
  const out = {}
  for (let i=0; i<4; i++) if (mask & (1<<i)) out[fields[i]] = row[fields[i]].slice()
  return out
}

function combine(loss, domain) {
  return domain ? loss.map(v => Number(v > 0)).reduce((a,b)=>a+b,0)
                : loss[0]+loss[1]+loss[2]
}

function policy(type,budget) {
  need(type === 'domain' || type === 'atom')
  need(Number.isInteger(budget) && budget >= 0 && budget <= 23)
  return type === 'domain'
}

function compile(cells, rewrite=null) {
  const n = cells.length
  need(n === 108)
  const labels = cells.map(c => c.label)
  const ids = new Map(labels.map((x,i) => [x,i]))
  need(ids.size === n)
  const exact = fields.map((k,r) => new Map(cells.map((x,i)=>[index(x[k],r),i])))
  need(exact.every(m => m.size === n))

  // Matched-filter weights: one shared shape axis, three octal groups, eight
  // binary groups. A dot product on any one-hot block counts exact matches.
  const width = n+24+16
  const W = new Uint8Array(n*width)
  for (let i=0; i<n; i++) {
    const p = i*width
    W[p+i] = 1
    cells[i].tone.forEach((v,k) => { W[p+n+8*k+v] = 1 })
    cells[i].touch.forEach((v,k) => { W[p+n+24+2*k+v] = 1 })
  }
  if (rewrite !== null) {
    need(typeof rewrite === 'function')
    const copy = W.slice()
    rewrite(copy, width, n)
    need(copy.every(x=>x===0 || x===1))
    W.set(copy)
  }
  // Factor the dot products ahead of time for all possible observed groups,
  // including broken parity and values outside the source's 108 addresses.
  function cache(count, axes, stride, offset) {
    return Array.from({length:count}, (_,x) => {
      const score = new Uint8Array(n)
      for (let i=0; i<n; i++) {
        let hits=0
        for (let k=0; k<axes; k++) {
          const pulse = Math.floor(x / stride**k) % stride
          hits += W[i*width+offset+stride*k+pulse]
        }
        score[i] = axes-hits
      }
      return score
    })
  }
  const A = cache(512,3,8,n), T = cache(256,8,2,n+24)
  const empty = new Uint8Array(n)

  function observe(x) {
    need(x && typeof x === 'object' && !Array.isArray(x) &&
         Object.keys(x).every(k=>fields.includes(k)))
    const v = fields.map((k,i) => index(x[k],i))
    const hard = v.map((r,i) => r === null ? null : (exact[i].get(r) ?? -1))
    // No visual evidence, one joint match, or a conflict against every shape.
    const [a,b] = hard
    const g = (a == null ? b : b == null || a === b ? a : -1)
    return {g, a:v[2] == null ? empty : A[v[2]], t:v[3] == null ? empty : T[v[3]], hard}
  }

  function losses(obs,i) {
    const g = obs.g == null ? 0 : obs.g < 0 ? 1 : 1-W[i*width+obs.g]
    return [g, obs.a[i], obs.t[i]]
  }

  function read(x, type='domain', budget=1) {
    const obs = observe(x), domain = policy(type,budget)
    const list = []
    for (let i=0; i<n; i++) {
      const mismatch = obs.g != null && (obs.g < 0 || !W[i*width+obs.g])
      const cost = Number(mismatch) + (domain ?
        Number(obs.a[i]>0) + Number(obs.t[i]>0) : obs.a[i]+obs.t[i])
      if (cost <= budget) list.push(labels[i])
    }
    return {value:list.length === 1 ? list[0] : null, list}
  }

  // Two explicit protocol states. 'withdrawn' refers to the transmitted
  // synthetic label, never to a real action or a fact-verification decision.
  function marker(front,back,type='domain',budget=1,other='*') {
    const domain = policy(type,budget)
    const x=observe(front), y=observe(back)
    need(ids.has(other) && other !== '?')
    function distance(c) {
      const i = ids.get(c), p = losses(x,i), q = losses(y,i)
      // Shape corruption may extend over both slots. A domain substitution
      // also spans both occurrences of an audio or pulse sequence.
      return combine([Math.max(p[0],q[0]),p[1]+q[1],p[2]+q[2]],domain)
    }
    const d = [distance('?'),distance(other)]
    const [proposed,withdrawn] = d.map(v=>v<=budget)
    return {status:proposed === withdrawn ? 'unknown' :
                   proposed ? 'hypothesis' : 'withdrawn', costs:d}
  }

  function fromAnswer(record) {
    need(record && !Array.isArray(record) && record.status === 'hypothesis' &&
         record.authority === 'DENY_ALL' && record.external_actions === 0)
    return encode(record.answer,record.status)
  }

  function encode(text,status) {
    need(status === 'hypothesis' || status === 'withdrawn')
    need(typeof text === 'string' && text.length>=1 && text.length<=38 &&
         text.trim()===text && !/[?*]/.test(text) && [...text].every(c=>ids.has(c)))
    const m = status === 'hypothesis' ? '?' : '*'
    return [...(m+text+m)].map(c=>frame(cells[ids.get(c)]))
  }

  function receive(frames,type='domain',budget=1,markerBudget=budget) {
    need(Array.isArray(frames) && frames.length>=3 && frames.length<=40)
    policy(type,budget)
    const {status} = marker(frames[0],frames[frames.length-1],type,markerBudget)
    const answer = {status, label:null, authority:'DENY_ALL',external_actions:0}
    if (status !== 'hypothesis') return answer
    let text = ''
    for (let j=1; j<frames.length-1; j++) {
      const v = read(frames[j],type,budget).value
      if (v == null || v === '?' || v === '*') return {...answer,status:'unknown'}
      text += v
    }
    if (!text || text.trim() !== text) return {...answer,status:'unknown'}
    return {...answer,label:text}
  }

  return {read, marker, receive, fromAnswer, encode, observe, losses, labels, ids, width,
          weights:W.slice(), cacheBytes:n*(A.length+T.length)}
}

module.exports = {compile, frame, fields}
