import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {groupIndex} from './groups.mjs'
import {measure,schedule,combine,strategies,openConfirm} from './confirm.mjs'
import {openJoint} from '../modal_joint/joint.mjs'
import {makeFastArithmetic} from '../arithmetic_cell/arithmetic.js'
import {columns} from '../modal_invoice/invoice.mjs'
import {examples} from '../modal_digits/examples.mjs'

const sha=x=>createHash('sha256').update(x).digest('hex')
const read=name=>readFileSync(new URL(name,import.meta.url))
const protocol=JSON.parse(read('PROTOCOL.json'))
for(const [k,h] of Object.entries(protocol.sha256)) assert.equal(sha(read(k)),h)
const client=await openConfirm(),eye=await openJoint(),engine=makeFastArithmetic()
const readout=(op,d)=>{
  const text=d.join('')
  const r=columns(engine.digit,op,text.slice(0,2),text.slice(2))
  assert.equal(r.answer,oracle(op,d))
  return r.answer
}
function oracle(op,d) {
  const left=10*d[0]+d[1],right=10*d[2]+d[3]
  return String(op==='add'?left+right:left-right)
}
const transform=(s,dx)=>s.map(line=>line.map(([x,y])=>[x+dx,y+dx]))
function synthetic() {
  const src=[examples[3],examples[8],examples[6],examples[7]]
  const report={}
  for(const mode of strategies) {
    const c=client.begin(src,{strategy:mode})
    const copies=c.requests.map(k=>transform(src[k],40))
    const q=c.finish(copies)
    assert.equal(q.answer,mode==='single'?'105':null)
    assert.equal(c.finish(copies).reason,'closed')
    const a=client.begin(src,{strategy:mode})
    a.cancel()
    assert.equal(a.finish(copies).reason,'closed')
    const b=client.begin(src,{strategy:mode})
    assert.equal(b.finish([...copies,src[0]]).reason,'count')
    report[mode]={requests:c.requests,translatedReplay:q.status}
  }
  const invalid=client.begin([[],...src.slice(1)])
  assert.equal(invalid.finish(invalid.requests.map(k=>src[k])).answer,null)
  return report
}

function rng(seed) {
  let s=seed>>>0
  return ()=>{s^=s<<13;s^=s>>>17;s^=s<<5;return s>>>0}
}
function shuffle(a,rand) {
  a=a.slice()
  for(let i=a.length-1;i>0;i--) {
    const j=rand()%(i+1)
    ;[a[i],a[j]]=[a[j],a[i]]
  }
  return a
}
function data(files) {
  function pinned(path,key) {
    const bytes=readFileSync(path)
    assert.equal(sha(bytes),protocol.inputs[key])
    return bytes
  }
  const train=pinned(files[0],'train'),test=pinned(files[1],'test')
  const labels=files.length===3?pinned(files[2],'groups'):
    groupIndex(pinned(files[2],'originalTrain').toString(),pinned(files[3],'originalTest').toString())
  assert.equal(sha(labels),protocol.inputs.groups)
  let offset=1
  function parse(bytes,k,n) {
    const count=new Array(k).fill(0)
    const rows=bytes.toString().trim().split(/\r?\n/).map(line=>{
      const v=line.split(',').map(Number)
      const y=labels[offset++],g=labels[offset++]
      assert.equal(v.length,17)
      assert.equal(v[16],y)
      assert.ok(y<10 && g<k)
      count[g]++
      const s=[Array.from({length:8},(_,j)=>[v[2*j],100-v[2*j+1]])]
      return {s,y,g,r:measure(eye,s)}
    })
    assert.equal(rows.length,n)
    assert.ok(Math.min(...count)>=247 && Math.max(...count)<=250)
    return rows
  }
  const tr=parse(train,30,7494),te=parse(test,14,3498)
  assert.equal(offset,labels.length)
  return {tr,te,groupCodeOverlap:labels[0]}
}

// The first sample and the two blind redraws come from different author
// partitions. For each target digit, use disjoint source positions for
// both redraws, then assign without looking at the model decisions.
function pairings(tr,te) {
  const random=rng(protocol.partnerSeed)
  const pools=[],seen=new Set()
  const rotate=(rows,j)=>rows.map((_,i)=>rows[(i+j)%rows.length])
  for(let y=0;y<10;y++) {
    const targets=te.filter(r=>r.y===y)
    const ordered=a=>shuffle(a,random).sort((x,z)=>x.g-z.g)
    const train=ordered(tr.filter(r=>r.y===y))
    const test=ordered(targets)
    const half=Math.floor(train.length/2)
    assert.ok(half>=targets.length)
    pools.push(train)
    const shuffled=shuffle(targets,random)
    for(let i=0;i<targets.length;i++) {
      const pair=[train[i],train[i+half]]
      assert.notEqual(pair[0].g,pair[1].g)
      shuffled[i].blind=pair
      for(const r of pair) {
        assert.ok(!seen.has(r))
        seen.add(r)
      }
    }
    for(let g=0;g<14;g++) {
      const set=test.filter(r=>r.g===g)
      assert.ok(set.length>=23)
      const a=rotate(set,1),b=rotate(set,2)
      set.forEach((r,i)=>r.sameGroup=[a[i],b[i]])
    }
    const a=rotate(test,Math.floor(test.length/3)),b=rotate(test,Math.floor(2*test.length/3))
    test.forEach((r,i)=>{
      r.otherGroup=[a[i],b[i]]
      assert.equal(new Set([r.g,a[i].g,b[i].g]).size,3)
    })
  }
  assert.equal(seen.size,2*te.length)
  function alternatives(y) {
    const pool=pools[y],j=random()%pool.length
    return [pool[j],pool[(j+Math.floor(pool.length/2))%pool.length]]
  }
  for(const r of te) {
    const other=r.y===6 || r.y===9?15-r.y:(r.y+1)%10
    const pair=alternatives(other)
    r.shown=r.r.d!==null && r.r.d!==r.y?alternatives(r.r.d):r.blind
    r.oneWrong=[pair[0],r.blind[1]]
    r.twoWrong=pair
    r.repeatWrong=[pair[0],pair[0]]
    r.repeat=[r,r]
    const first=random()%4===0?r:r.blind[0]
    r.echo25=[first,random()%4===0?first:r.blind[1]]
  }
}

const scenarios=['blind','sameGroup','otherGroup','shown','oneWrong','twoWrong',
  'repeat','repeatWrong','echo25']
function evidence(rows,name) {
  const s={initialWrong:0,sameErrorNext:0,sameErrorBoth:0,initialUnknown:0,
    distinctRecords:0,distinctShapes:0,groupPairs:0}
  for(const a of rows) {
    const [b,c]=a[name]
    if(a.r.d===null) s.initialUnknown++
    else if(a.r.d!==a.y) {
      s.initialWrong++
      if(b.r.d===a.r.d) {
        s.sameErrorNext++
        if(c.r.d===a.r.d) s.sameErrorBoth++
      }
    }
    s.distinctRecords+=Number(new Set([a,b,c]).size===3)
    s.distinctShapes+=Number(new Set([a.r.key,b.r.key,c.r.key]).size===3)
    if(name==='echo25') s.groupPairs=null
    else s.groupPairs+=Number(b.g!==c.g)
  }
  return s
}
const fields=['extra','computed','wrongAmounts','wrongAdd','wrongSub','fullyCorroborated',
  'duplicates','conflicts','requested69','newCorrect','lostCorrect','wrong69','unknown69']
function receipts(items,name,mode,antiCopy) {
  const stats=Object.fromEntries(fields.map(k=>[k,0]))
  let checked=0
  for(let i=0;i<items.length;i+=4) {
    const four=items.slice(i,i+4),truth=four.map(r=>r.y),first=four.map(r=>r.r)
    const calls=schedule(first,mode)
    const n=[0,0,0,0]
    const redraws=calls.map(k=>four[k][name][n[k]++])
    const r=combine(first,mode,redraws.map(v=>v.r),antiCopy)
    const d=r.digits
    stats.extra+=calls.length
    stats.duplicates+=r.duplicates
    stats.conflicts+=r.conflicts
    for(let j=0;j<4;j++) if(truth[j]===6 || truth[j]===9) {
      stats.requested69+=n[j]
      if(d[j]===null) stats.unknown69++
      else if(d[j]!==truth[j]) stats.wrong69++
    }
    const initiallyCorrect=first.every((v,j)=>v.d===truth[j])
    const nowCorrect=d.every((v,j)=>v===truth[j])
    if(!initiallyCorrect && nowCorrect) stats.newCorrect++
    if(initiallyCorrect && !nowCorrect) stats.lostCorrect++
    let answer=null
    if(!d.includes(null)) {
      stats.computed++
      if(!nowCorrect) stats.wrongAmounts++
      if(r.singletons===0) stats.fullyCorroborated++
      answer=readout('add',d)
      if(answer!==oracle('add',truth)) stats.wrongAdd++
      if(readout('sub',d)!==oracle('sub',truth)) stats.wrongSub++
    }
    if(antiCopy && i%(4*173)===0) {
      const clientCase=client.begin(four.map(v=>v.s),{strategy:mode})
      assert.deepEqual(clientCase.requests,calls)
      const result=clientCase.finish(redraws.map(v=>v.s))
      assert.equal(result.answer,answer)
      assert.equal(result.authority,'DENY_ALL')
      assert.equal(result.external_actions,0)
      checked++
    }
  }
  return {values:Object.values(stats),checked}
}
function replay(files) {
  const {tr,te,groupCodeOverlap}=data(files)
  pairings(tr,te)
  const items=shuffle(te,rng(protocol.invoiceSeed)).slice(0,3496)
  const sixNine=items.filter(v=>v.y===6 || v.y===9).length
  const result={n:items.length/4,sixNine,groupCodeOverlap,fields,records:{},strategies:{},apiChecks:0}
  for(const name of scenarios) {
    result.records[name]=evidence(items,name)
    const row={}
    for(const mode of strategies) {
      const {values,checked}=receipts(items,name,mode,true)
      result.apiChecks+=checked
      row[mode]=values
    }
    if(['repeat','repeatWrong','echo25'].includes(name))
      for(const mode of ['loop','twice']) row[mode+'AllowCopy']=receipts(items,name,mode,false).values
    result.strategies[name]=row
  }
  const get=(mode,key)=>result.strategies.blind[mode][fields.indexOf(key)]
  assert.equal(get('single','computed'),223)
  assert.equal(get('single','wrongAmounts'),43)
  const c=get('loop','computed')
  result.loopRetained=c>=get('single','computed') &&
    ['wrongAmounts','wrongAdd','wrongSub'].every(k=>get('loop',k)<=protocol.maxError*c)
  return result
}
const args=process.argv.slice(2)
console.log(JSON.stringify(args.length?replay(args):synthetic(),null,2))
