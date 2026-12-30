'use strict'
const fs=require('node:fs')
const path=require('node:path')
const {createHash}=require('node:crypto')
const model=require('./balance.js')()
const files=require('./SOURCES.json')
const input={}
for(let [k,v]of Object.entries(files)){
 let s=fs.readFileSync(path.join(process.argv[2],v))
 let g=createHash('sha1').update('blob '+s.length+'\0').update(s).digest('hex')
 if(g!==v)throw Error(k)
 input[k]=JSON.parse(s)
}
let raw=Buffer.from(model.compile())
if(createHash('sha256').update(raw).digest('hex')!=='322341032a843259991d3cd1e9984b765aa85c9b6f62a1c63e09a052c6f8ca19')throw Error('table')
let out=model.run(input)
for(let v of Object.values(out.details))delete v.per_file
function stringify(x){return JSON.stringify(x,(k,v)=>typeof v==='number'&&!Number.isInteger(v)?Number(v.toFixed(9)):v,1)+'\n'}
process.stdout.write(stringify(out))
