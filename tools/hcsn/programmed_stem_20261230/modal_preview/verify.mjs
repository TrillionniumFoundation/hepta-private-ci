import {openPreview} from './preview.mjs'
import state from '../modal_state/run.cjs'
import accept from '../modal_accept/run.cjs'

function check(ok) { if(!ok) throw new Error('preview test failed') }
function same(a,b) { return a.length===b.length && a.every((v,i)=>v===b[i]) }
function fails(fn) {
  let failed=false
  try { fn() } catch { failed=true }
  check(failed)
}
// Check the coordinates sent to the canvas, not browser rasterization.
function mockCanvas(width,height) {
  let count=0,depth=0
  function point(x,y) {
    const r=ctx.lineCap==='round' ? ctx.lineWidth/2 : 0
    check(x>=r-1e-6 && x<=width-r+1e-6 && y>=r-1e-6 && y<=height-r+1e-6)
    count++
  }
  const ctx={save(){depth++},restore(){depth--},setTransform(){},clearRect(){},
             fillRect(){},beginPath(){},stroke(){},moveTo:point,lineTo:point}
  return {width,height,getContext(k){check(k==='2d');return ctx},
          verify(){check(depth===0 && count>0)}}
}
const preview=await openPreview()
const emit=state.openOutput()
const read=accept.openReader()
const base={authority:'DENY_ALL',external_actions:0}
const query=answer=>({...base,status:'hypothesis',answer})
const alphabet=Array.from({length:95},(_,i)=>String.fromCharCode(i+32))
alphabet.push(...'青贝宁知松ÉáéøćėŠš')
const tests=alphabet.map(c=>query('A'+c+'B'))
const mixed='青贝宁知松ÉáéøćėŠš AZ19!'.repeat(2)
check(mixed.length===38)
for(const s of ['Mira Lake','宁知松',mixed,'青'.repeat(38),'A','?*']) tests.push(query(s))
for(const status of ['rejected','withdrawn']) tests.push({...base,status})
let comparisons=0,points=0,panels=0
for(const record of tests) {
  const x=preview.emit(record),y=emit(record)
  for(const k of ['wav','touch','ink']) check(same(x[k],y[k]))
  check(x.svg===y.svg)
  comparisons+=4
  const answer=preview.read(x)
  check(answer.status===record.status && answer.authority==='DENY_ALL' &&
        answer.external_actions===0 && answer.label===null)
  check(answer.status===read.packet(y).status)
  const z=preview.audio(x)
  const v=new DataView(y.wav.buffer,y.wav.byteOffset,y.wav.byteLength)
  check(z.sampleRate===8000 && z.samples instanceof Float32Array &&
        44+z.samples.length*2===y.wav.length)
  check(z.samples.every((s,i)=>s*32768===v.getInt16(44+2*i,true)))
  points+=z.samples.length
  for(const [w,h] of [[320,80],[140,320],[1200,180],[37,43]]) {
    const canvas=mockCanvas(w,h)
    const grid=preview.draw(canvas,x)
    check(grid.track==='ink' && grid.rows*grid.columns>=x.ink.length/108)
    canvas.verify()
    panels++
  }
}
for(const status of ['declined','signature','conflict','inactive','budget']) {
  const x=preview.emit({...base,status,answer:null})
  check(preview.read(x).status==='rejected')
  fails(()=>preview.emit({...base,status,answer:'A'}))
}
for(const status of ['rejected','withdrawn']) {
  const x=preview.emit({...base,status,get answer(){throw new Error('body leak')}})
  check(x.ink.length===324 && preview.read(x).status===status)
}
const x=preview.emit(query(mixed))
let accepted=0,unknown=0
for(let mask=0;mask<16;mask++) {
  const v={}
  ;['ink','svg','wav','touch'].forEach((k,i)=>{if(mask&(1<<i))v[k]=x[k]})
  const q=preview.read(v)
  check(q.status===read.packet(v).status)
  if(q.status==='hypothesis') accepted++
  else if(q.status==='unknown') unknown++
}
check(accepted===10 && unknown===6)
for(const track of ['audio','touch']) {
  const canvas=mockCanvas(480,120)
  const view=preview.draw(canvas,x,{track,background:'#ffffff'})
  check(view.track===track && view.bins>0)
  canvas.verify()
  panels++
}
const invalid=[base,query(''),query('A'.repeat(39)),query('A '),query('甲'),query('A\nB'),
               {...query('A'),authority:'allow'},{...query('A'),external_actions:false}]
for(const v of invalid) fails(()=>preview.emit(v))
fails(()=>preview.draw(mockCanvas(100,100),x,{padding:51}))
fails(()=>preview.audio({wav:x.wav.slice(0,-1)}))
const summary={alphabet:alphabet.length,records:tests.length,equalTracks:comparisons,
               equalSamples:points,canvasChecks:panels,masks:{accepted,unknown},
               mappedDeclines:5,rejectedInvalidRecords:invalid.length+5}
console.log(JSON.stringify(summary))
