'use strict'
// Reversible bounded updates for independent 16-bit nested triples.
// Invertibility needs the delta, the age policy and the retained journal.
const K=65535,N=64
function need(v,s){if(!v)throw new RangeError(s)}
const make=(n,f)=>Array.from({length:n},(_,i)=>f(i))
const valid=(v,n)=>Array.isArray(v)&&v.length===n&&make(n,i=>i in v).every(Boolean)
const check=(t)=>{
  need(valid(t,3)&&t.every(Number.isSafeInteger)&&K>=t[0]&&t[0]>=t[1]&&t[1]>=t[2]&&t[2]>=0,'triple')
}
function table(T){need(valid(T,N),'table');T.forEach(check)}
const blank=()=>make(N,()=>[0,0,0])
const ageOK=x=>Number.isInteger(x)&&0<=x&&x<=16
const same=(a,b)=>a.every((x,j)=>x===b[j])
function choose(n,k){
  if(k===1)return n
  if(k===2)return n*(n-1)/2
  need(k===3,'rank')
  return n*(n-1)*(n-2)/6
}
// The high words are known from after - delta. Tied high words have
// decreasing (not necessarily distinct) low words and a combinatorial rank.
function codec(q,dn,age,k,low,rank){
  check(q)
  need(ageOK(age)&&ageOK(k)&&age<=k,'shift')
  const M=2**k,encode=low!==null
  need(q[0]*M<=K&&q[0]+dn<=K,'high words')
  const first=k>age?Math.max(0,(K-dn+1)*M/2-q[0]*M):0
  need(first<M,'nonminimal shift')
  if(!encode)need(Number.isSafeInteger(rank)&&rank>=0,'residue')
  let size=1,code=0
  const recovered=[]
  for(let i=0;i<3;){
    let j=i+1
    while(j<3&&q[j]===q[i])j++
    const length=j-i,offset=choose((i?0:first)+length-1,length)
    const radix=choose(M+length-1,length)-offset
    if(encode){
      let local=-offset
      for(let h=i;h<j;h++)local+=choose(low[h]+j-h-1,j-h)
      need(0<=local&&local<radix,'low words')
      code+=size*local
    }else{
      let t=rank%radix+offset
      rank=Math.floor(rank/radix)
      let top=M-1
      for(let h=i;h<j;h++){
        let l=0,r=top
        while(l<r){
          const mid=Math.ceil((l+r)/2)
          if(choose(mid+j-h-1,j-h)<=t)l=mid
          else r=mid-1
        }
        t-=choose(l+j-h-1,j-h)
        recovered.push(l)
        top=l
      }
      need(t===0,'unrank')
    }
    size*=radix
    i=j
  }
  need(Number.isSafeInteger(size)&&size>0&&size<=2**48,'size')
  if(!encode)need(rank===0,'unused code')
  let bits=0
  while(2**bits<size)bits++
  return {code,recovered,size,bits}
}
function pack(old,delta,age=0){
  check(old);check(delta);need(ageOK(age),'age')
  let k=age
  while(Math.floor(old[0]/2**k)+delta[0]>K)k++
  const M=2**k,kept=old.map(v=>Math.floor(v/M))
  const {code,size,bits}=codec(kept,delta[0],age,k,old.map(x=>x%M),null)
  const after=kept.map((x,i)=>x+delta[i])
  check(after)
  return {shift:k,residue:code,bits,possibilities:size,kept,after}
}
function unpack(after,delta,age,token){
  check(after);check(delta)
  const {shift:k,residue}=token
  const q=after.map((v,i)=>v-delta[i])
  const {recovered}=codec(q,delta[0],age,k,null,residue)
  const old=q.map((x,i)=>x*2**k+recovered[i])
  const f=pack(old,delta,age)
  need(f.shift===k&&f.residue===residue&&same(f.after,after),'inverse')
  return old
}
// A serial logical bank. A revision is consumed on BOTH commit and undo.
// Stage the entire image before exposing it. No persistent device transaction
// semantics, no downstream event, loss or calibration rewinds are implied.
function bank(initial=blank()){
  table(initial)
  let state=initial.map(r=>r.slice()),revision=0
  const frames=[]
  const snapshot=()=>({revision,rows:state.map(r=>r.slice())})
  const lease=v=>need(v===revision&&Number.isSafeInteger(v+1),'revision')
  function apply(expected,delta,age=0,fault=-1){
    lease(expected);table(delta);need(Number.isInteger(fault)&&fault>=-1&&fault<N,'fault')
    const rows=delta.map((v,i)=>pack(state[i],v,age))
    const pending=[]
    for(let i=0;i<N;i++){
      pending.push(rows[i].after.slice())
      need(i!==fault,'aborted before publish')
    }
    const stats={id:revision+1,age,shiftBits:5*N,residueBits:0,naiveBits:0,compacted:0,forced:0}
    const journal=rows.map(({shift,residue,bits},i)=>{
      stats.residueBits+=bits
      stats.naiveBits+=3*shift
      stats.compacted+=Number(shift>0)
      stats.forced+=Number(shift>age)
      return {shift,residue,delta:delta[i].slice()}
    })
    frames.push({id:stats.id,age,journal})
    state=pending;revision++
    return stats
  }
  function undo(expected,id){
    lease(expected)
    const head=frames.at(-1)
    need(head&&head.id===id,'order')
    const pending=head.journal.map((r,i)=>unpack(state[i],r.delta,head.age,r))
    frames.pop();state=pending
    return ++revision
  }
  return {snapshot,apply,undo}
}
module.exports={K,N,check,table,blank,pack,unpack,bank}
