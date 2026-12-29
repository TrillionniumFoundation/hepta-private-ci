// Independent reader for the HWQ1 predictor profile. Consumes an HRQ1 with an external pin.
// The only other inputs are the state vectors, sent in the same order as the native experiment.
import {strict as assert} from 'node:assert'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {restore} from '../rate_table/read_rates.mjs'

const M = 1n<<48n
const sum = v => v.reduce((a,b)=>a+b,0n)
function nearest(x,d=M){
  if (x<0n) return -nearest(-x,d)
  const q=x/d, r=x%d
  return 2n*r>d || (2n*r===d && (q&1n)) ? q+1n : q
}
const id=b=>createHash('sha256').update(b).digest('hex')
function weights(b){
  assert.equal(b.subarray(0,4).toString('hex'),'48575131')
  assert.equal(b[4],11)
  assert.equal(b[5],150)
  const u=BigInt(b.readUIntBE(6,6))
  assert.ok(u>0n && u<M)
  let cursor=12
  const residual=[]
  let groups=0
  while(residual.length<150){
    const n=b.readUInt8(cursor++)+1
    const width=b.readUInt8(cursor++)
    const end=cursor+Math.ceil(width*n/8)
    assert.ok(end<=b.length && n+residual.length<=150)
    let bit=(end*8-width*n)
    for(let j=cursor*8;j<bit;j++)assert.equal((b[j>>3]>>(7-j%8))&1,0)
    for(let j=0;j<n;j++){
      let x=0n
      for(let k=0;k<width;k++,bit++)
        x=2n*x+BigInt((b[bit>>3]>>(7-bit%8))&1)
      residual.push(x%2n ? -(x+1n)/2n : x/2n)
    }
    assert.equal(bit,8*end)
    groups++
    cursor=end
  }
  assert.equal(cursor,b.length)
  let pow=M
  const right=[], offset=[], x=nearest(u*u)
  // Polynomial coefficients of the four-lag filter, built in descending order.
  let terms=[M]
  for(let j=0;j<75;j++){
    const p=nearest(pow*x)
    const factor=nearest(u*(M+pow),M+p)
    right.push(nearest((right.at(-1)??0n)*factor)+residual[j])
    if(j<4){
      terms.push(0n)
      for(let k=j+1;k>0;k--)terms[k]-=nearest(p*terms[k-1])
    }
    pow=p
  }
  for(let j=0;j<75;j++){
    let prev=0n
    for(let lag=1;lag<=4 && lag<=j;lag++)prev+=terms[lag]*offset[j-lag]
    offset.push(residual[75+j]-nearest(prev))
  }
  const left=right.map((r,i)=>r+offset[i]).reverse()
  const all=left.concat([M-sum(left)-sum(right)],right)
  assert.ok(all.every(x=>x>0n && x<M))
  assert.equal(sum(all),M)
  return {table:all,groups}
}
function as128(v){
  assert.equal(v,BigInt.asIntN(128,v))
  return Buffer.from(BigInt.asUintN(128,v).toString(16).padStart(32,'0'),'hex')
}
const [pin] = process.argv.slice(2)
assert.match(pin,/^[0-9a-f]{64}$/)
const raw=readFileSync(0)
const hrq=raw.subarray(0,896)
const rates=restore(hrq,pin)
const state=raw.subarray(-183*151*16)
const compressed=raw.subarray(896,-state.length)
const {table,groups}=weights(compressed)
const expanded=Buffer.from(table.map(x=>x.toString(16).padStart(12,'0')).join(''),'hex')
assert.equal(id(expanded),hrq.subarray(70,102).toString('hex'))
assert.equal(rates.length,256*16)
assert.ok(rates.subarray(151*16).every(c=>c===0))
const results=[]
let ties=0
for(let i=0,off=0;i<183;i++){
  let s=0n
  for(const w of table){
    const h=state.readBigInt64BE(off), l=state.readBigUInt64BE(off+8)
    const x=(h<<64n)+l
    assert.ok(x>=-(1n<<64n) && x<=(1n<<64n))
    s+=w*x
    off+=16
  }
  const y=nearest(s)
  if((s<0n?-s:s)%M===M/2n){assert.equal(y%2n,0n);ties++}
  results.push(as128(s),as128(y))
}
const bytes=Buffer.concat(results)
const packet=Buffer.concat([hrq,expanded,state,bytes])
console.log(JSON.stringify({pin,weights:id(expanded),hrq:id(hrq),rates:id(rates),encoded:id(compressed),
  groups,received:compressed.length,expanded:expanded.length,rows:183,ties,states:id(state),output:id(bytes),
  output_bytes:bytes.length,packet:id(packet),packet_bytes:packet.length}))
