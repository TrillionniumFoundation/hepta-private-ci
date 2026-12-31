'use strict'
// This process has no answer channel and receives no candidate or supervision logs.
const fs=require('node:fs'),{createHash}=require('node:crypto')
const {arithmetic,sha}=require('./sheet_drive.cjs')
const {select,W}=require('./sheet_types.cjs')
const {observe}=require('./observe.cjs')
const {describe}=require('./sheet_terms.cjs'),{locate}=require('./sheet_parse.cjs')
const J=JSON.stringify,need=(ok,t)=>{if(!ok)throw Error(t)}
const digest=()=>createHash('sha256')
const out=x=>{const b=Buffer.from(J(x)+'\n');let n=0;while(n<b.length)n+=fs.writeSync(1,b,n,b.length-n)}
const input=fs.readFileSync(process.argv[2]),control=fs.readFileSync(process.argv[3]),gen=+process.argv[4]
need(sha(input)==='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2','train')
need(sha(control)==='cc7c07ee7ac3f15797204011edfb7b73906341527b15dff197ea129d94f14baf','g6')
const examples=input.toString().trimEnd().split('\n').map(s=>JSON.parse(s))
const names=Object.keys(W),w=structuredClone(W)
const taken=new Set(['what.4'])
w.what[4]-=4
// Fixed parent of the second requested audit. Never selected from observations.
if(gen===2){w.owner[9]+=4;w.use[6]-=4;taken.add('owner.9');taken.add('use.6')}
const base={...arithmetic(JSON.parse(control).weights),...arithmetic(w)}
function encode(ans){
 let r=0,c=0,last=-1
 for(const [i,j]of ans){
   need(i>=0&&i<30&&j>=0&&j<10&&i*10+j>last,'ordered')
   last=i*10+j;r|=1<<i;c|=1<<j
 }
 const pop=x=>{let n=0;while(x){x&=x-1;n++}return n}
 need(pop(r)*pop(c)===ans.length,'rectangle')
 return r*1024+c
}
const R=y=>Math.floor(y/1024),C=y=>y&1023
function decode(y){
 const z=[],r=R(y),c=C(y)
 for(let i=0;(1<<i)<=r;i++)if(r>>i&1)for(let j=0;j<10;j++)if(c>>j&1)z.push([i,j])
 return z
}
const bit=(a,v)=>(a&&v&a.m)?a.d:0
function top(scores){
 let best=0
 for(let i=1;i<scores.length;i++)if(scores[i]>scores[best])best=i
 return best
}
function ranks(F,k,a,b){
 let s=F.s[k],p=F.first[k]
 if(!s.length)return false
 let A=F.m[a.h],B=b?F.m[b.h]:A
 let old=s[p]+bit(a,A[p])+bit(b,B[p])
 for(let i=0;i<s.length;i++){
   if(i===p)continue
   let cur=s[i]+bit(a,A[i])+bit(b,B[i])
   if(cur>old||cur===old&&i<p)return true
 }
 return false
}
function greedy(entries,a,b){
 if(!entries.length)return false
 for(let i=0;i<entries.length;i++){
  let [s,m,t,p,c,x,used]=entries[i],z=bit(a,m)+bit(b,m)
  if(s+z<=0){if(used)return true;continue}
  if(used)continue
  let blocked=false
  for(let j=0;j<entries.length;j++){
   if(!entries[j][6])continue
   let [,m2,t2,p2,c2,x2]=entries[j],v=t2+bit(a,m2)+bit(b,m2)
   if(v<t+z||v===t+z&&(p2>p||p2===p&&(c2>c||c2===c&&j>i)))continue
   for(let q of x)if(x2.includes(q)){blocked=true;break}
   if(blocked)break
  }
  if(!blocked)return true
 }
 return false
}
function gate(F,a,b=null){
 if(a.h<4)return ranks(F,a.h,a,b)
 if(a.h===5)return greedy(F.evidence,a,b)
 for(const [s,m,ok]of F.tests[a.h])if(ok&&((s>0)!==(s+bit(a,m)+bit(b,m)>0)))return true
 return false
}
function profile(t,p,g,r,c){
 const {addr,q,ans,events,effective,gates}=observe(t,p,g,r,c)
 const s=[q.final,q.final,q.unit,q.eq],m=[addr.what,effective,addr.unit,addr.eq]
 const tests={4:gates[0],6:gates[1],7:gates[2]}
 return {y:encode(ans),s,m,first:s.map(top),tests,evidence:events,addr}
}
function raw(F,c,threshold){
 let h=Array(16).fill(0)
 for(let k=0;k<8;k++){
   const m=F.addr[names[k]]
   let some=0,every=4095,plus=0,minus=0
   for(let address of m){
    some|=address;every&=address
    let s=base[names[k]][address]
    if(s<=0&&s>-threshold)plus|=address
    if(s>0&&s<=threshold)minus|=address
   }
   if(k===4||k===6||k===7){h[2*k]=minus;h[2*k+1]=plus}
   else{
    let y=(k===0||k===2||k===3)?some&~every:some
    if(k===1&&!c.some(x=>x&128))y=0
    h[2*k]=h[2*k+1]=y
   }
 }
 return h
}
const family=[4,4,1,3,2,0,3,5] // earlier discrete outputs first
const single=[],all=[]
function add(a,b=null,kind=0){
 let g=a.g
 if(b&&a.h!==b.h)g={...g,[b.k]:b.g[b.k]}
 if(b&&a.h===b.h){
   const v=g[a.k].slice()
   for(let m=0;m<v.length;m++)if(m&b.m)v[m]+=b.d
   g={...g,[a.k]:v}
 }
 let cross=kind===2&&!(a.h===0&&b.h===1),swap=cross&&family[a.h]>family[b.h]
 all.push({a,b,g,kind,cross,left:swap?b:a,right:swap?a:b})
}
for(const [h,k]of names.entries())for(let i=0;i<12;i++)if(!taken.has(k+'.'+i))for(let d of [-4,4]){
 const v=base[k].slice()
 for(let m=0;m<v.length;m++)if(m>>i&1)v[m]+=d
 const z={k,h,i,d,m:1<<i,g:{...base,[k]:v},id:single.length,p:2*h+(d>0),hash:digest()}
 single.push(z);add(z)
}
const start=all.length
if(gen===1)for(let h=0;h<8;h++)for(let i=0;i<12;i++)for(let j=i+1;j<12;j++)for(let d of [-4,4])for(let e of [-4,4]){
 let a=single.find(x=>x.h===h&&x.i===i&&x.d===d),b=single.find(x=>x.h===h&&x.i===j&&x.d===e)
 if(a&&b)add(a,b,1)
}
const crossStart=all.length
for(let a of single)for(let b of single)if(a.id<b.id&&a.h!==b.h)add(a,b,2)
const N=all.length
const ops=single.map(({k,i,d})=>[k,i,d])
const links=all.map(({a,b})=>[a.id,b?.id??-1])
let verifyWinner=gen===1?all.findIndex(o=>o.a.id===41&&o.b?.id===106):-1
out(['plan',gen,ops,links,crossStart])
const tableCache=new Map(),baseHash=digest(),winnerHash=digest()
const log=Array.from({length:3},()=>({slots:0,history:0,reroute:0,actualChanges:0,sameChanges:0,
       directRerun:0,staleSecond:0,oldSilent:0,unseenSynergy:0,jointOnly:0,oldNoAddress:0,probeLoss:0}))
let turns=0
function state(n,w,prev,prior){
 let r=Array.from({length:n},(_,i)=>128*(R(prev)>>i&1)+64*(prior>>i&1))
 let c=Array.from({length:w},(_,j)=>128*(C(prev)>>j&1))
 return [r,c]
}
for(const [table,queries]of examples){
 const tab=sha(J(table))
 if(!tableCache.has(tab))tableCache.set(tab,[tableCache.size,describe(table)])
 const [label,t]=tableCache.get(tab),n=t.n,w=t.cols.length
 let prev=0,prior=0
 const latest=new Float64Array(N),earlier=new Int32Array(N)
 const codes=[],winner=[],solo=single.map(()=>[]),deltas=[]
 for(let text of queries){
   turns++
   const p=locate(t,text),[r,c]=state(n,w,prev,prior),F=profile(t,p,base,r,c),z=F.y
   need(z===encode(select(t,p,base,r,c)),'profile')
   codes.push(z)
   const broad=raw(F,c,4),eight=raw(F,c,8)
   const probes=single.map(a=>gate(F,a)?profile(t,p,a.g,r,c):F)
   const changed=[]
   for(let k=0;k<N;k++){
      const o=all[k],stat=log[o.kind],a=o.a,b=o.b
      stat.slots++
      let y,older=earlier[k],last=latest[k]
      let same=last===prev&&older===prior
      if(!same){
        stat.history++
        const [u,v]=state(n,w,last,older)
        y=encode(select(t,p,o.g,u,v))
      }else if(!b)y=probes[a.id].y
      else if(o.cross){
        const l=o.left,h=o.right
        const x=probes[l.id]
        if(x===F)y=probes[h.id].y
        else if(!gate(x,h))y=x.y
        else{stat.reroute++;y=encode(select(t,p,o.g,r,c))}
      }else if(gate(F,a,b)){
        stat.directRerun++;y=encode(select(t,p,o.g,r,c))
      }else y=z
      if(same&&b){
        const az=probes[a.id].y,bz=probes[b.id].y
        const left=!!(broad[a.p]&a.m),right=!!(broad[b.p]&b.m)
        if(y!==z){
           if(!left&&!right)stat.oldSilent++
           if(az===z&&bz===z)stat.jointOnly++
           if(probes[a.id]===F&&probes[b.id]===F)stat.unseenSynergy++
           if(o.kind===1)need((eight[a.p]&a.m)||(eight[b.p]&b.m),'same-head omission')
           else need(left||right,'dual silence')
        }
        if(left!==right&&y!==(left?az:bz))stat.staleSecond++
        if(o.kind===2&&(left||right)){
           const first=left?a:b,second=left?b:a,post=probes[first.id]
           if(y!==post.y){
             if(post===F){
               need(!!(broad[second.p]&second.m),'unchanged profile')
               stat.oldNoAddress++
             }else{
               const key=post.addr[second.k]
               // Check the actual footprint on the fresh one-edit profile.
               const active=second.h===4||second.h===6||second.h===7
               const allowed=key.some(m=>{
                  const s=base[second.k][m]
                  return !!(m&second.m)&&(!active||(second.d===4?s<=0&&s>-4:s>0&&s<=4))
               })
               const constant=([0,2,3].includes(second.h)&&key.every(m=>m&second.m))||
                    (second.h===1&&!c.some(x=>x&128))
               need(allowed&&!constant,'fresh omission')
               stat.probeLoss++
             }
           }
        }
      }
      if(y!==z){
        if(same){
          stat.sameChanges++
          need(y===encode(select(t,p,o.g,r,c)),'detached change')
        }
        changed.push(k,y);stat.actualChanges++
      }
      if(k===verifyWinner){
        const [u,v]=state(n,w,last,older)
        need(y===encode(select(t,p,o.g,u,v)),'full published pick')
        winner.push(decode(y))
      }
      if(k<start)solo[k].push(decode(y))
      earlier[k]=R(last);latest[k]=y
   }
   deltas.push(changed)
   prior=R(prev);prev=z
 }
 baseHash.update(J(codes.map(decode))+'\n')
 for(let j=0;j<single.length;j++)single[j].hash.update(J(solo[j])+'\n')
 if(gen===1)winnerHash.update(J(winner)+'\n')
 out(['session',label,parseInt(tab.slice(0,2),16)&1,codes,deltas])
}
out(['done',{turns,groups:tableCache.size,base:baseHash.digest('hex'),winner:gen===1?winnerHash.digest('hex'):null,log},
 single.map(s=>s.hash.digest('hex'))])
