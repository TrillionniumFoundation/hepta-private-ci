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
const original=prepare((k,n)=>read(input,k,n),up,meta,reader)
const source=fs.readFileSync(path.join(__dirname,'../stream_fork/SOURCES.tsv'),'utf8')
const fresh=prepare((k,n)=>read(process.argv[4],k,n),up,source,reader)
const result={}
const cell=require('../stream_fork/lineage.js')().scenario
const maker=require('./cash.js')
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
    const exact=require('./optimize.js'),use=process.argv[5]==='exact'
    let moves=0,proposals=0,changed=0
    const solver={optimize(...args){
       proposals++
       const v=exact.optimize(...args)
       moves+=v.moves;changed+=+(v.moves>0)
       return v
    }}
    const cash=()=>maker(1048576,1048576,use?solver:null)
    const r=require('./score.js')(cell,cash).run(p.R14888,p.R15271,p.R15274.HeptaKernel,strict)
    result[label+(strict?'Strict':'All')]=use?{r,moves,proposals,changed}:r
 }
}
process.stdout.write(JSON.stringify(result,(k,v)=>typeof v==='number'&&!Number.isInteger(v)?Number(v.toFixed(9)):v,1)+'\n')
