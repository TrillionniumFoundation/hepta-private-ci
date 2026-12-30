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
const source=fs.readFileSync(path.join(__dirname,'SOURCES.tsv'),'utf8')
const fresh=prepare((k,n)=>read(process.argv[4],k,n),up,source,reader)
const result=require('./judge.js')(original,fresh,require('../stream_balance/balance.js')(),require('./lineage.js')())
process.stdout.write(JSON.stringify(result,(k,v)=>typeof v==='number'&&!Number.isInteger(v)?Number(v.toFixed(9)):v,1)+'\n')
