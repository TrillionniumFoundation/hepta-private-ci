'use strict'
// Real session.turn, only the lane factory is exchanged. No references are read.
const fs=require('node:fs'),hash=require('node:crypto').createHash
const drive=require('./sheet_drive.cjs')
const check=(x,m)=>{if(!x)throw Error(m)}
const input=fs.readFileSync(process.argv[2])
check(drive.sha(input)==='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2','source')
const examples=input.toString().trimEnd().split('\n').map(x=>JSON.parse(x))
const child=structuredClone(drive.weights)
for(const [k,i,d]of [['scope',0,8],['answer',8,8],['ask',4,8],['cell',10,8],['measure',3,-8],['measure',7,-8]])child[k][i]+=d
function send(x){fs.writeSync(1,JSON.stringify(x)+'\n')}
const chunk=Buffer.alloc(16384)
let pipe=''
function req(x){
 send(x);let i
 while((i=pipe.indexOf('\n'))<0){
  let n=fs.readSync(0,chunk,0,chunk.length,null);check(n>0,'peer')
  pipe+=chunk.toString('ascii',0,n)
 }
 const result=JSON.parse(pipe.slice(0,i));pipe=pipe.slice(i+1)
 return result
}
let slots,cells,bits
drive.lane=(n,kind)=>{
 check(kind==='hcsn'&&slots.length<2,'lane')
 const k=slots.length;slots.push(n)
 if(k)cells=Buffer.from(req(['start',...slots]),'hex')
 return {
   read(){
     const offset=k?slots[0]:0
     check(cells.length===slots[0]+slots[1],'width')
     return Array.from(cells.subarray(offset,offset+n))
   },
   push(selected){
     if(!k)bits=''
     for(let j=0;j<n;j++)bits+=selected.has(j)?'1':'0'
     if(k)cells=Buffer.from(req(['step',bits]),'hex')
   }
 }
}
const {session}=require('./sheet_model.cjs')
for(const [tag,w]of [['initial',drive.weights],['g6',child]]){
 let h=hash('sha256'),turns=0
 send(['arm',tag])
 const g=drive.arithmetic(w)
 for(const [table,qs]of examples){
   slots=[]
   const s=session(table,'hcsn',g),out=qs.map(q=>s.turn(q))
   turns+=qs.length;h.update(JSON.stringify(out)+'\n')
 }
 send(['finish',tag,h.digest('hex'),examples.length,turns])
}
send(['done'])
