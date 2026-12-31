// Verify the page data without loading any external document.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import vm from 'node:vm'
const html=readFileSync('paper.html','utf8')
const json=JSON.parse(html.match(/const fields=(\{.*\})\n/)[1])
const hash=b=>createHash('sha256').update(b).digest('hex')
function check(v){if(!v)throw Error('invariant')}
function bytes(k){
  const u=Buffer.from(json[k].data,'base64')
  check(hash(u)===json[k].pin)
  return new Uint8Array(u)
}
const source=readFileSync('reader.js','utf8')
check(html.includes(source))
const {openReader,forecast}=vm.runInNewContext(source+'\n;({openReader,forecast})',{})
const pen=bytes('pen'),seq=bytes('sequence'),r=openReader(pen)
const digest=a=>hash(new Uint8Array(Int32Array.from(a).buffer))
const keys=[digest(r.bank.flatMap(v=>Array.from(v.full))),digest(r.bank.flatMap(v=>Array.from(v.raw))),
            digest(r.bank.map(v=>v.id)),digest(r.c.bias)]
const controls=[]
for(const gp of [false,true]){
  let exact=0,detected=0,unchanged=0,reverted=0
  const pos=37*4+(gp?31:14),u=seq.slice()
  u[pos>>3]^=1<<(pos%8)
  for(let x=0;x<10;x++){
    const a=forecast(seq,x,gp)
    let y=x,t=0
    for(let i=0;i<5;i++){
      check(a.days[i]===y)
      t+=y;y=gp?y*2:y+2
    }
    check(t===a.total);exact++
    try{
      const damaged=forecast(u,x,gp)
      if(damaged.total===t)unchanged++
    }catch{detected++}
  }
  u[pos>>3]^=1<<(pos%8)
  check(hash(u)===json.sequence.pin)
  for(let x=0;x<10;x++)if(forecast(u,x,gp).total===forecast(seq,x,gp).total)reverted++
  controls.push({gp,exact,detected,unchanged,reverted})
}
let rejected=0
for(const x of [-1,10,3.5,NaN,'5']){
  try{forecast(seq,x,false)}catch{rejected++}
}
check(rejected===5)
console.log(JSON.stringify({keys,controls,rejected},null,1))
