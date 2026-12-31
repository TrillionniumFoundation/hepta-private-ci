'use strict'
// Post-hoc diagnostics. Explicitly consumes sealed labels. Never called from generation.
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto')
const old=require('./sail_front.cjs')
const {best}=require('./sail_long.cjs')
const {reach}=require('./sail_project.cjs')
const {edit}=require('./sail_event.cjs')
const stamp=s=>crypto.createHash('sha256').update(s).digest('hex')
const seal=x=>stamp(JSON.stringify(x)+'\n')
const pins={jelly:'00638dad93deede6304d206ba5527f8fa0a204aa56698cd5f08f9e58dbe90d23',
  l:'1c964a39f302bb6337da1913b433f326fbd9966e5b9927eae783221a14d241c1',
  grid:'be1c0d7088f5f6c2bdb5c1419590e2caff173b5f0f0f1a5b7101f500917fa65b'}
function position(sets,goal){
  // Ordered directions of every forward operation. Ignore final facing and redundant rotations.
  let d=0,path=[]
  for(const t of goal){
    if(t==='F')path.push(d)
    else d=(d+(t==='L'?3:1))%4
  }
  let states=new Set([0])
  for(const row of sets){
    const next=new Set()
    for(const z of states)for(const option of row){
      let k=z>>2,h=z%4,ok=true
      for(const t of option){
        if(t==='F'){
          if(path[k]!==h){ok=false;break}
          k++
        }else h=(h+(t==='L'?3:1))%4
      }
      if(ok)next.add(4*k+h)
    }
    states=next
  }
  return [...states].some(v=>(v>>2)===path.length)
}
function empty(){
  return {changes:0,correct:0,emitted:0,errors:0,position:0,pose:0,wins:0,losses:0,
    newWholePath:0,newWord:0,newMotion:0,novelCorrect:0,outsideCorrect:0,newMotionCorrect:0,
    extraOracleWords:0,extraOracleMotion:0,repairCost:0,oracleErrorDrop:0,linesRight:0}
}
const schemes=['full','noTarget','noCount','neither','strict','local']
function init(){
  return {n:0,wordsEmpty:0,oldExact:0,oldCost:0,anyOfNine:0,poolExact:0,poolMotion:0,poolError:0,
    methods:Object.fromEntries(schemes.map(z=>[z,empty()]))}
}
function run(blind,ref,prev,now){
  a.equal(stamp(JSON.stringify(blind)),prev.input)
  a.equal(now.input,prev.input);a.equal(ref.input,now.input)
  a.equal(seal(prev),pins[ref.source.name])
  const {cells,routes}=blind
  const starts=Object.keys(cells).flatMap(k=>[0,1,2,3].map(d=>[...k.split(',').map(Number),d]))
  const cache=new Map(),bands={short:init(),long:init()}
  for(const [i,r] of routes.entries()){
    const truth=ref.labels[i].map(v=>v.action),g=truth.join('')
    const val=x=>Number(g.length>0&&x),prior=prev.methods.legal[i].actions,b=prior.join('')
    const q=bands[g.length<8?'short':'long']
    const pres=Object.values(prev.methods).map(method=>method[i].actions)
    const all=pres.map(v=>v.join(''))
    const sets=r.text.map((s,j)=>{
      if(!cache.has(s))cache.set(s,new Set(starts.map(p=>old.direct(old.predict(cells,p,[s],'ground')[0]))))
      return new Set([...cache.get(s),...pres.map(v=>v[j])])
    })
    const before=best(sets,g),can=position(sets,g),dist=edit(b,g)
    q.n++;q.wordsEmpty+=Number(!g.length);q.oldExact+=val(b===g);q.oldCost+=dist
    q.anyOfNine+=val(all.includes(g));q.poolExact+=val(before===0);q.poolMotion+=val(can)
    q.poolError+=before
    for(const method of schemes){
      const rule=now.switches[i],strict=method==='strict',local=method==='local'
      const proposal=strict||local?rule==='strict'||(local&&rule==='local')?
        now.methods.full[i].actions:prior:now.methods[method][i].actions
      const answer=proposal.join(''),after=reach(cells,r.start,answer),correct=answer===g
      a(after&&proposal.length===truth.length)
      const last=ref.labels[i].at(-1).poses.at(-1)
      const t=q.methods[method],different=edit(answer,b),err=edit(answer,g)
      a(Math.abs(err-dist)<=different)
      if(strict||local){
        a(different<=2)
        const j=proposal.findIndex((s,k)=>s!==prior[k])
        if(j>=0){
          a(proposal.slice(j+1).every((s,u)=>s===prior[u+j+1]))
          if(strict&&proposal.slice(j+1).join('').length)
            a.deepEqual(reach(cells,r.start,prior.slice(0,j+1).join('')),
              reach(cells,r.start,proposal.slice(0,j+1).join('')))
        }
      }
      const isNovel=!all.includes(answer)
      const outside=isNovel&&best(sets,answer)>0
      const newMotion=outside&&!position(sets,answer)
      const enlarged=sets.map((choices,j)=>new Set([...choices,proposal[j]]))
      const extra=best(enlarged,g)
      a(extra<=before)
      t.changes+=Number(answer!==b)
      t.correct+=val(correct);t.emitted+=answer.length;t.errors+=err;t.repairCost+=different
      t.linesRight+=truth.filter((s,j)=>s===proposal[j]).length
      t.position+=Number(after[0]===last[0]&&after[1]===last[1])
      t.pose+=Number(after.join()===last.join())
      t.wins+=val(correct&&b!==g);t.losses+=val(!correct&&b===g)
      t.newWholePath+=Number(isNovel);t.newWord+=Number(outside);t.newMotion+=Number(newMotion)
      t.novelCorrect+=val(isNovel&&correct);t.outsideCorrect+=val(outside&&correct)
      t.newMotionCorrect+=val(newMotion&&correct)
      t.extraOracleWords+=val(extra===0&&before!==0)
      t.extraOracleMotion+=val(!can&&position(enlarged,g))
      t.oracleErrorDrop+=before-extra
    }
  }
  return {split:ref.source.name,input:now.input,previous:seal(prev),event:seal(now),bands}
}
module.exports={run}
if(require.main===module){
  const [blind,ref,prior,proposal,expected]=process.argv.slice(2)
  const raw=fs.readFileSync(proposal,'utf8')
  a.equal(stamp(raw),expected)
  console.log(JSON.stringify(run(...[blind,ref,prior].map(p=>JSON.parse(fs.readFileSync(p,'utf8'))),JSON.parse(raw))))
}
