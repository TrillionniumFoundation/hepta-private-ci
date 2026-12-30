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
const ablate=require('./crosscheck.js')
let extra=ablate(model,input,out)
function stringify(x){return JSON.stringify(x,(k,v)=>typeof v==='number'&&!Number.isInteger(v)?Number(v.toFixed(9)):v,1)+'\n'}
const reference=require('./RESULTS.json')
const observed=require('./ABLATIONS.json')
function same(x,y){
 if (typeof x==='number'&&typeof y==='number') return Number.isFinite(x)&&Math.abs(x-y)<(Number.isInteger(y)?1e-8:2e-8)
 if(typeof x!==typeof y)return false
 if(x&&typeof x==='object'){
   return Object.keys(x).length===Object.keys(y).length&&Object.keys(x).every(k=>Object.hasOwn(y,k)&&same(x[k],y[k]))
 }
 return x===y
}
for(let v of Object.values(out.details))delete v.per_file
if(!same(out,reference)||!same(extra,observed))throw Error('reference mismatch')
process.stdout.write('replayed four streams and post-hoc ablations\n')
