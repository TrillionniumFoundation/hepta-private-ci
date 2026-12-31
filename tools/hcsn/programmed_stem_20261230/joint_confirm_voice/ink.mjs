// Evaluate the frozen eleven-way reader. The geometry bytes come through the actual page.
import fs from 'node:fs'
import vm from 'node:vm'
import {createHash} from 'node:crypto'

const html=fs.readFileSync('../joint_ink/checked.html','utf8')
const hash=b=>createHash('sha256').update(b).digest('hex')
if(hash(html)!=='99ab75f8ea712346cd929eda0005da1f5e6750d5f4f89e2e5e14ee20dd099856')
  throw Error('unexpected ink program')
const program=html.split('<script>')[1].split('const el=id=>')[0]
const head=vm.runInThisContext('(()=>{'+program+
   '\nreturn {edited,shorten,openReader,extra,fields}})()')
const {paths,both,physical}=JSON.parse(fs.readFileSync(0,'utf8'))
function checked(field){
  const raw=Buffer.from(field.data,'base64')
  if(hash(raw)!==field.pin)throw Error('field')
  return new Uint8Array(raw)
}
if(physical.data!==head.fields.pen.data||physical.pin!==head.fields.pen.pin)throw Error('physical input')
const w=new DataView(checked(head.extra).buffer)
const weights=Int16Array.from({length:4488},(_,i)=>w.getInt16(2*i,true))
const reader=head.openReader(checked(physical))
for(const length of both?[1,2/3]:[1]){
  const rows=new Float64Array(paths.length*12)
  let pos=0
  for(const group of paths){
    const image=head.shorten(group,length)
    const decision=head.edited(reader,weights,image)
    rows[pos++]=decision.digit
    for(const v of decision.scores)rows[pos++]=v
  }
  process.stdout.write(Buffer.from(rows.buffer))
}
