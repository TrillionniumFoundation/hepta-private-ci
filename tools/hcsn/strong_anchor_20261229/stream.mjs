// A block resets gate probabilities only. Each expert keeps its own prefix history.
function replay(entry, native, api) {
  const {need,cell2,score2}=api
  const {spans,f}=entry
  need(native.language===f.language && native.group===f.group && spans.length===16,'identity')
  const rows=[]
  let issued=0, mixtureUpdates=0, consumed=0
  let worstClosedForm=0, worstNative=0, worstExcess=[-Infinity,-Infinity], gates=[0,0,0]
  function mixture(loss,alternate,k) {
    let main=15/16, optional=1/16, total=0, anchor=0, aux=0
    for(let i=0;i<64;i++){
      const u=Math.exp(-loss[i]), v=Math.exp(-alternate[i])
      const a=main*u, b=optional*v
      const p=a+b
      total-=Math.log(p)
      main=a/p
      optional=b/p
      anchor+=loss[i]
      aux+=alternate[i]
      mixtureUpdates++
    }
    const low=Math.min(anchor,aux)
    const closed=low-Math.log((15*Math.exp(low-anchor)+Math.exp(low-aux))/16)
    worstClosedForm=Math.max(worstClosedForm,Math.abs(closed-total))
    worstExcess[k]=Math.max(worstExcess[k],total-anchor)
    return total/64
  }
  const avg=v=>v.reduce((s,x)=>s+x,0)/v.length
  const histories=[]
  for(let j=0;j<16;j++){
    const b=spans[j].slice(64)
    const triple=[]
    need(b.length===321,'body')
    for(const prefix of [spans[j].slice(0,64),spans[(j+15)%16].slice(0,64),[]]){
      const c=cell2(),d=[],x=[]
      for(const y of prefix){c.consume(y);consumed++}
      for(let i=0;i<320;i++){
        c.consume(b[i])
        consumed++
        const rec=c.issue()
        issued++
        const losses=score2(rec,b[i+1])
        d.push(losses[18])
        x.push(losses[16])
      }
      triple.push({d,x})
    }
    histories.push(triple)
  }
  for(const lag of [0,32,128,256]){
    const checks=[[],[],[]]
    for(const triple of histories){
      for(let t=0;t<3;t++){
        const take=v=>v.slice(lag,lag+64)
        const {d,x}=triple[t], n=triple[2].d
        const a=take(d), b=take(x), absent=take(n)
        const fn=mixture(b,a,0), un=mixture(a,absent,1)
        let prior=0
        for(let i=Math.max(0,lag-64);i<lag;i++)prior+=n[i]-d[i]
        if(prior<0)gates[t]++
        const dn=avg(a), xn=avg(b)
        const g=prior<0?avg(absent):dn
        worstNative=Math.max(worstNative,Math.abs(dn-native.q52_windows[rows.length][3]))
        checks[t].push(xn)
        rows.push([xn,fn,un,g])
      }
    }
    for(let t=0;t<3;t++)worstNative=Math.max(worstNative,Math.abs(avg(checks[t])-native.means[lag][t][16]))
  }
  need(worstClosedForm<1e-10 && worstNative<1e-10 && worstExcess.every(w=>w<=Math.log(16/15)+1e-10),'closed form, native or bound')
  return {language:f.language,group:f.group,rows,issued,mixtureUpdates,consumed,worstClosedForm,worstNative,worstExcess,gates}
}
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import * as api from '../byte_role_20261229/core.mjs'
const hash=b=>createHash('sha256').update(b).digest('hex')
const R='research/hcsn_byte_'
const read=k=>JSON.parse(readFileSync(k,'utf8'))
const zip=readFileSync(process.argv[2])
const locked=['scene','universal'].map(k=>read(R+k+'_20261229/LOCK.json'))
const lock=readFileSync(R+'role_20261229/LOCK.json')
api.need(hash(lock)==='eb6498e7d823c4848d66fb5d3520b5c4013581eeb60cd54cfaf50daad91e6cd6','lock')
api.need(hash(readFileSync('tools/hcsn/byte_role_20261229/core.mjs'))==='3cd149dc9a28df4b7632d54fe8b374365bada05df5094d37f50784038d03b543','core')
const entries=api.selectFresh(zip,api.extractLocked(zip,locked,hash),JSON.parse(lock.toString('utf8')),hash)
const native=R+'role_native_20261229/'
const sums=readFileSync(native+'SHA256SUMS')
api.need(hash(sums)==='10c5daedf80a9a7c2464f4cf9d6a179ec5d6aadffcf05d232972207dbca6fdee','native manifest')
for(let i=0;i<entries.length;i++){
  const p=native+String(i).padStart(2,'0')+'.json'
  const raw=readFileSync(p)
  api.need(sums.toString('utf8').split('\n').includes(hash(raw)+'  '+p),'native input')
  const row=replay(entries[i],JSON.parse(raw.toString('utf8')),api)
  process.stdout.write(JSON.stringify(row)+'\n')
}
