'use strict'
// Numerical readback only. Host-generated predicate bits are inputs, not independently inferred labels.
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto')
const {hia}=require('./compose_cell.cjs')
const {controller,manual}=require('./sail_event.cjs')
const W=controller(),stamp=s=>crypto.createHash('sha256').update(s).digest('hex')
const I=Array.from({length:16},(_,i)=>i)
function check(){
  const h=hia()
  W.forEach((row,e)=>{
    a.deepEqual(row,I.map(s=>manual(s,e)))
    a.deepEqual(h.compose(I,row),row)
  })
  // A second specification enumerates hits in the entire prefix. No table transitions.
  let cases=0,stop=0,reject=0,active=0
  for(let n=1;n<=4;n++)for(let u=0;u<8**n;u++){
    const events=Array.from({length:n},(_,j)=>Math.floor(u/8**(n-1-j))%8)
    let map=I
    for(const e of events)map=h.compose(map,W[e])
    for(let q=2;q<=13;q++){
      const k=1+(q-2)%4,side=Math.floor((q-2)/4)
      const blocked=events.findIndex(e=>!(e&1))
      const hits=events.map((e,i)=>e>=6?i:-1).filter(i=>i>=0)
      const target=hits[k-1]??Infinity
      let want
      if(target<n&&(blocked<0||target<=blocked)){
        want=target===n-1?[0,14,15][side]:0
        stop++
      }else if(blocked>=0){
        want=1;reject++
      }else{
        want=q-hits.length;active++
      }
      a.equal(map[q],want)
      cases++
    }
  }
  // Event 7 marks an open qualifying site. Event 5 is open but does not satisfy the landmark.
  // At the third site, the left turn has already started. The greedy first-hit ablation turns early.
  const trial=(W,start,row)=>{
    let s=start,actions=''
    for(const e of row){
      s=W[e][s]
      if(s===1)return null
      if(s===0||s>13)return actions+(s===14?'L':s===15?'R':'')
      actions+='F'
    }
    return 'incomplete'
  }
  const trace=[1,7,6]
  const examples={secondLeft:trial(W,7,trace),noCount:trial(controller('noCount'),7,trace),
    missing:trial(W,7,[1,5,6]),spurious:trial(W,6,[1,7,6]),
    inaccessible:trial(W,2,[3,2]),turnAtWall:trial(W,10,[6])}
  a.deepEqual(examples,{secondLeft:'FFL',noCount:'FL',missing:null,spurious:'FL',
    inaccessible:null,turnAtWall:'R'})
  return {cases,stop,reject,active,examples,subset:h.report()}
}
function run(blind,pred){
  const h=hia(),rows=[]
  let actions=0,macros=0,counter=0
  const kinds={event:0,legacy:0,skip:0}
  const seen=new Set(),events=Array(8).fill(0)
  a.equal(stamp(JSON.stringify(blind)),pred.input)
  a.equal(blind.routes.length,pred.methods.full.length)
  for(const [i,{start,text}] of blind.routes.entries()){
    const plan=pred.methods.full[i]
    const output=text.map(()=>'')
    let [x,y,d]=start
    for(const {line,kind,log} of plan.notes){
      a(Object.hasOwn(kinds,kind)&&line>=0&&line<text.length)
      kinds[kind]++
      for(const [s,ev] of log){
        macros++
        a(s>=2&&s<=13&&ev.length)
        counter+=Number((s-2)%4>0)
        let map=I
        for(const [j,e] of ev.entries()){
          const next=blind.cells[x+','+y].edges[d]
          a.equal(e&1,Number(!!next))
          events[e]++
          const old=map[s]
          seen.add(16*e+old)
          map=h.compose(map,W[e])
          const q=map[s]
          a.equal(q,manual(old,e))
          if(q===1)throw Error('failed primitive in selected plan')
          if(q===0||q>=14){
            a.equal(j,ev.length-1)
            if(q>=14){
              d=(d+(q===14?3:1))%4
              output[line]+=q===14?'L':'R'
            }
          }else{
            a(j<ev.length-1&&next)
            x=next.next[0];y=next.next[1]
            output[line]+='F'
          }
        }
      }
    }
    a.deepEqual(output,plan.actions)
    actions+=output.join('').length
    rows.push([output,[x,y,d]])
  }
  return {input:pred.input,prediction:stamp(JSON.stringify(pred)+'\n'),routes:rows.length,
    macros,counter,kinds,actions,events,activeCells:seen.size,replay:stamp(JSON.stringify(rows)),subset:h.report()}
}
module.exports={run,check}
if(require.main===module){
  if(process.argv.length===2)console.log(JSON.stringify(check()))
  else{
    const [source,path,expected]=process.argv.slice(2)
    const raw=fs.readFileSync(path,'utf8')
    a.equal(stamp(raw),expected)
    console.log(JSON.stringify(run(JSON.parse(fs.readFileSync(source,'utf8')),JSON.parse(raw))))
  }
}
