import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync,writeFileSync,mkdirSync,openSync,readSync,closeSync} from 'node:fs'
import {join} from 'node:path'
import {makeBank,openEncoder} from './edit.mjs'
import {groupIndex} from '../modal_confirm/groups.mjs'
import {makeFastArithmetic} from '../arithmetic_cell/arithmetic.js'

const digest=x=>createHash('sha256').update(x).digest('hex')
const local=name=>readFileSync(new URL(name,import.meta.url))
const plan=JSON.parse(local('PROTOCOL.json')),split=JSON.parse(local('SPLIT.json'))
for(const [name,sha] of Object.entries(plan.sha256)) assert.equal(digest(local(name)),sha)
const oldSource=local('../modal_digits/digits.mjs').toString()
const same=oldSource.slice(oldSource.indexOf('const clamp='),oldSource.indexOf('function opticFeatures'))
  .replace('const copies=810\n','')
assert.ok(local('state.mjs').toString().includes(same))
const arms=['trusted','blind','unguarded','raw','shown','misled']
function check(path,sha) {
  const data=readFileSync(path)
  assert.equal(digest(data),sha)
  return data
}
function random(seed) {
  return ()=>{seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;return seed>>>0}
}
function mix(a,rng) {
  a=a.slice()
  for(let j=a.length-1;j>0;j--) {
    const k=rng()%(j+1),x=a[k]
    a[k]=a[j];a[j]=x
  }
  return a
}
function trainGroups(path) {
  const file=openSync(path,'r'),bytes=Buffer.alloc(14989)
  try {assert.equal(readSync(file,bytes,0,bytes.length,0),bytes.length)}
  finally {closeSync(file)}
  assert.equal(digest(bytes),plan.trainIndex)
  return bytes.subarray(1)
}
function records(data,groups,encode) {
  const values=data.toString().trim().split(/\r?\n/).map((s,i)=>{
    const row=s.split(',').map(Number)
    assert.equal(row.length,17)
    const y=row[16],g=groups[2*i+1]
    assert.equal(groups[2*i],y)
    const path=Array.from({length:8},(_,j)=>[row[j*2],row[j*2+1]])
    const x=encode(path)
    const coords={h:Float64Array.from(row.slice(0,16),v=>v/50-1),base:x.base}
    return {y,g,x,coords}
  })
  assert.equal(groups.length,values.length*2)
  return values
}
function assign(train) {
  const groups=mix(Array.from({length:30},(_,i)=>i),random(split.groupSeed))
  const history=train.filter(x=>groups.slice(0,6).includes(x.g))
  const rounds=groups.slice(6,13).map(g=>train.filter(x=>x.g===g))
  const teachers=train.filter(x=>groups.slice(13).includes(x.g))
  const stream=rounds.flat(),rng=random(split.pairSeed)
  assert.equal(train.length,history.length+stream.length+teachers.length)
  const unused=new Set(teachers),supply=[]
  for(let d=0;d<10;d++) {
    const need=mix(stream.filter(v=>v.y===d),rng)
    const pool=mix(teachers.filter(v=>v.y===d),rng).sort((a,b)=>a.g-b.g)
    const half=Math.floor(pool.length/2)
    assert.ok(half>=need.length)
    supply.push(pool)
    for(const [i,v] of need.entries()) {
      const a=pool[i],b=pool[half+i]
      assert.ok(unused.delete(a) && unused.delete(b))
      assert.ok(new Set([v.g,a.g,b.g]).size===3)
      assert.notDeepEqual(a.coords.h,b.coords.h)
      assert.notDeepEqual(a.coords.h,v.coords.h)
      assert.notDeepEqual(b.coords.h,v.coords.h)
      v.blind=vote(a,b)
    }
  }
  function vote(a,b) {return a.x.base===b.x.base?a.x.base:null}
  function alternative(d) {
    const t=supply[d],j=rng()%t.length
    return vote(t[j],t[(j+Math.floor(t.length/2))%t.length])
  }
  for(const v of stream) {
    const wrong=v.y===6 || v.y===9?15-v.y:(v.y+1)%10
    v.shown=v.x.base!==null && v.x.base!==v.y?alternative(v.x.base):v.blind
    v.misled=alternative(wrong)
    v.trusted=v.raw=v.unguarded=v.y
  }
  return {history,rounds,sizes:{history:history.length,feedback:stream.length,
    donors:teachers.length,distinctBlindRewrites:teachers.length-unused.size}}
}
const value=(v,mode)=>mode==='raw'?v.coords:v.x
const scores=(rows,ds)=>{
  const r={correct:0,wrong:0,unknown:0}
  for(const [i,d] of ds.entries()) r[d===null?'unknown':d===rows[i].y?'correct':'wrong']++
  return r
}
function changes(rows,before,after) {
  const diff={gained:0,lost:0,newWrong:0,wrongRepaired:0,changed:0}
  for(let i=0;i<rows.length;i++) {
    const y=rows[i].y,a=before[i],b=after[i]
    if(a===b) continue
    diff.changed++
    if(b===y) diff.gained++
    if(a===y) diff.lost++
    if(b!==null && b!==y && (a===null || a===y)) diff.newWrong++
    if(a!==null && a!==y && b===y) diff.wrongRepaired++
  }
  return diff
}
const view=w=>Buffer.from(w.buffer,w.byteOffset,w.byteLength)
function updateArm(mode,history,rounds,folder) {
  const bank=makeBank(mode==='raw'?16:192)
  const features=history.map(v=>value(v,mode))
  const archive=history.slice(),locks=features.map(v=>v.base),support=[]
  const results=[]
  let signals=0,wrongSignals=0
  for(const rows of rounds) {
    const incoming=rows.map(v=>value(v,mode)),events=[]
    for(const [i,v] of rows.entries()) if(v[mode]!==null) {
      signals++
      wrongSignals+=Number(v[mode]!==v.y)
      events.push({...incoming[i],target:v[mode]})
    }
    const before=bank.checkpoint(),pre=incoming.map(bank.read)
    const log=bank.apply(events,features,support,{guard:mode!=='unguarded'})
    const after=bank.checkpoint(),post=incoming.map(bank.read)
    const change=changes(rows,pre,post)
    bank.restore(before)
    assert.equal(digest(view(before)),digest(view(bank.checkpoint())))
    assert.deepEqual(incoming.map(bank.read),pre)
    bank.restore(after)
    assert.equal(digest(view(after)),digest(view(bank.checkpoint())))
    assert.deepEqual(incoming.map(bank.read),post)
    results.push({signals:events.length,...log,pre:scores(rows,pre),post:scores(rows,post),
      outcomes:change,rollbackExact:true,weightSHA256:digest(view(after))})
    features.push(...incoming);archive.push(...rows);locks.push(...post);support.push(...events)
  }
  const final=features.map(bank.read),w=bank.checkpoint()
  const historyChanges=changes(archive,locks,final)
  if(mode!=='unguarded') assert.equal(historyChanges.changed,0)
  const stream=rounds.flat(),base=stream.map(v=>v.x.base)
  const firstPrediction=results.reduce((a,r)=>a+r.pre.correct,0)
  const srcFinal=final.slice(history.length)
  const output={signals,wrongSignals,historyChanges,firstPrediction,
    sourceStart:scores(stream,base),sourceEnd:scores(stream,srcFinal),
    corrected:changes(stream,base,srcFinal),steps:results,
    bytes:w.byteLength,nonzero:w.filter(v=>v!==0).length,weightSHA256:digest(view(w))}
  writeFileSync(join(folder,mode+'.f64'),view(w),{flag:'wx',mode:0o600})
  return output
}
async function update(train,index,folder) {
  const encode=await openEncoder()
  const rows=records(check(train,split.train),trainGroups(index),encode)
  const {history,rounds,sizes}=assign(rows)
  mkdirSync(folder,{mode:0o700})
  const results={}
  for(const mode of arms) results[mode]=updateArm(mode,history,rounds,folder)
  return {sizes,arms:results}
}
function tickets(rows,predictions) {
  const engine=makeFastArithmetic()
  const order=mix(Array.from(rows.keys()),random(plan.invoiceSeed))
  const stats={n:0,computed:0,wrongAmounts:0,wrongAdd:0,wrongSub:0}
  for(let i=0;i+3<order.length;i+=4) {
    stats.n++
    const ix=order.slice(i,i+4),d=ix.map(j=>predictions[j])
    if(d.includes(null)) continue
    const t=ix.map(j=>rows[j].y)
    const a=10*t[0]+t[1],b=10*t[2]+t[3],left=d.slice(0,2).join(''),right=d.slice(2).join('')
    stats.computed++
    if(d.some((x,j)=>x!==t[j])) stats.wrongAmounts++
    for(const op of ['add','sub']) {
      const answer=engine.run(op,left,right).answer
      assert.equal(answer,String(op==='add'?+left + +right:+left - +right))
      if(answer!==String(op==='add'?a+b:a-b)) stats[op==='add'?'wrongAdd':'wrongSub']++
    }
  }
  return stats
}
async function evaluate(test,index,folder) {
  const log=JSON.parse(local('HISTORY.json'))
  const banks={}
  for(const m of arms) {
    const bank=banks[m]=makeBank(m==='raw'?16:192)
    const bytes=check(join(folder,m+'.f64'),log.arms[m].weightSHA256)
    bank.restore(new Float64Array(Uint8Array.from(bytes).buffer))
  }
  // No held stroke is read until all weight checkpoints have been fixed.
  const groups=check(index,split.groups).subarray(14989)
  const rows=records(check(test,split.test),groups,await openEncoder())
  assert.equal(rows.length,3498)
  const base=rows.map(v=>v.x.base),before=scores(rows,base)
  const output={base:{...before,tickets:tickets(rows,base)},arms:{}}
  for(const mode of arms) {
    const b=banks[mode],x=rows.map(v=>value(v,mode))
    const predictions=x.map(b.read),saved=b.checkpoint()
    b.restore(new Float64Array(saved.length))
    assert.deepEqual(x.map(b.read),base)
    b.restore(saved)
    assert.deepEqual(x.map(b.read),predictions)
    const diff=changes(rows,base,predictions)
    const groups={improved:0,flat:0,worse:0,minGain:Infinity,maxGain:-Infinity}
    for(let g=0;g<14;g++) {
      let net=0
      for(const [j,v] of rows.entries()) if(v.g===g)
        net+=Number(predictions[j]===v.y)-Number(base[j]===v.y)
      groups[net>0?'improved':net<0?'worse':'flat']++
      groups.minGain=Math.min(groups.minGain,net)
      groups.maxGain=Math.max(groups.maxGain,net)
    }
    const count=scores(rows,predictions)
    const retained=log.arms[mode].steps.every(s=>!s.historyChanges) &&
      diff.gained>0 && diff.lost===0 && diff.newWrong===0
    output.arms[mode]={...count,diff,groups,tickets:tickets(rows,predictions),
      retained,blankReturnsBase:true,reinstallExact:true}
  }
  return output
}
function synthetic() {
  const b=makeBank(),before=b.checkpoint()
  const sample=x=>({h:Float64Array.from({length:192},(_,j)=>j?0:x),base:2})
  const events=[.8,.9,1.1,1.2].map(v=>({...sample(v),target:5}))
  const point=sample(1)
  const log=b.apply(events,[sample(-4)])
  const digit=b.read(point)
  assert.equal(digit,5)
  assert.equal(b.read(sample(-4)),2)
  b.restore(before)
  assert.equal(b.read(point),2)
  assert.throws(()=>b.restore(Float64Array.of(1)))
  const blocked=b.apply(events,[point])
  assert.equal(b.read(point),2)
  return {log,digit,restored:2,blocked}
}
const [action,...args]=process.argv.slice(2)
if(action==='index') {
  const bytes=groupIndex(check(args[0],plan.originalTrain).toString(),check(args[1],plan.originalTest).toString())
  assert.equal(digest(bytes),split.groups)
  process.stdout.write(bytes)
} else {
  const r=action==='update'?await update(...args):action==='evaluate'?await evaluate(...args):synthetic()
  console.log(JSON.stringify(r,null,2))
}
