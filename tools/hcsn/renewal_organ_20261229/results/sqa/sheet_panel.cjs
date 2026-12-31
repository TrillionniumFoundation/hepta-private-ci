'use strict'
// Reader is limited to the raw observations and the committed model. No reference arguments.
const fs=require('node:fs'),P=require('node:path'),J=JSON.stringify
const {planes,arithmetic,lane,sha}=require('./sheet_drive.cjs')
const {describe}=require('./sheet_terms.cjs'),{locate}=require('./sheet_parse.cjs')
const {action}=require('./sheet_model.cjs')
const LOCK={"initial_weights.json":"254bc97c682e9fbe025bf4385ded9bceec8a20bbf150efdaad5d443ec4309fa8","bounded/g1_weights.json":"c96728e61e70e809c908db6629a6d5701c63f31e00797eb0a144a6115cac131b","bounded/g2_weights.json":"a98728aec530776d24d7ca4946a4f4a2a360bf5dfb704fad1db86dc5189608be","bounded/g3_weights.json":"b3563da8bca6f4880837382acda46f07e618b1b463d410833fdcd76d439bcb2d","bounded/g4_weights.json":"3a1f51593eed91489a3d577526693e34a44e2027ae6b552b5c8545a0f4b0b610","bounded/g5_weights.json":"f32e836c0edb28871df45addfe7c16f338e627d52630a609659a2e8b1f1acee8","bounded/g6_weights.json":"cc7c07ee7ac3f15797204011edfb7b73906341527b15dff197ea129d94f14baf","strict/g1_weights.json":"a971bed8f929714f367853509009d0eaf2ac25b4315f9731e2a454c4692fe5a9"}
const generations=['seed','g1','g2','g3','g4','g5','g6']
const check=(v,m)=>{if(!v)throw Error(m)}
function weights(){
 const models={}
 for(const [i,[f,h]] of Object.entries(LOCK).entries()){
  const b=fs.readFileSync(P.join(__dirname,f))
  check(sha(b)===h,'locked readout')
  const w=JSON.parse(b).weights,z=planes(w),q=arithmetic(w)
  check(J(z.projection)+'\n'===b.toString(),'all three projections')
  for(const k in q)check(q[k].every((v,j)=>v===z.bank[k][j]),'projection')
  models[generations[i]||'strict']={bank:z.bank,linear:q}
 }
 return models
}
function variants(){
 const a=weights(),spec={}
 for(const [k,m]of Object.entries(a))spec[k]=[m.bank,'hcsn','hcsn',255,255]
 for(const [k,name] of [['seed','seed_'],['g6','']]){
  let {bank,linear}=a[k]
  Object.assign(spec,{
    [name+'linear']:[linear,'linear','linear',255,255],
    [name+'static']:[bank,'static','static',0,0],
    [name+'previous']:[bank,'previous','previous',128,128],
    [name+'short']:[bank,'hcsn','hcsn',192,128]
  })
 }
 spec.rows=[a.g6.bank,'hcsn','static',255,0]
 spec.columns=[a.g6.bank,'static','hcsn',0,255]
 const plan={final:'g6',initial:'seed',static:'static',previous:'previous',linear:'linear',generations,
  pairs:['g6/seed','g6/static','g6/previous','g6/linear','g6/short','g6/rows','g6/columns','strict/seed',
   'g6/strict','seed/seed_static','seed/seed_previous','seed/seed_linear','seed/seed_short',
   'static/seed_static','previous/seed_previous',...generations.slice(1).map((k,j)=>k+'/'+generations[j]),
   ...generations.slice(2,-1).map(k=>k+'/seed')]}
 return {spec,plan}
}
function build(table,spec){
 const t=describe(table),states=[]
 for(const [name,[bank,r,c,mr,mc,other]]of Object.entries(spec)){
  let R=lane(t.n,r),C=lane(t.cols.length,c)
  let fn=other?other(t):action
  states.push([name,(p)=>{
   const y=fn(t,p,bank,R.read().map(x=>x&mr),C.read().map(x=>x&mc))
   let rs=new Set(),cs=new Set()
   for(let [i,k] of y){
    check(Number.isInteger(i)&&i>=0&&i<t.n&&Number.isInteger(k)&&k>=0&&k<t.cols.length,'out of range')
    rs.add(i);cs.add(k)
   }
   R.push(rs);C.push(cs)
   return y
  }])
 }
 return text=>{
  const p=locate(t,text)
  return Object.fromEntries(states.map(([k,f])=>[k,f(p)]))
 }
}
function evaluate(input,z){
 const b=fs.readFileSync(input),s=b.toString('utf8')
 check(s.endsWith('\n')&&Buffer.from(s).equals(b),'encoding')
 const obs=s.slice(0,-1).split('\n').map(x=>JSON.parse(x))
 const names=Object.keys(z.spec),raw=Object.fromEntries(names.map(k=>[k,[]]))
 let turns=0
 for(let pass of [0,1]){
  const v=pass?Object.fromEntries(Object.entries(z.spec).reverse()):z.spec
  for(let i=0;i<obs.length;i++){
   const idx=pass?obs.length-i-1:i
   const [t,q]=obs[idx],turn=build(t,v)
   const y=q.map(x=>turn(x))
   if(!pass)turns+=y.length
   for(const k of names){
    let line=J(y.map(row=>row[k]))
    if(!pass)raw[k].push(line)
    else check(raw[k][idx]===line,'order dependence')
   }
  }
 }
 let out=Object.fromEntries(names.map(k=>[k,raw[k].join('\n')+'\n']))
 for(let [a,c]of [['seed','seed_linear'],['seed','seed_short'],['g6','linear'],['g6','short']])check(out[a]===out[c],'equivalence '+c)
 let receipt={input:sha(b),sessions:obs.length,turns,reverse:true,arms:Object.fromEntries(names.map(k=>[k,sha(out[k])])),plan:z.plan}
 return {out,receipt}
}
function emit(input,dst,z){
 const {out,receipt}=evaluate(input,z)
 fs.mkdirSync(dst,{mode:0o700})
 const save=(f,s)=>fs.writeFileSync(P.join(dst,f),s,{flag:'wx',mode:0o600})
 for(const [k,b]of Object.entries(out))save(k+'.jsonl',b)
 save('predictions.json',J(receipt,null,1)+'\n')
 console.log(receipt.sessions,receipt.turns,Object.keys(out).length,sha(J(receipt)))
}
if(require.main===module)emit(process.argv[2],process.argv[3],variants())
module.exports={build,variants,evaluate,emit}
