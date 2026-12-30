'use strict'
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto')
const reader=require('../stream_third/extract.js'),prepare=require('../stream_third/prepare.js')
const input=process.argv[2],warm=process.argv[3]||input
const sources=require('../stream_balance/SOURCES.json')
function read(folder,id,size){
 const b=fs.readFileSync(path.join(folder,id))
 const k=crypto.createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex')
 if(id!==k||(size!=null&&b.length!==size))throw Error('object mismatch')
 return b.toString('utf8')
}
const meta=fs.readFileSync(path.join(__dirname,'../stream_third/ALL.tsv'),'utf8')
const up=Object.fromEntries(['R14888','R14889'].map(k=>[k,JSON.parse(read(warm,sources[k]))]))

const scan=require('./checked.js')
function panel(folder,tsv){
 const slots=new Map()
 let id=null
 const get=(oid,n)=>{id=oid;return read(folder,oid,n)}
 const adapt=src=>{
  const rows=reader(src)
  slots.set(id,scan(src,rows.map(r=>r[0])))
  return rows
 }
 const x=prepare(get,up,tsv,adapt),table=Object.create(null)
 if(x.inventory.bad.length)throw Error('unparsed document')
 for(const line of tsv.trim().split('\n').slice(1)){
  const [oid,,ok,name]=line.split('\t')
  if(ok==='1'&&Object.hasOwn(x.panels.R15271,name)){
   if(!slots.has(oid)||slots.get(oid).length!==x.panels.R15271[name].length)throw Error('row alignment')
   table[name]=slots.get(oid)
  }
 }
 return {...x,table}
}
const original=panel(input,meta)
const source=fs.readFileSync(path.join(__dirname,'../stream_fork/SOURCES.tsv'),'utf8')
const fresh=panel(process.argv[4],source)
const result={}
const cell=require('../stream_fork/lineage.js')().scenario
const maker=require('../stream_allowance/cash.js')
const support=require('./project.js'),score=require('./score.js')
for (const [label,data] of [['hepta',original],['torch',fresh]]) {
 const p=data.panels
 if(label==='torch'){
    const key=rows=>rows.map(x=>x[1]).join(',')
    const history=new Set(Object.values(original.panels.R15271).map(key))
    for(const [name,g] of Object.entries(p.R15274.HeptaKernel)){
       if(g.score===0&&history.has(key(p.R15271[name])))throw Error('third-source overlap changed')
    }
 }
 for(const strict of [false,true]){
    result[label+(strict?'Strict':'All')]=score(cell,maker(),p,data.table,strict,support)
 }
}
process.stdout.write(JSON.stringify(result,(k,v)=>typeof v==='number'&&!Number.isInteger(v)?Number(v.toFixed(9)):v,1)+'\n')
