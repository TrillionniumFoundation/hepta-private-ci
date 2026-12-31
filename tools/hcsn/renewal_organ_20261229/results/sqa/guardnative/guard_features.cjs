'use strict'
const fs=require('node:fs')
const {W}=require('./sheet_types.cjs')
const check=(v,m)=>{if(!v)throw Error(m)},J=JSON.stringify
let src=fs.readFileSync(__dirname+'/sheet_types.cjs','utf8')
function change(a,b){
 check(src.split(a).length===2,a)
 src=src.replace(a,()=>b)
}
change("parts='all',debug=null){","parts='all',debug=null,ev=null){")
change('   if(s<=0)continue','')
change('   evidence.push([v,s+v.len*8+(v.exact?5:0)])',
 '   ev.evidence.push([v,s,ev.addr.anchor.at(-1),s+v.len*8+(v.exact?5:0)])\n   if(s<=0)continue\n   evidence.push([v,s+v.len*8+(v.exact?5:0)])')
change('   return g.eq[s]+(x.position.length?4:0)-(anchors.has(i)?40:0)',
 '   const value=g.eq[s]+(x.position.length?4:0)-(anchors.has(i)?40:0)\n   ev.eq.push(value);return value')
change('   if((defined&&present>0','   ev.valid=!!((defined||x.after)&&!p.open&&c.nonempty.length<n)\n   if((defined&&present>0')
change('  if(g.pair[k]>0','  ev.pair.push(!!((role&&!overlap&&p.both)||w.includes(\'entire\')))\n  if(g.pair[k]>0')
change(' if(debug)debug.push',' ev.use=!!(partial&&(!anchors.size||intersection.length)&&!(excl||other))\n ev.found=found;ev.unit=unitScore;ev.final=scores\n if(debug)debug.push')
fs.writeFileSync(__dirname+'/trace.cjs',src,{flag:'wx'})
const {select}=require('./trace.cjs')
const send=v=>fs.writeSync(1,J(v)+'\n')
const buf=Buffer.alloc(4096)
let pipe=''
function req(x){
 send(x);let i
 while((i=pipe.indexOf('\n'))<0){
  let n=fs.readSync(0,buf,0,buf.length,null);check(n>0,'peer');pipe+=buf.toString('ascii',0,n)
 }
 let z=JSON.parse(pipe.slice(0,i));pipe=pipe.slice(i+1);return z
}
let bank=null,ev=null
function decide(t,p,parent,r,c,ans){
 const addr=Object.fromEntries(Object.keys(W).map(k=>[k,[]]))
 ev={addr,evidence:[],pair:[],eq:[],valid:false}
 if(!bank){
   bank={...parent}
   for(const k of Object.keys(W)){
    bank[k]=new Proxy(parent[k],{get(a,f){ev.addr[k].push(+f);return a[f]}})
   }
 }
 const y=select(t,p,bank,r,c,'all',null,ev)
 check(J(y)===J(ans),'instrumentation')
 const n=c.length
 for(const a of [addr.what,addr.owner,ev.final,addr.unit,ev.unit])check(a.length===n,'ranking')
 check(ev.eq.length===addr.eq.length&&(ev.eq.length===0||ev.eq.length===n),'eq')
 const carrier=addr.owner.map((z,i)=>(c[i]&128)?z:0)
 const rows=(k,flags)=>addr[k].map((m,j)=>[parent[k][m],m,+flags[j]])
 const gating=[...rows('use',[ev.use]),...(addr.valid.length?rows('valid',[ev.valid]):[[0,0,0]]),...rows('pair',ev.pair)]
 const events=ev.evidence.map(([v,s,m,q])=>[s,m,q,v.i,v.c,v.spans,+ev.found.includes(v)])
 const data=[[ev.final,addr.what,carrier],[ev.unit,addr.unit],[ev.eq,addr.eq],gating,events]
 return req(data)
}
function end(result){send({result,trace_sha:require('./sheet_drive.cjs').sha(src)})}
module.exports={decide,end}
