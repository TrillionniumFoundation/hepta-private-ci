import {openInvoice} from '../modal_invoice/invoice.mjs'
import {openPreview} from '../modal_preview/preview.mjs'
import {openVoice} from './voice.mjs'
import {illustrator} from './view.mjs'

const stamp={authority:'DENY_ALL',external_actions:0}
const refuse=reason=>({...stamp,status:'rejected',reason,answer:null})
function decimal(text) {
  if(typeof text!=='string' || !/^-?[0-9]{1,3}$/.test(text))
    throw Error('bad integer amount')
  const magnitude=text.replace(/^-/,'').padStart(3,'0')
  return (text.startsWith('-')?'-':'')+magnitude.slice(0,-2)+'.'+magnitude.slice(-2)
}
function describe(doc,sequence,withdrawn,revoked) {
  const status=withdrawn?'withdrawn':doc.status==='hypothesis'?'hypothesis':'rejected'
  const header={...stamp,status,version:doc.version,sequence,revoked}
  if(status!=='hypothesis') return Object.freeze({...header,answer:null,note:null})
  const [x,y]=doc.amounts.map(decimal)
  const op=doc.op==='add'?'+':'-'
  const answer=x+op+y+'='+decimal(doc.answer)
  const step=doc.trace.at(-2),last=doc.trace.at(-1)
  const note=doc.op==='add'?(last.outgoing==='1'?'向整数位进一':
    step.outgoing==='1'?'向十分位进一':'本次相加无进位'):
    last.pass==='magnitude'?'交换两行求绝对值，结果为负':
    step.outgoing==='1'?'从十分位借一':'本次相减无借位'
  if(!/^[0-9]\.[0-9]{2}[+-][0-9]\.[0-9]{2}=-?[0-9]\.[0-9]{2}$/.test(answer))
    throw Error('unexpected expression')
  return Object.freeze({...header,answer,note})
}

function build(state,preview,voice) {
  const ink=preview.emit(state)
  if(preview.read(ink).status!==state.status) throw Error('marker mismatch')
  const codes=state.status==='hypothesis'?'@'+state.answer.replaceAll('-','~')+'@':
              state.status==='withdrawn'?'%':'!'
  const speech=voice.speak(codes)
  const {sampleRate,cues,pcm,wav}=speech
  const draw=illustrator(state,ink,speech)
  const frames=[]
  for(const [i,unit] of cues.entries()) {
    if(i>0) frames.push({start:cues[i-1].end,end:unit.start,active:-1})
    frames.push({start:unit.start,end:unit.end,active:i})
  }
  for(const f of frames) f.svg=draw(f.active,f.end/pcm.length)
  const poster=draw(-1,0)
  const length=pcm.length
  const find=sample=>Number.isSafeInteger(sample) && sample>=0 && sample<length?
    frames.find(r=>sample>=r.start && sample<r.end):null
  function slice(start,limit) {
    const frame=find(start)
    if(!frame || !Number.isSafeInteger(limit) || limit<=0) return null
    const end=Math.min(start+limit,frame.end)
    return {start,end,active:frame.active,svg:frame.svg,
      samples:Float32Array.from(pcm.subarray(start,end),v=>v/32768)}
  }
  function exportCopy() {
    return {state,sampleRate,length,cues:cues.map(c=>({...c})),frames:frames.map(f=>({...f})),
      poster,wav:wav.slice()}
  }
  // Local equality with this exact render. No claim about the origin of a copy.
  function checkCopy(p) {
    try {
      return p?.sampleRate===sampleRate && p.length===length && p.poster===poster &&
        JSON.stringify(p.state)===JSON.stringify(state) &&
        JSON.stringify(p.cues)===JSON.stringify(cues) &&
        JSON.stringify(p.frames)===JSON.stringify(frames) &&
        p.wav instanceof Uint8Array && p.wav.length===wav.length &&
        wav.every((b,i)=>p.wav[i]===b)
    } catch { return false }
  }
  return {sampleRate,length,poster,slice,exportCopy,checkCopy,
          frame:s=>find(s)?.svg??null}
}

export async function openReceipt() {
  const [input,preview,voice]=await Promise.all([openInvoice(),openPreview(),openVoice()])
  function create(options) {
    const doc=input.create(options)
    let state=describe(doc.snapshot(),0,false,null),media=null
    const listeners=new Set()
    function invalidate(next,withdrawn) {
      const revoked=state.status==='hypothesis'?Object.freeze({
        version:state.version,sequence:state.sequence}):null
      // Invalidate old handles before notifying UI code, even on same-version cancellation.
      media=null
      state=describe(next,state.sequence+1,withdrawn,revoked)
      for(const listener of listeners) listener(state)
      return state
    }
    function method(key) {
      return (...args)=>{
        const next=doc[key](...args)
        if(next.status==='rejected') return refuse(next.reason)
        return invalidate(next,next.reason==='editing' || next.reason==='withdrawn')
      }
    }
    function withdrawVersion(expected) {
      if(expected!==state.version) return refuse('stale')
      if(state.status==='withdrawn') return state
      return invalidate(doc.snapshot(),true)
    }
    function subscribe(listener) {
      if(typeof listener!=='function') throw new TypeError('listener required')
      listeners.add(listener)
      return ()=>listeners.delete(listener)
    }
    function lease() {
      const issued=state
      if(!media) media=build(state,preview,voice)
      const current=()=>issued===state
      return Object.freeze({current,state:issued,sampleRate:media.sampleRate,length:media.length,
        frame:s=>current()?media.frame(s):null,
        slice:(s,n)=>current()?media.slice(s,n):null,
        exportCopy:()=>current()?media.exportCopy():null,
        checkCopy:p=>current() && media.checkCopy(p)})
    }
    return Object.freeze({snapshot:()=>state,lease,subscribe,withdrawVersion,
      putRow:method('putRow'),beginEdit:method('beginEdit'),replaceDigit:method('replaceDigit'),
      undo:method('undo'),withdraw:method('withdraw')})
  }
  return Object.freeze({create,verified:preview.verified && voice.verified})
}

// The supplied <audio controls> remains paused until the user asks for playback.
// A revision stops this binding and discards its old URL before the next render.
export function bindPlayer(session,image,audio) {
  let url=null,handle=null,raf=null,poster=null,svg=null
  function show(value) {
    if(value && svg!==value) {
      svg=value
      image.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(value)
    }
  }
  function refresh() {
    if(!handle?.current()) return
    const sample=Math.floor(audio.currentTime*handle.sampleRate)
    show(handle.frame(sample)??poster)
  }
  function tick() {
    refresh()
    if(!audio.paused && handle?.current()) raf=requestAnimationFrame(tick)
    else raf=null
  }
  function playing() {if(raf===null) tick()}
  function clear() {
    handle=null
    if(raf!==null) cancelAnimationFrame(raf)
    raf=null
    audio.pause()
    audio.removeAttribute('src')
    audio.load()
    if(url!==null) URL.revokeObjectURL(url)
    url=null
    svg=poster=null
    image.removeAttribute('src')
  }
  function render() {
    clear()
    handle=session.lease()
    const copy=handle.exportCopy()
    poster=copy.poster
    show(poster)
    url=URL.createObjectURL(new Blob([copy.wav],{type:'audio/wav'}))
    audio.src=url
  }
  audio.autoplay=false
  audio.addEventListener('play',playing)
  audio.addEventListener('seeked',refresh)
  audio.addEventListener('timeupdate',refresh)
  const unsubscribe=session.subscribe(render)
  render()
  return ()=>{
    unsubscribe()
    audio.removeEventListener('play',playing)
    audio.removeEventListener('seeked',refresh)
    audio.removeEventListener('timeupdate',refresh)
    clear()
  }
}
