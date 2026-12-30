import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {openDigits,compareWeights} from './digits.mjs'
import {examples,alternate,variation} from './examples.mjs'

const model=await openDigits()
const sha=v=>createHash('sha256').update(v).digest('hex')
function check(ok) {if(!ok)throw new Error('digit check failed')}
function stats() {
  return {n:0,penCorrect:0,opticCorrect:0,right:0,wrong:0,unknown:0,
          byDigit:Array.from({length:10},()=>[0,0,0])}
}
function count(bin,answer,digit) {
  check(answer.authority==='DENY_ALL' && answer.external_actions===0)
  check(answer.status===(answer.digit===null?'unknown':'hypothesis'))
  if(answer.digit!==null) check(answer.pen===answer.digit && answer.optic===answer.digit)
  const j=answer.digit===digit?0:answer.digit===null?2:1
  bin.n++
  bin.penCorrect+=Number(answer.pen===digit)
  bin.opticCorrect+=Number(answer.optic===digit)
  bin.byDigit[digit][j]++
  bin[['right','wrong','unknown'][j]]++
}
function synthetic() {
  const dry=stats(),varied=stats(),reversed=stats()
  for(const set of [examples,alternate]) for(let digit=0;digit<10;digit++) {
    const s=set[digit],copy=JSON.stringify(s)
    const a=model.read(s)
    count(dry,a,digit)
    for(let j=0;j<12;j++) count(varied,model.read(variation(s,j)),digit)
    const rev=s.slice().reverse().map(p=>p.slice().reverse())
    const b=model.read(rev)
    check(b.optic===a.optic)
    count(reversed,b,digit)
    check(JSON.stringify(a)===JSON.stringify(model.read(s)) && JSON.stringify(s)===copy)
  }
  const invalid=[null,[],[[]],[[[8,8]]],[[[0,0],[1,0]]],[[[NaN,0],[0,10]]],
    [[[0,-Infinity],[0,10]]],[[['0',0],[2,3]]],Array(9).fill([[1,2],[2,3]]),
    [Array(4097).fill([1,2])],[[[1,2,3]]],[[[0,0],[10,1]]]]
  for(const v of invalid) check(model.read(v).status==='unknown')
  const shapes={
    cross:[[[0,0],[8,10]],[[8,0],[0,10]]],
    plus:[[[5,0],[5,10]],[[0,5],[10,5]]],
    triangle:[[[4,0],[0,10],[8,10],[4,0]]],
    square:[[[0,0],[10,0],[10,10],[0,10],[0,0]]],
    zigzag:[[[0,0],[6,2],[0,4],[6,6],[0,8]]]
  }
  const outOfScope={}
  for(const [name,shape] of Object.entries(shapes)) outOfScope[name]=model.read(shape).digit
  check(model.optic8(new Uint8Array(64)).digit===null)
  return {dry,varied,reversed,invalidRejected:invalid.length,outOfScope}
}
function replay() {
  // Only the pinned comparison arrays prepared by check.py are accepted.
  const input=readFileSync(0)
  let offset=0
  function take(n) {
    const x=input.subarray(offset,offset+n);offset+=n
    check(x.length===n)
    return x
  }
  const penW=take(810*192*8),penB=take(810*8),penY=take(810*2)
  const dev=take(20+1495*161),csv=take(264712)
  check(input.length===offset)
  check(sha(dev)==='ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6')
  check(sha(csv)==='6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8')
  function doubles(x) {return Float64Array.from({length:x.length/8},(_,i)=>x.readDoubleLE(i*8))}
  const weights=compareWeights(doubles(penW),doubles(penB),
                      Int16Array.from({length:810},(_,i)=>penY.readInt16LE(i*2)))
  const raw=[],optic=[],interactive=stats()
  let penHits=0,opticHits=0
  const opticalHitsByDigit=Array(10).fill(0)
  check(dev.readUInt32BE(8)===1495)
  for(let i=0;i<1495;i++) {
    const points=Array.from({length:8},(_,k)=>[0,1].map(j=>
      Math.round(50*(1+dev.readFloatLE(20+4*(40*i+5*k+j))))))
    const truth=dev[dev.length-1495+i]
    const p=model.pen8(points.map(([x,y])=>[x/50-1,y/50-1]))
    raw.push(p.digit)
    penHits+=Number(p.digit===truth)
    count(interactive,model.read([points.map(([x,y])=>[x,100-y])]),truth)
  }
  for(const line of csv.toString('ascii').trimEnd().split('\n')) {
    const row=line.split(',').map(Number)
    check(row.length===65)
    const label=model.optic8(row.slice(0,64)).digit
    optic.push(label)
    if(label===row[64]) {opticHits++;opticalHitsByDigit[label]++}
  }
  const penHash=sha(Uint8Array.from(raw)),opticHash=sha(Uint8Array.from(optic))
  check(penHash==='8db72ae879ec0806f86d8e60d17ef4f2d140403925c5ad477f817f461aee2aa4')
  check(opticHash==='6054ebd720f49e84786bb270e27d803a2287fd4d1331f866175ea41d20a3113f')
  check(penHits===1284 && opticHits===1217)
  return {weights,pen:{n:raw.length,correct:penHits,predictionSHA256:penHash},
          optic:{n:optic.length,correct:opticHits,opticalHitsByDigit,predictionSHA256:opticHash},
          interactive}
}
console.log(JSON.stringify(process.argv.includes('--replay')?replay():synthetic(),null,2))
