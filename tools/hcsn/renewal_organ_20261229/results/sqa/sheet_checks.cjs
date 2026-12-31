'use strict'
const {sign,sets,metrics,compare,indices,overlaps,coordinates}=require('./sheet_score.cjs')
const {need,get,hash,seal}=require('./sheet_lock.cjs'),fs=require('node:fs'),P=require('node:path')
const assert=require('node:assert/strict'),J=JSON.stringify
let ok=0,rejections=0
const same=(x,y)=>{assert.deepStrictEqual(x,y);ok++}
const fail=f=>{assert.throws(f);rejections++}
const t=[['a','b'],['s','s'],['s','t']]
const A=[[0,0]],B=[[1,0]],C=[[0,1]],D=[[1,1]],q=['a','b','c','d']
let x=sets([A,B,C,D],4,t),y=sets([B,B,[...C,...D],D],4,t)
let rows=[{t,q,id:hash(J(t)),key:x,pred:{truth:x,draft:y}}]
same(sets([[...B,...A,...A]],1,t),[[0,2]])
same(sets([[]],1,t),[[]])
for(let v of [[[true,0]],[[1.5,0]],[[-1,0]],[[0,2]],[[2,0]],[[1,0,1]],[null],null,0])fail(()=>sets([v],1,t))
for(let s of ['[[[1.0,0]]]','[[[1e0,0]]]','[[[false,0]]]','[[[0,"x"]]]','[[[0,-0]]]'])fail(()=>coordinates(Buffer.from(s+'\n')))
fail(()=>sets([[]],2,t))
let a=metrics(rows,'truth'),b=metrics(rows,'draft')
same(b.bits,[[0,1,0,1]]);same(b.extra,{same_display_wrong:1,correct_rows:2,correct_columns:4})
same(b.summary.transitions,{'00':0,'01':2,'10':1,'11':0})
same(b.summary.recovered_after_any_error,1);same(b.summary.partial,1);same(b.summary.disjoint_wrong,1)
let index=indices([[t,q]]),p=compare(rows,index,'truth','draft',a.bits,b.bits)
same(p.changed,2);same(p.slices.turns.gain,2);same(p.slices.dialogs.gain,1)
same(overlaps(index,indices([[t,q],[t,q.slice(0,-1)]])).prefix,{left:4,right:7,distinct:4})
same(sign([1,-1,0]).exact,'1');same(sign([1,2,1,3,3]).below_005,false)
same(sign([1,2,1,3,3,1]).below_005,true);same(sign(Array(32).fill(-1)).exact,'1/2147483648')
for(let n=0;n<=12;n++){
 let counts=Array(n+1).fill(0)
 for(let j=0;j<2**n;j++)counts[j.toString(2).split('1').length-1]++
 for(let i=0;i<=n;i++){
  let p=sign(Array.from({length:n},(_,j)=>j<i?1:-1))
  let sum=counts.filter((x,j)=>Math.abs(2*j-n)>=Math.abs(2*i-n)).reduce((u,v)=>u+v,0)
  let [m,d=1]=p.exact.split('/').map(Number)
  same(m*2**n,sum*d)
 }
}
const [source,dir]=process.argv.slice(2)
if(source&&dir){
 const list=[['train',source,dir]],model='a'.repeat(40)
 fail(()=>seal([['dev',source,dir]],model))
 let r=seal(list,model)
 for(let [mode,where]of [['bounded',''],['strict','strict']]){
  let v=JSON.parse(get(P.join(__dirname,mode,'generations.json'))).versions
  for(let c of v){
   same(r.panels[0].sha256[c.name==='seed'?'seed':where||c.name],c.output)
  }
 }
 let bad='0'.repeat(64);fail(()=>get(P.join(dir,'g6.jsonl'),bad))
 for(let [key,target]of Object.entries({initial:'seed',static:'seed_static',previous:'seed_previous',linear:'seed_linear'}))
   same(r.panels[0].sha256[target],require('./baseline.json')[key].output)
}
console.log(J({ok,rejections}))
