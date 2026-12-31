import {openJoint} from '../modal_joint/joint.mjs'
import {makeFastArithmetic, routeColumns} from '../arithmetic_cell/arithmetic.js'

const stamp={authority:'DENY_ALL',external_actions:0}
const policies=['joint','guarded','strict']
const index=k=>k===0 || k===1
const operation=op=>op==='add' || op==='sub'
const pair=s=>typeof s==='string' && /^[0-9]{2}$/.test(s)
const unknown=reason=>Object.freeze({digit:null,reason})
const empty=()=>Array.from({length:4},()=>unknown('missing'))

// Keep only the decision needed for a later correction. No coordinates,
// classifier vectors or images enter the edit history.
function decide(raw,policy) {
  if(!raw || raw.digit===null) return unknown(raw?.reason??'unreadable')
  const {digit,reason,pen,penMargin,opticMargin}=raw
  if(policy==='guarded' &&
     (pen!==digit || penMargin<2 || (reason!=='complement' && opticMargin<.016)))
    return unknown('margin')
  if(policy==='strict' && (reason!=='match' || penMargin<4 || opticMargin<.016))
    return unknown('margin')
  return Object.freeze({digit,reason})
}

// Arithmetic alone. The document API below binds this schedule to its
// private HCSN cell. Recording the actual calls also shows negative retries.
export function columns(digit,op,left,right) {
  if(!operation(op) || !pair(left) || !pair(right)) return null
  const trace=[]
  const read=(kind,x,y,incoming)=>{
    const out=digit(kind,x,y,incoming)
    if(out) trace.push(Object.freeze({
      pass:trace.length<2?'original':'magnitude',
      place:trace.length%2===0?'ones':'tens',
      x,y,incoming,digit:out.digit,outgoing:out.carry,minMargin:out.minMargin
    }))
    return out
  }
  const value=routeColumns(read,op,left,right)
  return value?Object.freeze({...value,trace:Object.freeze(trace)}):null
}

export async function openInvoice() {
  const eye=await openJoint(),arithmetic=makeFastArithmetic()
  function create({op='add',policy='guarded'}={}) {
    if(!operation(op) || !policies.includes(policy)) throw new TypeError('invoice configuration')
    let slots=empty(),version=0,history=[],pending=null
    function state(reason,revoked) {
      const amount=i=>slots.slice(i,i+2).some(c=>c.digit===null)?null:
        slots.slice(i,i+2).map(c=>c.digit).join('')
      const amounts=Object.freeze([amount(0),amount(2)])
      const out=columns(arithmetic.digit,op,...amounts)
      return Object.freeze({...stamp,op,policy,version,revoked,amounts,
        slots:Object.freeze(slots.slice()),status:out?'hypothesis':'unknown',
        reason:out?'computed':amounts.every(pair)?'arithmetic':reason,
        answer:out?.answer??null,trace:out?.trace??Object.freeze([]),
        minMargin:out?.minMargin??null})
    }
    let current=state('empty',null)
    function reject(reason) {
      return Object.freeze({...stamp,status:'rejected',reason,answer:null,version,revoked:null})
    }
    function update(next,reason,remember=true) {
      const revoked=current.answer===null?null:version
      if(remember) {
        history.push(slots)
        if(history.length>8) history.shift()
      }
      slots=next
      version++
      current=state(reason,revoked)
      return current
    }
    function putRow(row,strokes,expected,{orientation='upright'}={}) {
      if(expected!==version) return reject('stale')
      if(!index(row) || pending!==null) return reject('edit')
      const read=eye.line(strokes,{expectedCount:2,orientation})
      const cells=read.parts.length===2?read.parts.map(r=>decide(r,policy)):
        [unknown(read.reason),unknown(read.reason)]
      const next=slots.slice()
      next.splice(2*row,2,...cells)
      return update(next,'incomplete')
    }
    function beginEdit(row,col,expected) {
      if(expected!==version) return reject('stale')
      if(!index(row) || !index(col) || pending!==null) return reject('edit')
      const next=slots.slice()
      pending=2*row+col
      next[pending]=unknown('editing')
      return update(next,'editing')
    }
    function replaceDigit(row,col,strokes,expected,{orientation='upright'}={}) {
      if(expected!==version) return reject('stale')
      if(!index(row) || !index(col)) return reject('edit')
      const k=2*row+col
      if(pending!==null && pending!==k) return reject('edit')
      const next=slots.slice(),remember=pending===null
      next[k]=decide(eye.read(strokes,{orientation}),policy)
      pending=null
      return update(next,'incomplete',remember)
    }
    function undo(expected) {
      if(expected!==version) return reject('stale')
      if(!history.length) return reject('noHistory')
      pending=null
      return update(history.pop(),'undone',false)
    }
    function withdraw(expected) {
      if(expected!==version) return reject('stale')
      history=[]
      pending=null
      return update(empty(),'withdrawn',false)
    }
    return Object.freeze({putRow,beginEdit,replaceDigit,undo,withdraw,snapshot:()=>current})
  }
  return Object.freeze({create})
}
