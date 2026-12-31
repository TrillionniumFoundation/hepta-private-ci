'use strict'
// Seal both partitions together. Observation and prediction bytes only before commit.
const fs=require('node:fs'),P=require('node:path'),{createHash}=require('node:crypto'),J=JSON.stringify
const hash=b=>createHash('sha256').update(b).digest('hex')
const need=(v,k)=>{if(!v)throw Error(k)}
const get=(p,h)=>{let b=fs.readFileSync(p);if(h)need(hash(b)===h,'changed '+P.basename(p));return b}
const pin=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x)
const shape=(s)=>need(['train','dev,test'].includes(s.join(',')),'split order')
function seal(list,model){
 need(/^[a-f0-9]{40}$/.test(model),'model commit')
 shape(list.map(x=>x[0]))
 let panels=[],plan=null,keys=null
 for(let [split,data,dst] of list){
  let audit=JSON.parse(get(P.join(data,'audit.json'))),z=JSON.parse(get(P.join(dst,'predictions.json')))
  need(audit.split===split&&audit.archive==='791a07ef90d6e736c186b25009d3c10cb38624b879bb668033445a3ab8892f64','source')
  need(pin(audit.key)&&pin(z.input)&&z.input===audit.input&&audit.turns===z.turns&&z.sessions===audit.sessions&&z.reverse===true,'metadata')
  get(P.join(data,'input.jsonl'),z.input)
  if(plan===null){plan=z.plan;keys=Object.keys(z.arms)}
  need(J(plan)===J(z.plan)&&J(keys)===J(Object.keys(z.arms))&&plan.final==='g6'&&plan.initial==='seed','arm order')
  for(let k of keys){
   need(/^[A-Za-z][0-9A-Za-z_]*$/.test(k)&&pin(z.arms[k]),'arm')
   get(P.join(dst,k+'.jsonl'),z.arms[k])
  }
  panels.push({split,input_sha256:z.input,key_sha256:audit.key,sha256:z.arms,sessions:z.sessions,turns:z.turns})
 }
 return {model,panels,plan}
}
function attach(receipt,train,list){
 const {panels,plan}=receipt
 need(J(seal(list,receipt.model))===J(receipt),'seal differs')
 return {train,plan,panels:panels.map((x,i)=>({...x,data:list[i][1],
  arms:Object.fromEntries(Object.keys(x.sha256).map(k=>[k,P.join(list[i][2],k+'.jsonl')]))}))}
}
if(require.main===module){
 const [op,ref,...args]=process.argv.slice(2)
 const train=op==='paths'?args.shift():null
 need(!(args.length%3),'arguments')
 let list=[];while(args.length)list.push(args.splice(0,3))
 need(op==='seal'||op==='paths','operation')
 const z=op==='seal'?seal(list,ref):attach(JSON.parse(get(ref)),train,list)
 console.log(J(z,null,1))
}
module.exports={seal,attach,need,get,hash,pin,shape}
