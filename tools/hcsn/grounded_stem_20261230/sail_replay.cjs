'use strict'
// Independent V8 replay of proposed semantic controls via the HIA integer subset.
// Actual VM evidence uses sail_hia.py and must have the same 'replay' digest.
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto')
const {hia,parallel}=require('./compose_cell.cjs')
const W=require('./sail_weights.json').weights
const sha=s=>crypto.createHash('sha256').update(s).digest('hex')
function replay(blind,pred){
  const op=hia(),rows=[]
  let symbols=0,lines=0,actions=0
  a.equal(pred.input,sha(JSON.stringify(blind)))
  a.equal(blind.routes.length,pred.methods.legal.length)
  for(const [i,r] of blind.routes.entries()){
    let [x,y,d]=r.start
    const plan=pred.methods.legal[i],word=plan.commands.flat()
    const states=parallel(W,[7,...word],op.compose).map(row=>row[d])
    let current=''
    const decoded=[]
    for(const [j,t] of word.entries()){
      const k=1+(states[j]>>2)
      a.equal(states[j]%4,d)
      if(t===7){decoded.push(current);current=''}
      const extra=t<3?'FLR'[t].repeat(k):t===6?'LL':''
      for(const v of extra){
        if(v==='F')[x,y]=blind.cells[x+','+y].edges[d].next
        else d=(d+(v==='L'?3:1))%4
      }
      current+=extra
      a.equal(states[j+1],d+(t>=3&&t<=5?4*(t-2):0))
      actions+=extra.length
    }
    a.deepEqual(decoded,plan.actions)
    a.equal(decoded.length,r.text.length)
    a.equal(current,'')
    rows.push([decoded,[x,y,d]])
    symbols+=word.length
    lines+=decoded.length
  }
  return {input:pred.input,prediction:sha(JSON.stringify(pred)+'\n'),replay:sha(JSON.stringify(rows)),
          routes:rows.length,symbols,lines,actions,hiaSubset:op.report()}
}
module.exports={replay}
if(require.main===module){
  const [source,path,expected]=process.argv.slice(2)
  const data=fs.readFileSync(path,'utf8')
  a.equal(sha(data),expected)
  console.log(JSON.stringify(replay(JSON.parse(fs.readFileSync(source,'utf8')),JSON.parse(data))))
}
