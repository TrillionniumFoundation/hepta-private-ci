'use strict'
// Extra arms are prelisted exploratory comparisons. The g6/seed primary stays fixed.
const fs=require('node:fs'),P=require('node:path'),J=JSON.stringify
const {sha,arithmetic}=require('./sheet_drive.cjs')
const {variants,evaluate}=require('./sheet_panel.cjs')
const {edits,select}=require('./sheet_types.cjs')
const versions={"typed":["typed1_typed_weights.json","256eb57915b3d3c85ba51d61adf32b5c372ed8c9e5991aa6969053b775995d5d"],"typed2":["typed2_weights.json","8c195d534dfa5ab2decaeeb810da7fa608db62213ee8684e4d789a4e044be08c"],"protected":["safe/v1_weights.json","71748ab422c3d230feaff61da1827f6444f870355ab2fb04d128af0c747c2787"],"cross":["cross/x1_weights.json","d11014ec87869b194bd0df5658f9318fafe3d259aeff172e34d627dadbfc35c0"]}
const ok=(a,m)=>{if(!a)throw Error(m)}
function panel(){
 const {spec,plan}=variants()
 const extra=[]
 for(let [tag,[f,h]]of Object.entries(versions)){
   const b=fs.readFileSync(P.join(__dirname,f))
   ok(sha(b)===h,'projection file')
   const w=JSON.parse(b).weights
   const {projection,bank}=edits(w)
   ok(J(projection)+'\n'===b.toString(),'three depths')
   const g={...spec.g6[0],...bank}
   function add(key,mode='hcsn',part='all',r=255,c=255){
    let weights=mode==='linear'?{...spec.linear[0],...arithmetic(w)}:g
    spec[key]=[weights,mode,mode,r,c,()=> (t,p,a,r0,c0)=>select(t,p,a,r0,c0,part)]
   }
   add(tag)
   extra.push(tag+'/g6',tag+'/seed')
   if(tag==='typed'||tag==='cross'){
    add(tag+'_row','hcsn','row');add(tag+'_col','hcsn','col')
    add(tag+'_static','static');add(tag+'_prev','previous')
    add(tag+'_linear','linear');add(tag+'_short','hcsn','all',192,128)
    for(let k of ['row','col','static','prev','linear','short'])extra.push(tag+'/'+tag+'_'+k)
   }
 }
 plan.pairs.push(...extra,'typed2/typed','protected/typed','cross/protected','cross/typed','cross/typed2')
 ok(new Set(plan.pairs).size===plan.pairs.length,'duplicate')
 ok(Object.keys(spec).length===34&&plan.final==='g6'&&plan.initial==='seed','arms')
 return {spec,plan}
}
function run(input,dst){
 const z=panel()
 const {out,receipt}=evaluate(input,z)
 for(let k of ['typed','cross']){
  ok(out[k]===out[k+'_linear'],'linear')
  ok(out[k]===out[k+'_short'],'short')
 }
 fs.mkdirSync(dst,{mode:0o700})
 const put=(p,t)=>fs.writeFileSync(P.join(dst,p),t,{mode:0o600,flag:'wx'})
 for(let [k,s]of Object.entries(out))put(k+'.jsonl',s)
 put('predictions.json',J(receipt,null,1)+'\n')
 console.log(receipt.sessions,receipt.turns,Object.keys(out).length,sha(J(receipt)))
}
if(require.main===module)run(...process.argv.slice(2))
module.exports={versions,panel,run}
