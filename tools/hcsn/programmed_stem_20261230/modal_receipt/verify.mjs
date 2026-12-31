import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {openReceipt,bindPlayer} from './receipt.mjs'
import {openVoice,pointIntervention} from './voice.mjs'
import {originalHead,receiptHead,changed} from './weights.mjs'
import {examples,alternate,variation} from '../modal_digits/examples.mjs'
import {openPreview} from '../modal_preview/preview.mjs'

const hash=a=>createHash('sha256').update(a).digest('hex')
const record=answer=>({answer,status:'hypothesis',external_actions:0,authority:'DENY_ALL'})
const pair=(a,b)=>[...examples[a],...examples[b].map(s=>s.map(([x,y])=>[x+135,y]))]
const reader=await openReceipt()
const markers=await openPreview()
const refs=new Map()
for(const text of '0123456789.-+=') {
  const svg=markers.emit(record(text)).svg
  const path=svg.match(/<path d="([^"]+)"/)[1]
  const commands=Array.from(path.matchAll(/([ML])(\d+),(\d+)/g))
    .filter(m=>+m[2]>18 && +m[2]<=36).map(m=>m[1]+(+m[2]-18)+','+m[3]).join('')
  assert.ok(commands && !refs.has(commands))
  refs.set(commands,text)
}
function visual(svg,n) {
  const decoded=[]
  for(const m of svg.matchAll(/<path data-slot="(\d+)" [^>]*d="([^"]+)"/g)) {
    const j=+m[1]
    if(j>0 && j<n-1) {
      assert.ok(refs.has(m[2]))
      decoded[j-1]=refs.get(m[2])
    }
  }
  return decoded.join('')
}
const report={originalHead,receiptHead,changed,intervention:pointIntervention(),
  expressions:[],samplesChecked:0,framesChecked:0,cuesChecked:0,
  timingFaults:0,stateFaults:0,revokedHandles:0}
const voices=new Set(['0123456789','@','!','%','.','+','~','='])
function inspect(h,expected) {
  const p=h.exportCopy(),c=p.cues.map(z=>z.token).join('')
  const code=expected===null?p.state.status==='withdrawn'?'%':'!':'@'+expected.replaceAll('-','~')+'@'
  assert.equal(c,code)
  assert.equal(h.state.answer,expected)
  assert.equal(h.state.authority,'DENY_ALL')
  assert.equal(h.state.external_actions,0)
  assert.equal(p.length,h.length)
  assert.equal(p.sampleRate,16000)
  assert.equal(Buffer.from(p.wav.subarray(0,4)).toString(),'RIFF')
  const v=new DataView(p.wav.buffer)
  assert.equal(v.getUint32(24,true),16000)
  assert.equal(v.getUint32(40,true),2*h.length)
  assert.equal(p.wav.length,44+2*h.length)
  assert.equal(p.frames.length,2*p.cues.length-1)
  assert.equal(h.frame(-1),null);assert.equal(h.frame(h.length),null)
  assert.equal(h.slice(1,0),null)
  assert.ok(h.checkCopy(p))
  assert.equal(visual(p.poster,expected?c.length:2),expected??'')
  let s=0
  for(const [i,frame] of p.frames.entries()) {
    assert.equal(frame.start,s)
    assert.equal(frame.active,i%2?-1:i/2)
    assert.equal(h.frame(s),frame.svg)
    assert.equal(h.frame(frame.end-1),frame.svg)
    assert.equal(visual(frame.svg,expected?c.length:2),expected??'')
    assert.ok(frame.svg.includes('data-active="'+frame.active+'"'))
    if(i%2===1) assert.equal(frame.end-s,1920)
    else {
      const cue=p.cues[i/2]
      assert.equal(cue.start,s);assert.equal(cue.end,frame.end)
      assert.ok(frame.svg.includes('#fae7a8'))
      report.cuesChecked++
    }
    let peak=0
    while(s<frame.end) {
      const part=h.slice(s,947)
      assert.ok(part.end<=frame.end && part.end>s)
      assert.equal(part.svg,frame.svg)
      assert.equal(part.active,frame.active)
      for(const x of part.samples) {
        assert.equal(x*32768,v.getInt16(44+2*s,true))
        peak=Math.max(peak,Math.abs(x*32768));s++
      }
      assert.equal(s,part.end)
    }
    assert.equal(peak,i%2?0:26500)
    report.framesChecked++
  }
  assert.equal(s,h.length)
  report.samplesChecked+=s
  voices.add(c)
  report.expressions.push({answer:expected,status:p.state.status,version:p.state.version,
    sequence:p.state.sequence,wavSHA256:hash(p.wav),posterSHA256:hash(p.poster),samples:s,frames:p.frames.length})
  return p
}
function stale(h,p) {
  assert.equal(h.current(),false)
  assert.equal(h.exportCopy(),null)
  assert.equal(h.frame(0),null)
  assert.equal(h.slice(0,1),null)
  assert.equal(h.checkCopy(p),false)
  report.revokedHandles++
}
function ticket(op='add',policy='guarded') {
  const q=reader.create({op,policy})
  assert.equal(q.putRow(0,pair(3,8),0).answer,null)
  assert.equal(q.putRow(1,pair(6,7),1).version,2)
  return q
}
for(const op of ['add','sub']) {
  const q=ticket(op),h=q.lease()
  const first=op==='add'?'0.38+0.67=1.05':'0.38-0.67=-0.29'
  const second=op==='add'?'0.38+0.62=1.00':'0.38-0.62=-0.24'
  const p=inspect(h,first)
  for(const change of [
    x=>x.cues[3].start++,x=>x.frames[3].end--,x=>x.wav[321]^=1,
    x=>x.frames[1].svg=x.frames[0].svg,x=>x.state={...x.state,version:999},
    x=>x.wav=x.wav.slice(0,-2)
  ]) {
    const t=h.exportCopy()
    change(t)
    assert.equal(h.checkCopy(t),false)
    report.timingFaults++
  }
  assert.ok(h.checkCopy(p))
  assert.ok(h.slice(Math.floor(h.length/2),128))
  const editing=q.beginEdit(1,1,2)
  assert.equal(editing.status,'withdrawn')
  assert.deepEqual(editing.revoked,{version:2,sequence:2})
  stale(h,p)
  const blocked=q.lease(),t=inspect(blocked,null)
  assert.equal(q.replaceDigit(1,1,examples[2],2).reason,'stale')
  assert.ok(blocked.current())
  const changed=q.replaceDigit(1,1,examples[2],3)
  stale(blocked,t)
  const h2=q.lease(),p2=inspect(h2,second)
  assert.equal(h2.checkCopy({...p2,wav:p.wav}),false)
  assert.equal(h2.checkCopy({...p2,frames:p.frames}),false)
  report.stateFaults+=2
  const cancelled=q.withdrawVersion(changed.version)
  assert.equal(cancelled.version,changed.version)
  assert.ok(cancelled.sequence>changed.sequence)
  assert.equal(q.withdrawVersion(cancelled.version),cancelled)
  assert.equal(q.withdrawVersion(2).reason,'stale')
  stale(h2,p2)
  const gone=q.lease(),t2=inspect(gone,null)
  assert.ok(!gone.checkCopy(p2))
  const previous=q.undo(cancelled.version)
  stale(gone,t2)
  assert.equal(previous.answer,first)
  const restored=q.lease(),r=inspect(restored,first)
  assert.equal(hash(r.wav),hash(p.wav))
  assert.equal(restored.checkCopy(p),false)
  report.stateFaults++
  assert.equal(q.replaceDigit(0,0,[],previous.version).status,'rejected')
  stale(restored,r)
  inspect(q.lease(),null)
  const end=q.withdraw(q.snapshot().version)
  assert.equal(q.undo(end.version).reason,'noHistory')
  assert.equal(q.snapshot().status,'withdrawn')
}

const falseCase=ticket('add','joint')
const f=falseCase.replaceDigit(0,1,variation(alternate[8],8),2)
assert.equal(f.answer,'0.30+0.67=0.97')
inspect(falseCase.lease(),f.answer)
report.semanticFailure={intended:'0.38+0.67=1.05',rendered:f.answer}
const zero=reader.create({op:'sub'})
zero.putRow(0,pair(0,3),0)
zero.putRow(1,pair(0,3),1)
inspect(zero.lease(),'0.03-0.03=0.00')

// DOM and URL lifetime test, without invoking an actual audio device.
function player() {
  const q=ticket(),audio=new EventTarget(),image={removeAttribute(){this.src=null}}
  const oldCreate=URL.createObjectURL,oldDrop=URL.revokeObjectURL
  let created=0,revoked=0,paused=0
  const pending=new Set()
  URL.createObjectURL=blob=>{
    assert.equal(blob.type,'audio/wav')
    const u=oldCreate(blob);pending.add(u);created++;return u
  }
  URL.revokeObjectURL=u=>{assert.ok(pending.delete(u));revoked++;oldDrop(u)}
  audio.removeAttribute=()=>{audio.src=null}
  audio.pause=()=>{paused++;audio.paused=true}
  audio.load=()=>{audio.currentTime=0}
  try {
    const dispose=bindPlayer(q,image,audio)
    assert.equal(audio.autoplay,false)
    audio.currentTime=.1
    audio.dispatchEvent(new Event('seeked'))
    assert.ok(decodeURIComponent(image.src).includes('data-active="0"'))
    const prior=audio.src
    q.withdrawVersion(2)
    assert.ok(!pending.has(prior))
    assert.ok(decodeURIComponent(image.src).includes('已撤回'))
    dispose()
    assert.equal(audio.src,null)
    assert.equal(image.src,null)
    assert.equal(pending.size,0)
  } finally {
    URL.createObjectURL=oldCreate
    URL.revokeObjectURL=oldDrop
  }
  return {created,revoked,paused}
}
report.simulatedPlayer=player()
if(process.argv.includes('--raster')) {
  const session=ticket(),p=session.lease().exportCopy()
  session.withdrawVersion(2)
  const gone=session.lease().exportCopy()
  const sub=ticket('sub').lease().exportCopy()
  console.log(JSON.stringify({poster:p.poster,plus:p.frames[10].svg,
    decimal:p.frames[24].svg,negative:sub.frames[22].svg,withdrawn:gone.poster}))
} else if(process.argv.includes('--voice')) {
  const voice=await openVoice()
  for(const d of '0123456789') voices.add(d)
  console.log(JSON.stringify(Array.from(voices,code=>{
    const r=voice.speak(code)
    return {code,sha256:hash(r.wav),calls:r.calls,cues:r.cues}
  })))
} else console.log(JSON.stringify(report,null,2))
