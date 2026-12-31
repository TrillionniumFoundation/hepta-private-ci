'use strict'
// Causal table controller. Its only history inputs are returned by the two leased HIA readers.
const fs=require('node:fs'),P=require('node:path'),crypto=require('node:crypto')
const args=process.argv.slice(2),base=P.resolve(args.shift()),req=n=>require(P.join(base,n+'.cjs'))
const {variants}=req('sheet_panel'),{describe}=req('sheet_terms'),{locate}=req('sheet_parse')
const {action}=req('sheet_model'),bank=variants().spec.g6[0]
const hash=x=>crypto.createHash('sha256').update(x).digest('hex')
const need=(v,m)=>{if(!v)throw Error(m)}
const J=JSON.stringify
function reply(bits){
 const b=Buffer.from(J(bits)+'\n')
 need(fs.writeSync(1,b)===b.length,'short write')
 const out=Buffer.alloc(bits[0].length+bits[1].length)
 let p=0
 while(p<out.length){
  let n=fs.readSync(0,out,p,out.length-p,null)
  need(n>0,'no response')
  p+=n
 }
 return [Array.from(out.subarray(0,bits[0].length)),Array.from(out.subarray(bits[0].length))]
}
for(let i=0;i<args.length;i+=2){
 const raw=fs.readFileSync(args[i])
 need(hash(raw)===args[i+1],'input')
 const lines=raw.toString().trimEnd().split('\n')
 const h=crypto.createHash('sha256')
 let turns=0
 for(let s of lines){
  const [table,q]=JSON.parse(s),t=describe(table)
  let rows=Array(t.n).fill(0),cols=Array(t.cols.length).fill(0)
  const results=[]
  for(const text of q){
    let a=action(t,locate(t,text),bank,rows,cols)
    let r=Array(t.n).fill(0),c=Array(t.cols.length).fill(0)
    for(let [i,j]of a){r[i]=1;c[j]=1}
    ;[rows,cols]=reply([r,c,Number(results.length===0)])
    need(rows.every(v=>!(v&63))&&cols.every(v=>!(v&127)),'history field')
    results.push(a);turns++
  }
  h.update(J(results)+'\n')
 }
 fs.writeSync(1,J({turns,sessions:lines.length,predictions:h.digest('hex')})+'\n')
}
