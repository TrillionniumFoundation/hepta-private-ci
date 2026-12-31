'use strict'
// Numeric contract. Raw tables and utterances never leave this process.
const fs=require('node:fs'),hash=require('node:crypto').createHash
const {arithmetic,mask,lane,sha}=require('./sheet_drive.cjs')
const {describe}=require('./sheet_terms.cjs')
const {locate}=require('./sheet_parse.cjs')
const {action}=require('./sheet_model.cjs')
const check=(x,m)=>{if(!x)throw Error(m)}
const J=JSON.stringify
function send(x){fs.writeSync(1,J(x)+'\n')}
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
function pad(z,n){check(z.length<=n,'shape');while(z.length<n)z.push(0);return z}
function choose(n,list){return Array.from({length:n},(_,i)=>i).filter(i=>(list>>i)&1)}
function pack(a){let m=0;for(let k of a)m|=(1<<k);return m}
function trace(m,a){check(Array.isArray(a),'stage');m.push(pack(a))}
let stage=null,weightCheck=null
let stats={turns:0,expanded:0,peers:0,peerDelta:0,recover:0,subset:0,reusePrior:0,
           negDelta:0,exclusionDelta:0,scopeDelta:0,filterDelta:0,fallback:0,tieColumns:0,
           op:0,ext:0,floor:0,typedRowChange:0,typedColChange:0,typedBothChange:0}
function nativeRows({t,p,g,w,q,a,h,cc,rows,cols,prior,old,anchors,unitScore,comparison,op,ext,
        original,other,excl,neg,tied,byDate,partial,sees}){
 const n=rows.length,width=cols.length
 const eq=cols.map((c,i)=>{
   let x=h[i]
   return mask(x.position.length,x.direct,c.unique<n,!anchors.has(i),cc[i]&128,
    !anchors.size&&partial,x.any,x.alias,x.after,c.unique===n,c.ord)
 })
 const packed=unitScore.flatMap(([f,b],j)=>[f,b,eq[j]])
 const [ui,ei,...scores]=req(['unit',width,...pad(packed,30)])
 const unit=cols[ui],ec=cols[ei],x=h[ui]
 for(let i=0;i<width;i++){
   const [f,b]=unitScore[i]
   check(scores[i]===weightCheck.unit[f]+b,'unit')
   check(scores[i+10]===weightCheck.eq[eq[i]]+(h[i].position.length?4:0)-(anchors.has(i)?40:0),'equality')
 }
 const define=sees(q,'listed documented listed include provided recorded available shown mention specified report recorded noted information data contain')
 const valid=mask(x.after,define,x.any,x.direct,unit.nonempty.length<n,unit.mostlyNumbers,p.mark,unit.time,byDate,unit.ord,x.money)
 const validRows=rows.filter(i=>unit.cells[i].trim()&&!/^(?:[-—–?]|n\/a|unknown|none|vacant|blank|not available)$/i.test(unit.cells[i].trim()))
 const implicit=sees(w,'it he she his her its their')||a.singular&&!anchors.size
 const common=rows.filter(i=>[...anchors.values()].every(b=>b.has(i)))
 const union=rows.filter(i=>[...anchors.values()].some(b=>b.has(i)))
 const special=sees(w,'besides except excluding')
 let dir=ext?.side||0
 if(['best','worst'].includes(ext?.t)&&unit.ord)dir*=-1
 if(['youngest','oldest'].includes(ext?.t)&&sees(unit.h,'born date birth year'))dir*=-1
 const pos=['first','last'].includes(ext?.t)&&sees(w,'listed list table appears appeared mentioned row shown top bottom')
 const floor=unit.time&&op&&op.v>=1000&&op.v<2200
 const num=unit.num,values=[0,op?.v??0,...num.filter(v=>v!==null).flatMap(y=>[y,Math.floor(y)])]
 check(values.every(Number.isFinite),'nonfinite')
 const order=[...new Set(values)].sort((a,b)=>a-b),rank=y=>y===null?0:order.indexOf(y)+1
 const groups=new Map()
 const data=rows.flatMap(i=>{
   const key=ec.cells[i].trim().toLowerCase()
   if(key&&!groups.has(key))groups.set(key,1+groups.size)
   return [groups.get(key)||0,rank(num[i]),num[i]===null?0:rank(Math.floor(num[i]))]
 })
 const flags=[anchors.size,p.either,a.implied,a.these,comparison,implicit,tied,other,excl,special,p.open,neg,ext]
 const vv=[n,pack(old),pack(prior),pack(common),pack(union),pack(original.map(v=>v[0])),pack(validRows),
   ...flags.map(v=>+!!v),op?.op??3,dir,+!!pos,+!!(unit.mostlyNumbers||unit.time),+!!floor,rank(op?.v??0),rank(0),
   +!!define,+!!x.after,+(unit.nonempty.length<n),valid,+!!p.mark,sees(w,'none zero no')?0:w.includes('negative')?-1:1,
   +!!unit.mostlyNumbers,...pad(data,90)]
 check(vv.length===124&&vv.every(Number.isSafeInteger),'numeric wire')
 const [rel,scope,base,inv,removed,same,expand,found,recover,subset,older,use,filtered,final]=req(['row',...vv])
 stage=[rel,scope,base,inv,removed,same,filtered,final]
 stats.turns++;stats.expanded+=expand;stats.peers+=found;stats.recover+=recover;stats.subset+=subset
 stats.reusePrior+=(other||excl)&&older?1:0
 stats.negDelta+=+(base!==inv);stats.exclusionDelta+=+(inv!==removed)
 stats.scopeDelta+=+(scope!==((1<<n)-1))
 stats.peerDelta+=+(found&&removed!==same);stats.filterDelta+=+(filtered!==same)
 stats.fallback+=+(filtered===0);stats.op+=+!!op;stats.ext+=+!!ext;stats.floor+=+!!floor
 return {unit,ans:choose(n,final),scope:choose(n,scope),eqcol:expand?ec:null}
}
function primary(list){
 let [idx,...scores]=req(['answer',list.length,...pad(list.flat(),40)])
 scores=scores.slice(0,list.length)
 check(scores.every((s,i)=>{
   const [w,o,c,b]=list[i];return s===b+weightCheck.what[w]+(c?weightCheck.owner[o]:0)
 }),'column score')
 return {idx,scores}
}
function pairs(idx,f){
 const [z]=req(['pair',f.length,idx,...pad(f.slice(),10)])
 return choose(f.length,z)
}
// Each cut applies to a pinned source copy. Neither original scorer nor predictions choose native decisions.
function patch(){
 const source=fs.readFileSync(__dirname+'/sheet_types.cjs','utf8')
 let src=source
 function cut(a,b,v){
    let i=src.indexOf(a),j=src.indexOf(b,i+a.length)
    check(i>=0&&j>i,'cut '+a)
    src=src.slice(0,i)+v+src.slice(j)
 }
 function change(a,b){check(src.split(a).length===2,'splice '+a);src=src.replace(a,()=>b)}
 change('return g.unit[f]+(u.exact?3:0)+x.position.length*2+(scalar&&x.near?4:0)+(ext&&scalar?4:0)',
        'return [f,(u.exact?3:0)+x.position.length*2+(scalar&&x.near?4:0)+(ext&&scalar?4:0)]')
 change(' const unit=top(cols,c=>unitScore[c.i])','')
 cut(' let relevant=rows.filter',' let scores=cols.map',`
 const {ans,scope,unit,eqcol}=nativeRows({t,p,g,w,q,a,h,cc,rows,cols,prior,old,anchors,unitScore,comparison,op,ext,
        original,other,excl,neg,tied,byDate,partial,sees})
`)
 change(' let scores=cols.map',' let colData=cols.map')
 change('let own=g.owner[mask','let own=mask')
 change('p.counter,a.implied)]','p.counter,a.implied)')
 change('let s=base.scores[i]+g.what[head]','let s=base.scores[i]')
 change('if(carry)s+=own','')
 change('   return s\n })','   return [head,own,+carry,s]\n })')
 cut(' const primary=top',' for(let c of cols){',`
 const {idx,scores}=primary(colData)
 const u=h[idx],masks=Array(cols.length).fill(0)
`)
 cut('  if(g.pair[k]>0',' if(debug)debug.push',`
   masks[i]=k
 }
 let target=pairs(idx,masks)
`)
 fs.writeFileSync(__dirname+'/local_typed.cjs',`const {nativeRows,primary,pairs}=require('./typed_host.cjs')\n`+src,{flag:'wx'})
 // A distinct copy instruments only the reference path, after native chooses.
 src=source
 for(let [a,b]of [
   [' const implicit=','relevant'],[' let ans=anchors.size','scope'],[' if(neg&&anchors.size','ans'],
   [' if((other||excl)&&!tied)','ans'],[' let eqcol=null','ans'],[' const defined=','ans'],
   [' if(!ans.length)ans=old.length','ans'],[' let scores=cols.map','ans']])
   change(a,' reference.push('+b+')\n'+a)
 change('function select(t,p,g,rr,cc,parts=\'all\',debug=null){',
   'function select(t,p,g,rr,cc,parts=\'all\',debug=null,reference=[]){')
 fs.writeFileSync(__dirname+'/instrument.cjs',src,{flag:'wx'})
}
module.exports={nativeRows,primary,pairs}
if(require.main===module){
 if(process.argv[3]==='hcsn')patch()
 const native=require('./local_typed.cjs'),frozen=require('./sheet_types.cjs'),ref=require('./instrument.cjs')
 const sample=process.argv[3]==='recovery'
 const input=sample?null:fs.readFileSync(process.argv[2])
 if(!sample)check(sha(input)==='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2','train')
 const {bank,w}=JSON.parse(fs.readFileSync(__dirname+'/bank.json'))
 weightCheck=arithmetic(w)
 check(Object.keys(frozen.W).every(k=>J(frozen.W[k])===J(w[k])),'typed weights')
 const usage={},g={}
 for(const [key,v]of Object.entries(bank)){
   check(weightCheck[key].every((x,i)=>x===v[i]),'bank')
   usage[key]=0
   g[key]=new Proxy(v,{get(a,t){if(/^\d+$/.test(t))usage[key]++;return a[t]}})
 }
 const mode=sample?'hcsn':process.argv[3]
 check(['hcsn','previous','static'].includes(mode),'mode')
 const digest=hash('sha256'),oldHash=hash('sha256')
 const sets=q=>[...new Set(q)].sort((a,b)=>a-b)
 function masks(z){
  return [sets(z.map(x=>x[0])),sets(z.map(x=>x[1]))]
 }
 const samples=sample?[[[['Item','Color','City'],['Dahlia','cobalt','Dover'],['Basil','saffron','Irvine'],
     ['Cedar','indigo','Milton'],['Alder','vermilion','Logan'],['Lotus','ochre','Taunton']],
     ['Which city is cobalt or saffron?','All tied cities?']]]:input.toString().trimEnd().split('\n').map(x=>JSON.parse(x))
 for(const [table,questions]of samples){
  const t=describe(table),n=t.n,m=t.cols.length
  let state=Buffer.from(req(['start',n,m]),'hex')
  const R=lane(n,mode),C=lane(m,mode),P=lane(n,'hcsn'),Q=lane(m,'hcsn')
  const lines=[],original=[]
  for(const query of questions){
   const mr=mode==='static'?0:mode==='previous'?128:192,mc=mode==='static'?0:128
   const p=locate(t,query),r=Array.from(state.subarray(0,n),u=>u&mr),c=Array.from(state.subarray(n),u=>u&mc)
   const debug=[],out=native.select(t,p,g,r,c,'all',debug)
   lines.push(out)
   if(sample&&lines.length===2){
     check(J(out)===J([[0,2],[1,2]])&&J(stage)===J([31,31,31,31,31,3,3,3]),'recover semantic witness')
   }
   const oldR=R.read(),oldC=C.read()
   check(oldR.every((v,i)=>(v&192)===r[i])&&oldC.every((v,i)=>(v&128)===c[i]),'history')
   const d=[],stages=[]
   const exact=ref.select(t,p,weightCheck,oldR,oldC,'all',d,stages)
   check(J(stage)===J(stages.map(pack)),'stages '+stats.turns+' '+stage.findIndex((v,i)=>v!==pack(stages[i])))
   check(J(debug)===J(d)&&J(exact)===J(out),'select '+stats.turns)
   const base=action(t,p,weightCheck,P.read(),Q.read())
   original.push(base)
   const [br,bc]=masks(base),[nr,nc]=masks(out)
   P.push(new Set(br));Q.push(new Set(bc));R.push(new Set(nr));C.push(new Set(nc))
   stats.tieColumns+=+(nc.length>1)
   const a=J(br)!==J(nr),b=J(bc)!==J(nc)
   stats.typedRowChange+=+a;stats.typedColChange+=+b;stats.typedBothChange+=+(a&&b)
   const flags=Array(n+m).fill(0)
   for(const i of nr)flags[i]=1
   for(const j of nc)flags[n+j]=1
   state=Buffer.from(req(['write',flags.join('')]),'hex')
  }
  digest.update(J(lines)+'\n');oldHash.update(J(original)+'\n')
 }
 send(['done',{stats,sessions:samples.length,train:digest.digest('hex'),g6:oldHash.digest('hex'),usage,
  local:sha(fs.readFileSync(__dirname+'/local_typed.cjs')),instrument:sha(fs.readFileSync(__dirname+'/instrument.cjs'))}])
}
