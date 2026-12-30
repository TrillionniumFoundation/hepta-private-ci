'use strict'
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto')
const reader=require('./extract.js'),prepare=require('./prepare.js')
const model=require('../stream_balance/balance.js')()
const cross=require('../stream_balance/crosscheck.js')
const input=process.argv[2],warm=process.argv[3]||input
const sources=require('../stream_balance/SOURCES.json')
function read(folder,id,size){
 const b=fs.readFileSync(path.join(folder,id))
 const k=crypto.createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex')
 if(id!==k||(size!=null&&b.length!==size))throw Error('object mismatch')
 return b.toString('utf8')
}
const meta=fs.readFileSync(path.join(__dirname,'ALL.tsv'),'utf8')
const up=Object.fromEntries(['R14888','R14889'].map(k=>[k,JSON.parse(read(warm,sources[k]))]))
const {panels,inventory}=prepare((k,n)=>read(input,k,n),up,meta,reader)
const r=model.run(panels),z=cross(model,panels,r)
const tidy=require('./report.js')
const out=tidy(r,z,inventory)
process.stdout.write(JSON.stringify(out,null,1)+'\n')
