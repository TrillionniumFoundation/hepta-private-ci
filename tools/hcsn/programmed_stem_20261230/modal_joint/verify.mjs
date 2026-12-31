import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {openDigits} from '../modal_digits/digits.mjs'
import {examples,alternate,variation} from '../modal_digits/examples.mjs'
import {openJoint} from './joint.mjs'

function check(x) {if(!x) throw new Error('joint check failed')}
function lock() {
  const read=name=>readFileSync(new URL(name,import.meta.url))
  const protocol=JSON.parse(read('PROTOCOL.json'))
  for(const [path,digest] of Object.entries(protocol.sha256))
    check(createHash('sha256').update(read(path)).digest('hex')===digest)
  return protocol
}
const protocol=lock()
const joint=await openJoint(),base=await openDigits()
const totals=()=>({correct:0,wrong:0,unknown:0})
const byDigit=()=>({...totals(),digits:Array.from({length:10},()=>[0,0,0])})
const identity=(o,key='digit')=>{
  check(o.authority==='DENY_ALL' && o.external_actions===0)
  check(o.status===(o[key]===null?'unknown':'hypothesis'))
  return o[key]
}
function tally(bin,truth,guess) {
  const k=guess===null?2:guess===truth?0:1
  if(bin.digits) bin.digits[truth][k]++
  bin[['correct','wrong','unknown'][k]]++
}
const rotate=s=>s.map(p=>p.map(([x,y])=>[-x,-y]))
function place(paths,x) {
  const l=Math.min(...paths.flat().map(p=>p[0]))
  return paths.map(s=>s.map(([u,v])=>[u+x-l,v]))
}
function combine(a,b,gap) {
  const r=Math.max(...a.flat().map(p=>p[0]))
  b=place(b,r+gap)
  // Start with the right digit. Keep the internal stroke order of each digit.
  return [b[0],a[0],...b.slice(1),...a.slice(1)]
}
function synthetic() {
  const baseline=byDigit(),upright=byDigit(),corrected=byDigit(),uncorrected=byDigit()
  let refusedOrientation=0
  for(const examplesOf of [examples,alternate]) for(const [d,shape] of examplesOf.entries())
    for(let i=0;i<12;i++) {
      const s=variation(shape,i),copy=JSON.stringify(s),rotated=rotate(s)
      const a=identity(joint.read(s)),b=identity(joint.read(rotated,{orientation:'inverted'}))
      check(a===b)
      check(identity(joint.read(rotated,{orientation:'unknown'}))===null)
      refusedOrientation++
      tally(baseline,d,identity(base.read(s)))
      tally(upright,d,a)
      tally(corrected,d,b)
      tally(uncorrected,d,identity(joint.read(rotated)))
      check(JSON.stringify(s)===copy)
    }
  const pairs=totals(),correctedPairs=totals(),touching=totals(),uncheckedCount=totals()
  for(const left of [examples,alternate]) for(const right of [examples,alternate])
    for(let a=0;a<10;a++) for(let b=0;b<10;b++) {
      const s=combine(left[a],right[b],30),t=combine(left[a],right[b],0)
      const truth=''+a+b
      const direct=identity(joint.line(s,{expectedCount:2}),'text')
      const fixed=identity(joint.line(rotate(s),{orientation:'inverted',expectedCount:2}),'text')
      check(direct===fixed)
      tally(pairs,truth,direct)
      tally(correctedPairs,truth,fixed)
      tally(touching,truth,identity(joint.line(t,{expectedCount:2}),'text'))
      tally(uncheckedCount,truth,identity(joint.line(t),'text'))
    }
  check(touching.unknown===400)
  const s=combine(examples[0],examples[7],30)
  const leadingZero=identity(joint.line(s,{expectedCount:2}),'text')
  check(leadingZero==='07')
  const invalid=[
    joint.read(null),joint.read([[]]),joint.read([[[NaN,0],[0,5]]]),
    joint.read([[[0,0],[0,Infinity]]]),joint.read(Array(9).fill([[0,0],[1,2]])),
    joint.read([Array(4097).fill([1,1])]),joint.read(examples[7],{orientation:'sideways'}),
    joint.read(examples[7],{image:[0]}),joint.read(examples[7],{image:new Uint8Array(64)}),
    joint.read(examples[7],{requireImage:true})
  ]
  const rejected=[
    joint.line(s,{expectedCount:1}),joint.line(s,{images:[null,null]}),
    joint.line(s,{requireImage:true}),joint.line(s,{orientation:'unknown'}),
    joint.line(s,{images:[]}),joint.line(Array.from({length:9},(_,i)=>place(examples[7],120*i)).flat())
  ]
  for(const v of invalid) check(identity(v)===null)
  for(const v of rejected) check(identity(v,'text')===null)
  return {baseline,upright,corrected,uncorrected,refusedOrientation,pairs,correctedPairs,
    touching,uncheckedCount,leadingZero,invalidSingle:invalid.length,invalidLine:rejected.length}
}

// Development alternatives. Keep a raw agreement unless the loop contradicts it.
function alternative(q,r,mode) {
  if(q.digit!==null || r.loop===undefined) return r.digit
  const options=[]
  for(const d of [6,9]) {
    if(q.pen!==d && q.optic!==d) continue
    const alt=15-d
    if(mode==='broad') {
      if((r.loop===d && (r.turnedPen===alt || r.turnedOptic===alt)) ||
         (r.loop===null && r.turnedDigit===alt)) options.push(d)
    } else if(mode==='temporal') {
      if(r.loop===d && r.turnedPen===alt && (q.pen===d || r.turnedDigit===alt))
        options.push(d)
    } else if(mode==='noLoop') {
      if(r.turnedDigit===alt) options.push(d)
    }
  }
  return options.length===1?options[0]:null
}

function replay() {
  const data=readFileSync(0)
  check(data.length===7494*17+1797*65)
  function pen(begin,n) {
    const baseline=byDigit(),strict=byDigit(),broad=byDigit(),temporal=byDigit(),noLoop=byDigit()
    const additions=totals(),drops=totals(),rows=[]
    for(let i=begin;i<begin+n;i++) {
      const y=data[i*17+16]
      const s=[Array.from({length:8},(_,k)=>[data[i*17+2*k],100-data[i*17+2*k+1]])]
      const q=base.read(s),r=joint.read(s)
      tally(baseline,y,identity(q))
      tally(strict,y,identity(r))
      if(q.digit===null && r.digit!==null) tally(additions,y,r.digit)
      if(r.digit===null && q.digit!==null) tally(drops,y,q.digit)
      if(q.digit!==null && r.digit!==null) check(q.digit===r.digit)
      tally(broad,y,alternative(q,r,'broad'))
      tally(temporal,y,alternative(q,r,'temporal'))
      tally(noLoop,y,alternative(q,r,'noLoop'))
      rows.push({s,y,d:r.digit})
    }
    return {rows,counts:{baseline,strict,broad,temporal,noLoop,additions,drops}}
  }
  const dev=pen(0,1495).counts,fit=pen(1495,5999)
  check(dev.baseline.correct===1032 && dev.strict.correct===1072 && dev.strict.wrong===40)
  const images=[]
  for(let i=0;i<1797;i++) {
    const start=7494*17+i*65
    const image=data.subarray(start,start+64),y=data[start+64]
    const v=base.optic8(image)
    images.push({image,y,d:v.score>=.55 && v.margin>=.002?v.digit:null})
  }
  // The image can only veto. Check this product rule end to end for each
  // image, then evaluate all pairs from the two different source datasets.
  const fused=(a,b)=>a.d!==null && a.d===b.d?a.d:null
  let checked=0
  for(const [i,b] of images.entries()) {
    const a=fit.rows[(i*17)%fit.rows.length]
    check(identity(joint.read(a.s,{image:b.image,requireImage:true}))===fused(a,b))
    checked++
  }
  const agree=totals(),agreeSix=totals(),agreeNine=totals()
  const conflict=()=>({rejected:0,penTruth:0,imageTruth:0,neither:0})
  const different=conflict(),sixVsNine=conflict(),nineVsSix=conflict()
  function mismatch(cell,a,b,d) {
    cell[d===null?'rejected':d===a.y?'penTruth':d===b.y?'imageTruth':'neither']++
  }
  for(const a of fit.rows) for(const b of images) {
    const d=fused(a,b)
    if(a.y===b.y) {
      tally(agree,a.y,d)
      if(a.y===6) tally(agreeSix,6,d)
      if(a.y===9) tally(agreeNine,9,d)
    } else {
      mismatch(different,a,b,d)
      if(a.y===6 && b.y===9) mismatch(sixVsNine,a,b,d)
      if(a.y===9 && b.y===6) mismatch(nineVsSix,a,b,d)
    }
  }
  const {baseline,strict,additions}=fit.counts
  const gate=protocol.retainIf
  const retained=strict.correct-baseline.correct>=gate.minimumGain &&
    additions.wrong<=gate.maxWrongFraction*(additions.correct+additions.wrong) &&
    [6,9].every(d=>strict.digits[d][0]>baseline.digits[d][0])
  return {dev,oldFit:fit.counts,retained,paired:{checked,products:fit.rows.length*images.length,
    agree,agreeSix,agreeNine,different,sixVsNine,nineVsSix}}
}
console.log(JSON.stringify(process.argv.includes('--replay')?replay():synthetic(),null,2))
