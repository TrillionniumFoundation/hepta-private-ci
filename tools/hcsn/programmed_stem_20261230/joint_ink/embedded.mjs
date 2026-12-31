// Independent consumer of the already assembled HTML, not of the training interpreter.
import fs from 'node:fs'
import vm from 'node:vm'
import {createHash} from 'node:crypto'

const html=fs.readFileSync('ink.html','utf8')
const program=html.split('<script>')[1].split('const el=id=>')[0]
const {edited,shorten,reader,weights}=vm.runInThisContext('((loadBytes,readWeights)=>{'+program+
'\nreturn {edited,shorten,reader:openReader(loadBytes(fields.pen)),weights:readWeights(loadBytes(extra))}})',{})(loadBytes,readWeights)
function loadBytes(rec) {
  const v=Buffer.from(rec.data,'base64')
  if(createHash('sha256').update(v).digest('hex')!==rec.pin)throw Error('field')
  return new Uint8Array(v)
}
function readWeights(v){
  const view=new DataView(v.buffer)
  return Int16Array.from({length:4488},(_,i)=>view.getInt16(2*i,true))
}
const paths=JSON.parse(fs.readFileSync(0,'utf8'))
for(const fraction of [1,2/3]){
  const out=new Float64Array(paths.length*12)
  let n=0
  for(const p of paths){
    const r=edited(reader,weights,shorten(p,fraction))
    out[n++]=r.digit
    for(const x of r.scores)out[n++]=x
  }
  process.stdout.write(Buffer.from(out.buffer))
}
