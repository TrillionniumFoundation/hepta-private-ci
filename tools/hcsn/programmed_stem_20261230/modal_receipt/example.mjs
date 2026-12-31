// Optional offline export. A detached copy cannot be recalled by a live session.
import {mkdirSync,writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {openReceipt} from './receipt.mjs'
import {examples} from '../modal_digits/examples.mjs'

const destination=process.argv[2]
if(!destination) throw Error('supply an unused local directory')
const pair=(a,b)=>[...examples[a],...examples[b].map(s=>s.map(([x,y])=>[x+135,y]))]
const reader=await openReceipt(),q=reader.create()
q.putRow(0,pair(3,8),0)
q.putRow(1,pair(6,7),1)
const lease=q.lease(),p=lease.exportCopy()
if(!lease.checkCopy(p) || p.state.answer!=='0.38+0.67=1.05') throw Error('unexpected result')
mkdirSync(destination,{mode:0o700})
const write=(name,bytes)=>writeFileSync(join(destination,name),bytes,{flag:'wx',mode:0o600})
write('subtotal.wav',p.wav)
write('poster.svg',p.poster)
const frames=p.frames.map(({svg,...data},i)=>{
  const file='frame-'+String(i).padStart(2,'0')+'.svg'
  write(file,svg)
  return {...data,file}
})
write('timeline.json',JSON.stringify({
  state:p.state,rate:p.sampleRate,length:p.length,cues:p.cues,frames
},null,2)+'\n')
