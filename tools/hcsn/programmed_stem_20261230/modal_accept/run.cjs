'use strict'
const {readFileSync}=require('node:fs')
const {join}=require('node:path')
const {createHash}=require('node:crypto')
const {inflateSync}=require('node:zlib')
const digest=x=>createHash('sha256').update(x).digest('hex')
const text=x=>readFileSync(join(__dirname,x),'utf8')
const media=require('../modal_state/media.cjs')
const layer=require('../modal_state/layer.cjs')
const source=require('../modal_state/run.cjs')
const receiver=require('./receiver.cjs')
const packet=require('./packet.cjs')

function protocol() {
  const s=text('PROTOCOL.json')
  if(digest(s)!=='caca8880892cccedb375bb37577dfad7f0973d2bd5c9bf9ccb501fef55abec50') throw new Error('protocol')
  return JSON.parse(s)
}

function openReader() {
  const p=protocol()
  const refs=Array.from({length:6},(_,i)=>layer.program(i))
  const model=receiver.compile(refs,p,media)
  function receive(first,last) {
    const answer=model.classify(first,last).pair
    return {status:p.classes[answer],label:null,authority:'DENY_ALL',external_actions:0}
  }
  return Object.freeze({receive,packet:x=>receive(...packet.split(x))})
}
module.exports={openReader}

if(require.main===module) {
  const p=protocol()
  const oldText=text('../modal_state/RESULTS.json')
  if(digest(oldText)!=='b3f2404c3bbfb6a35a13204e381c4b90418d61da23ed4f1c34be424a3f498c58') throw new Error('state results')
  const old=JSON.parse(oldText)
  const emit=source.openOutput()
  const packetTests=packet.verify(emit,openReader(),p)
  const child=JSON.parse(text('../modal_family/CHILD.json'))
  const patch=JSON.parse(text('../modal_state/COLUMNS.json'))
  const raw=inflateSync(Buffer.from(child.f32le_zlib,'base64'))
  const head=layer.replace(raw,patch.start,Buffer.from(patch.f32le,'base64'))
  if(digest(raw)!==patch.source || digest(head)!==patch.result) throw new Error('source')
  const written=layer.render(layer.project(head),[14,15,16,17,18,19]).rows
  const base=layer.project(raw)
  const programs={written}
  for(const k of ['plain','repeat','joint','pitch']) {
    const chars=k==='plain'?'?!*?!*':old.chosen[k]
    programs[k]=layer.render(base,Array.from(chars,c=>c.charCodeAt(0))).rows
  }
  const report=require('./experiment.cjs').run(p,old,programs,media,receiver)
  process.stdout.write(JSON.stringify({...report,packetTests})+'\n')
}
