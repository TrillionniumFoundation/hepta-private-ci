'use strict'
const {variants,build,emit}=require('./sheet_panel.cjs'),{edits,W,select}=require('./sheet_types.cjs')
const {arithmetic,sha}=require('./sheet_drive.cjs')
const fs=require('node:fs'),P=require('node:path'),J=JSON.stringify
function additions(model,stem,controls=true){
 const {bank,projection}=edits(model),z=variants(),se={...stem,...bank}
 let spec={}
 function add(name,m,memory='hcsn',column=memory,part='all'){
   spec[name]=[m,memory,column,255,255,()=> (t,p,g,r,c)=>select(t,p,g,r,c,part)]
 }
 add('typed',se)
 if(controls){
  add('typed_row',se,'hcsn','hcsn','row');add('typed_col',se,'hcsn','hcsn','col')
  add('typed_prev',se,'previous');add('typed_static',se,'static')
  add('typed_linear',{...z.spec.linear[0],...arithmetic(model)},'linear')
 }
 return {spec,projection}
}
function examine(train,dst){
 const parse=(n,h)=>{
  let b=fs.readFileSync(P.join(train,n+'.jsonl'))
  if(sha(b)!==h)throw Error('TRAIN only')
  return b.toString().trimEnd().split('\n').map(s=>JSON.parse(s))
 }
 const obs=parse('input','79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2')
 const key=parse('key','ff4c5d32025e337c4d5e4b34b4594082a73eed8a7038f807a8c14acdd0844c28')
 const g6=variants().spec.g6,{spec,projection}=additions(W,g6[0])
 spec.g6=g6
 let scores={},out={}
 for(let k in spec){scores[k]={full:0,right:0,first:0,row:0,col:0,gain:0,loss:0,wholeGain:0,wholeLoss:0};out[k]=[]}
 let s1=x=>[...new Set(x.map(v=>v[0]))].sort((a,b)=>a-b),s2=x=>s1(x.map(v=>[v[1],v[0]]))
 for(let [i,[t,q]]of obs.entries()){
  let f=build(t,spec),x=q.map(z=>f(z))
  let old=x.map((v,j)=>J(v.g6)===J(key[i][j])),base=old.every(Boolean)
  for(let k in spec){
    let v=scores[k],all=true
    out[k].push(J(x.map(z=>z[k])))
    for(let [j,a]of x.entries()){
     let y=key[i][j],z=a[k],hit=J(z)===J(y)
     if(!hit)all=false
     v.right+=hit;v.first+=!j&&hit;v.col+=J(s2(z))===J(s2(y));v.row+=J(s1(z))===J(s1(y))
     v.gain+=hit&&!old[j];v.loss+=old[j]&&!hit
    }
    v.full+=all;v.wholeGain+=all&&!base;v.wholeLoss+=base&&!all
  }
 }
 fs.mkdirSync(dst,{mode:0o700})
 const put=(n,s)=>fs.writeFileSync(P.join(dst,n),s,{flag:'wx',mode:0o600})
 for(let k in spec){let s=out[k].join('\n')+'\n';put(k+'.jsonl',s);scores[k].hash=sha(s)}
 if(scores.g6.hash!=='650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e'||scores.typed.hash!==scores.typed_linear.hash)throw Error('replay')
 put('scores.json',J(scores,null,1)+'\n');put('typed_weights.json',J(projection)+'\n')
 for(let [k,v]of Object.entries(scores))console.log(k,...Object.values(v).slice(0,-1))
}
if(require.main===module)examine(...process.argv.slice(2))
module.exports={additions,examine}
