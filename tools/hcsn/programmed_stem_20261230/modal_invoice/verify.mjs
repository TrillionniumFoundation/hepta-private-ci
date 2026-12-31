import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {makeFastArithmetic,restoreFastArithmetic} from '../arithmetic_cell/arithmetic.js'
import {openDigits} from '../modal_digits/digits.mjs'
import {examples} from '../modal_digits/examples.mjs'
import {openInvoice,columns} from './invoice.mjs'

const sha=x=>createHash('sha256').update(x).digest('hex')
const read=name=>readFileSync(new URL(name,import.meta.url))
const plan=JSON.parse(read('PROTOCOL.json'))
for(const [name,hash] of Object.entries(plan.sha256))
  assert.equal(sha(read(name)),hash)
const reader=await openInvoice()
const ops=['add','sub']
const expected=(op,x,y)=>String(op==='add'?BigInt(x)+BigInt(y):BigInt(x)-BigInt(y))
const printed=i=>String(i).padStart(2,'0')
const join=(a,b)=>[...a,...b.map(s=>s.map(([x,y])=>[x+135,y]))]
const reject=r=>{
  assert.equal(r.status,'rejected');assert.equal(r.answer,null)
}
function verifyState(r) {
  assert.equal(r.authority,'DENY_ALL')
  assert.equal(r.external_actions,0)
  const [x,y]=r.amounts
  if(r.answer===null) {
    assert.equal(r.status,'unknown')
    assert.equal(r.trace.length,0)
    return
  }
  assert.equal(r.status,'hypothesis')
  assert.equal(r.answer,expected(r.op,x,y))
  const neg=r.answer.startsWith('-')
  assert.equal(r.trace.length,neg?4:2)
  for(const [i,t] of r.trace.entries()) {
    assert.equal(t.pass,i<2?'original':'magnitude')
    assert.equal(t.place,i%2?'tens':'ones')
    assert.equal(t.x,(i<2?x:y)[1-i%2])
    assert.equal(t.y,(i<2?y:x)[1-i%2])
    assert.equal(t.incoming,i%2?r.trace[i-1].outgoing:'0')
    const v=r.op==='add'?+t.x + +t.y + +t.incoming:+t.x - +t.y - +t.incoming
    assert.equal(t.digit,String((v+10)%10))
    assert.equal(t.outgoing,String(Number(v<0 || v>=10)))
  }
  assert.equal(r.minMargin,Math.min(...r.trace.map(t=>t.minMargin)))
}
function control() {
  const a=makeFastArithmetic(),w=a.weights()
  const flip=restoreFastArithmetic(Float32Array.from(w,(v,i)=>i<1280?-v:v))
  const zero=restoreFastArithmetic(new Float32Array(w.length))
  const out={weightsSHA256:sha(w),original:0,steps:0,blankRefused:0,flipWrong:0,flipHigh:0}
  for(const op of ops) for(let x=0;x<100;x++) for(let y=0;y<100;y++) {
    const args=[op,printed(x),printed(y)]
    const r=columns(a.digit,...args)
    assert.equal(r.answer,expected(...args))
    out.original++
    out.steps+=r.steps
    if(columns(zero.digit,...args)===null) out.blankRefused++
    if(op==='add') {
      const q=columns(flip.digit,...args)
      if(q && q.answer!==r.answer) {
        out.flipWrong++
        if(q.minMargin>=.999) out.flipHigh++
      }
    }
  }
  assert.equal(out.original,20000)
  assert.equal(out.blankRefused,20000)
  return out
}
function synthetic() {
  const pair=(a,b)=>join(examples[a],examples[b])
  const result={}
  for(const op of ops) {
    const doc=reader.create({op})
    const a=doc.putRow(0,pair(3,8),0)
    assert.equal(a.answer,null)
    const b=doc.putRow(1,pair(6,7),a.version)
    verifyState(b)
    assert.equal(b.answer,op==='add'?'105':'-29')
    const c=doc.beginEdit(1,1,b.version)
    assert.equal(c.revoked,b.version);assert.equal(c.answer,null)
    reject(doc.replaceDigit(1,1,examples[2],b.version))
    reject(doc.replaceDigit(0,0,examples[2],c.version))
    reject(doc.putRow(1,pair(6,2),c.version))
    const d=doc.replaceDigit(1,1,examples[2],c.version)
    verifyState(d)
    assert.equal(d.answer,op==='add'?'100':'-24')
    const e=doc.undo(d.version)
    assert.equal(e.revoked,d.version)
    assert.deepEqual(e.trace,b.trace)
    assert.equal(e.answer,b.answer)
    const f=doc.replaceDigit(0,0,[],e.version)
    assert.equal(f.revoked,e.version);assert.equal(f.answer,null)
    assert.equal(doc.undo(f.version).answer,b.answer)
    const g=doc.putRow(0,examples[1],doc.snapshot().version)
    assert.equal(g.answer,null)
    assert.equal(doc.undo(g.version).answer,b.answer)
    const i=doc.withdraw(doc.snapshot().version)
    assert.equal(i.answer,null);assert.ok(i.revoked!==null)
    reject(doc.undo(i.version))
    reject(doc.beginEdit(2,1,i.version))
    assert.deepEqual(doc.snapshot(),i)
    result[op]={first:b.answer,trace:b.trace,editing:c.answer,
      revised:d.answer,undone:e.answer,withdrawn:i.answer}
  }
  const t=reader.create()
  t.putRow(0,pair(0,7),0)
  assert.equal(t.putRow(1,pair(0,3),1).answer,'10')
  assert.equal(t.snapshot().amounts[0],'07')
  const x=t.beginEdit(0,0,2)
  assert.equal(t.undo(x.version).answer,'10')
  assert.throws(()=>reader.create({op:'mul'}))
  assert.throws(()=>reader.create({policy:'accept'}))
  return {control:control(),examples:result,leadingZero:t.snapshot().answer}
}

function shuffle(list) {
  let s=plan.seed>>>0
  for(let i=list.length-1;i>0;i--) {
    s^=s<<13;s^=s>>>17;s^=s<<5
    const j=(s>>>0)%(i+1)
    const temp=list[j];list[j]=list[i];list[i]=temp
  }
  return list
}
const correction=()=>({attempts:0,correct:0,wrong:0,refused:0,undoExact:0,staleRejected:0})
const counts=()=>({n:0,refused:0,computed:0,executorConsistent:0,
  operandsWrong:0,totalWrong:0,wrongWithHighCellMargin:0,cancelled:0,
  firstPassCarryChanged:0,signChanged:0,absErrorSum:0,maxAbsError:0,
  termsWrong:[0,0,0,0,0],singleWrong:correction(),singleMissing:correction()})

function retry(doc,prev,k,substitute,target,bin) {
  const r=k>>1,c=k%2
  const changed=doc.beginEdit(r,c,prev.version)
  assert.equal(changed.answer,null)
  assert.equal(changed.revoked,prev.answer===null?null:prev.version)
  reject(doc.replaceDigit(r,c,substitute,prev.version))
  bin.staleRejected++
  assert.equal(doc.snapshot(),changed)
  const q=doc.replaceDigit(r,c,substitute,changed.version)
  verifyState(q)
  bin.attempts++
  bin[q.answer===null?'refused':q.answer===target?'correct':'wrong']++
  const restored=doc.undo(q.version)
  assert.equal(restored.revoked,q.answer===null?null:q.version)
  for(const key of ['amounts','answer','trace','slots','minMargin','status'])
    assert.deepEqual(restored[key],prev[key])
  bin.undoExact++
}

// Counts describe an empirical resampling model, without reclassifying or
// treating the Cartesian products as independent new receipts.
function projection(delta,n,op) {
  const merge=(a,b,f)=>{
    const z=new Map()
    for(const [x,nx] of a) for(const [y,ny] of b) {
      const k=f(x,y)
      z.set(k,(z.get(k)??0)+nx*ny)
    }
    return z
  }
  const row=merge(delta,delta,(x,y)=>10*x+y)
  const total=merge(row,row,(x,y)=>op==='add'?x+y:x-y)
  const computed=Array.from(total.values()).reduce((x,y)=>x+y,0)
  const correctOperands=(delta.get(0)??0)**4
  const correctTotal=total.get(0)??0
  assert.ok(Number.isSafeInteger(n**4) && correctOperands<=correctTotal)
  return {all:n**4,computed,correctOperands,totalWrong:computed-correctTotal,
    cancelled:correctTotal-correctOperands,refused:n**4-computed}
}

async function replay(file) {
  const bytes=readFileSync(file)
  assert.equal(sha(bytes),plan.test.sha256)
  const raw=bytes.toString('ascii').trim().split(/\r?\n/).map(line=>{
    const row=line.split(',').map(Number)
    assert.ok(row.length===17 && row.every(x=>Number.isInteger(x)&&x>=0&&x<=100))
    assert.ok(row[16]<10)
    const xy=Array.from({length:8},(_,i)=>[row[2*i],row[2*i+1]])
    return {xy,truth:row[16],stroke:[xy.map(([x,y])=>[x,100-y])]}
  })
  assert.equal(raw.length,3498)
  const direct=await openDigits()
  const native=raw.map(({xy})=>direct.pen8(xy.map(([x,y])=>[x/50-1,y/50-1])).digit)
  const digest=sha(Uint8Array.from(native))
  assert.equal(digest,plan.test.nativeSHA256)
  const items=shuffle(raw.slice())
  const used=items.length-items.length%4
  const result={native:{n:raw.length,correct:0,digest},used,unused:items.length-used}
  // The native digest was calculated in source order.
  result.native.correct=raw.reduce((a,v,i)=>a+Number(v.truth===native[i]),0)
  for(const policy of ['joint','guarded','strict']) {
    const delta=new Map()
    const digit={correct:0,wrong:0,refused:0,marginRefusal:0}
    const out={digit,add:counts(),sub:counts()}
    for(let i=0;i<used;i+=4) {
      const four=items.slice(i,i+4)
      const [a,b,c,d]=four.map(v=>v.stroke)
      const truth=four.map(v=>v.truth),left=truth.slice(0,2).join(''),right=truth.slice(2).join('')
      let fingerprint
      for(const op of ops) {
        const doc=reader.create({policy,op}),bin=out[op]
        const first=doc.putRow(0,join(a,b),0)
        const r=doc.putRow(1,join(c,d),first.version)
        verifyState(r)
        if(!fingerprint) {
          fingerprint=r.slots
          for(const [j,v] of r.slots.entries()) {
            if(v.digit===null) {
              digit.refused++
              if(v.reason==='margin') digit.marginRefusal++
            } else {
              const k=v.digit-truth[j]
              delta.set(k,(delta.get(k)??0)+1)
              digit[k===0?'correct':'wrong']++
            }
          }
        } else assert.deepEqual(r.slots,fingerprint)
        const target=expected(op,left,right)
        const bad=truth.map((y,j)=>r.slots[j].digit===y?null:j).filter(j=>j!==null)
        bin.n++
        if(r.answer===null) bin.refused++
        else {
          bin.computed++
          if(r.answer===expected(op,...r.amounts)) bin.executorConsistent++
          bin.termsWrong[bad.length]++
          if(bad.length) bin.operandsWrong++
          if(r.answer!==target) {
            bin.totalWrong++
            if(r.minMargin>=.999) bin.wrongWithHighCellMargin++
          } else if(bad.length) bin.cancelled++
          const error=Math.abs(Number(r.answer)-Number(target))
          bin.absErrorSum+=error
          bin.maxAbsError=Math.max(bin.maxAbsError,error)
          if(r.answer.startsWith('-')!==target.startsWith('-')) bin.signChanged++
          const carry=(u,v)=>op==='add'?u+v>=10:u<v
          if(carry(truth[1],truth[3])!==carry(r.slots[1].digit,r.slots[3].digit))
            bin.firstPassCarryChanged++
        }
        if(bad.length===1) {
          const j=bad[0]
          let k=i+4
          while(items[k%items.length].truth!==truth[j]) k++
          const index=k%items.length
          assert.ok(index<i || index>=i+4)
          const s=items[index].stroke
          retry(doc,r,j,s,target,r.answer===null?bin.singleMissing:bin.singleWrong)
        }
        doc.withdraw(doc.snapshot().version)
      }
    }
    for(const op of ops) out[op].resampled=projection(delta,used,op)
    result[policy]=out
  }
  const {guarded:g,joint:j}=result
  result.guardRetained=ops.every(op=>g[op].computed>=plan.minComputed &&
    g[op].totalWrong*j[op].computed < j[op].totalWrong*g[op].computed)
  return result
}
const data=process.argv[2]?await replay(process.argv[2]):synthetic()
console.log(JSON.stringify(data,null,2))
