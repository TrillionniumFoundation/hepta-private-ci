import {openJoint} from '../modal_joint/joint.mjs'
import {makeFastArithmetic} from '../arithmetic_cell/arithmetic.js'
import {columns} from '../modal_invoice/invoice.mjs'

export const strategies=Object.freeze(['single','fixed','margin','loop','all','twice','veto'])
const stamp={authority:'DENY_ALL',external_actions:0}
const stop=reason=>({...stamp,status:'unknown',reason,amounts:null,answer:null,trace:[]})

// An ephemeral comparison string within one slot. Never use it as a person
// identifier. This only catches matching normalized points and pen lifts.
function shape(strokes) {
  let x=Infinity,y=Infinity,b=-Infinity
  for(const line of strokes) for(const [u,v] of line) {
    x=Math.min(x,u);y=Math.min(y,v);b=Math.max(b,v)
  }
  const k=1024/(b-y)
  return JSON.stringify(strokes.map(s=>s.map(([u,v])=>[Math.round((u-x)*k),Math.round((v-y)*k)])))
}

// These three pure stages are also used by the offline comparison harness.
export function measure(eye,strokes) {
  const a=eye.read(strokes)
  const valid=a.reason!=='invalid' && a.reason!=='shape'
  const weak=a.digit!==null &&
    (a.pen!==a.digit || a.penMargin<2 || (a.reason!=='complement' && a.opticMargin<.016))
  const risk=Math.min(a.penMargin/2,a.opticMargin/.016)
  return {d:a.digit,key:valid?shape(strokes):null,weak,risk}
}
export function schedule(first,strategy) {
  if(!strategies.includes(strategy)) throw new TypeError('unknown strategy')
  const indices=[0,1,2,3]
  if(strategy==='single') return []
  if(strategy==='all') return indices
  if(strategy==='twice') return [...indices,...indices]
  if(strategy!=='fixed') {
    const rank=({d,weak})=>d===null?0:
      strategy!=='margin' && (d===6 || d===9)?1:weak?2:3
    indices.sort((a,b)=>rank(first[a])-rank(first[b]) ||
      first[a].risk-first[b].risk || a-b)
  }
  return indices.slice(0,2).concat(indices.slice(0,2))
}
export function combine(first,strategy,replies,antiCopy=true) {
  const indices=schedule(first,strategy)
  if(replies.length!==indices.length) return null
  const cells=first.map(r=>[r])
  indices.forEach((k,i)=>cells[k].push(replies[i]))
  let duplicates=0,conflicts=0,singletons=0
  const digits=cells.map(rows=>{
    const unique=new Set(),votes=new Map()
    for(const r of rows) {
      if(r.key===null) return null
      if(unique.has(r.key)) {
        duplicates++
        if(antiCopy) continue
      }
      unique.add(r.key)
      if(r.d!==null) votes.set(r.d,(votes.get(r.d)??0)+1)
    }
    if(votes.size>1) {
      conflicts++
      if(strategy==='veto') return null
    }
    if(rows.length===1 && rows[0].d!==null) singletons++
    for(const [d,n] of votes) if(n>=(rows.length===1?1:2)) return d
    return null
  })
  return {digits,duplicates,conflicts,singletons}
}

export async function openConfirm() {
  const eye=await openJoint(),engine=makeFastArithmetic()
  function begin(strokes,{op='add',strategy='loop'}={}) {
    if(!Array.isArray(strokes) || strokes.length!==4 || !['add','sub'].includes(op))
      throw new TypeError('expected four digit cells and add or sub')
    let first=Array.from(strokes,s=>measure(eye,s))
    const requests=Object.freeze(schedule(first,strategy))
    function cancel() { first=null }
    function finish(replies) {
      if(!first) return stop('closed')
      const source=first
      cancel()
      if(!Array.isArray(replies) || replies.length!==requests.length) return stop('count')
      const merged=combine(source,strategy,Array.from(replies,s=>measure(eye,s)))
      if(merged.digits.includes(null)) return stop('evidence')
      const s=merged.digits.join(''),amounts=[s.slice(0,2),s.slice(2)]
      const out=columns(engine.digit,op,...amounts)
      if(!out) return stop('arithmetic')
      return {...stamp,status:'hypothesis',amounts,...out,
        singletons:merged.singletons,conflicts:merged.conflicts,duplicates:merged.duplicates}
    }
    return Object.freeze({requests,finish,cancel})
  }
  return Object.freeze({begin})
}
