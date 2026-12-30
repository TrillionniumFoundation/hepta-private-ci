'use strict'
const check=(b,s)=>{if(!b)throw Error(s)}
function* parts(n,k,p=[]){
 if(k===1){yield [...p,n];return}
 for(let i=0;i<=n;i++)yield*parts(n-i,k-1,[...p,i])
}
function exercise(solve){
 let out={small:[],sharp:[],application:[],extreme:[],invalid:0}
 for(let K=1;K<=5;K++){
  const r={K,cases:0,completions:0,tightened:0,false_empirical_members:0,largest_gap_n:[0,1]}
  let N=K===5?4:6
  for(let n=1;n<=N;n++)for(let m=0;m<=n;m++)for(const k of parts(n-m,K)){
   const C=Array.from(parts(m,K),r=>k.map((v,i)=>v+r[i]))
   for(let d=1;d<=N+1;d++)for(const a of parts(d,K)){
    let lo=Infinity,hi=-Infinity
    for(const t of C){
      let z=0
      for(let j=0;j<K;j++)z+=Math.abs(t[j]*d-a[j]*n)
      lo=Math.min(lo,z/2);hi=Math.max(hi,z/2)
    }
    let x=solve(BigInt(n),k.map(BigInt),a.map(BigInt))
    check(x.lo===BigInt(lo)&&x.hi===BigInt(hi),'brute extremes')
    let gap=lo-Number(x.dc)
    if(gap*r.largest_gap_n[1]>d*r.largest_gap_n[0])r.largest_gap_n=[gap,d]
    r.cases++;r.completions+=C.length;r.tightened+=+(gap>0)
    r.false_empirical_members+=+(lo>0&&x.dc===0n)
   }
  }
  out.small.push(r)
 }
 for(let K=2;K<=64;K++){
  let r=Math.floor(K/2),n=1000003
  let a=Array(K).fill(BigInt(r));a[0]+=BigInt((n-r)*K)
  let x=solve(BigInt(n),Array(K).fill(0n),a)
  check((x.lo-x.dc)*BigInt(K)===BigInt(r*(K-r))*x.d,'sharp')
  out.sharp.push([K,n,r,x.lo,x.den])
 }
 for(let e of [32n,64n,128n,256n,512n,2048n]){
  let n=(1n<<e)-3n,d=3n*n+11n,k=[n/9n,n/6n,0n,1n],a=[d/7n,d/7n,d/7n,d-3n*(d/7n)]
  let x=solve(n,k,a)
  check(x.dc===n/6n*d-n*(d/7n)&&x.dc===x.lo,'bigint')
  out.extreme.push([e,x.nearest.map(z=>z.toString(2).length),x.den.toString(2).length])
 }
 for(let a of [[0n,[0n],[1n]],[1n,[],[]],[1n,[0n],[0n]],[2n,[0n,-1n],[1n,1n]],[1n,[0n],[1n,1n]],[1n,[2n],[1n]],[1n,[0n],[-2n]],[1,[0n],[1n]],[2n,[false],[2n]],[2n,[0n],[1.1]]]){
  let bad=false;try{solve(...a)}catch{bad=true}check(bad,'invalid');out.invalid++
 }
 return out
}
module.exports={exercise}
function cases(solve,train,held){
 const out=[]
 for(const key of ['joint','half','clear','target','source'])for(const world of [true,false]){
  function read(o){
   const q=o.comparisons['edited/initial'][key]
   return (world?[q.positive,q.equal,q.negative]:[q.won,o.results.edited.independent.all.n-q.won-q.lost,q.lost]).map(BigInt)
  }
  const sum=x=>x.reduce((a,b)=>a+b,0n)
  let a=read(train.scores),k=read(held.scores.dev),v=read(held.scores.test),t=read(held.scores.pooled)
  if(!t.every((z,i)=>z===k[i]+v[i]))throw Error('split')
  let x=solve(sum(t),k,a),observed=solve(sum(t),t,a).lo
  if(x.lo>observed||x.hi<observed)throw Error('distance')
  out.push({key,world,...x,observed})
 }
 return out
}
module.exports.cases=cases
if(require.main===module){
 const fs=require('node:fs'),path=require('node:path'),{createHash}=require('node:crypto')
 function read(p,h){
  let b=fs.readFileSync(path.join(__dirname,'../blocks',p))
  if(createHash('sha256').update(b).digest('hex')!==h)throw Error('source')
  return JSON.parse(b)
 }
 const {solve}=require('./completion_nearest.cjs')
 let r=exercise(solve)
 r.application=cases(solve,read('write_check.json','0e300f572a7590c0b8c6c4c47cda367c4b7b58723ebaa086b8c1431160862865'),read('locked_held/scores.json','0e095e28f197003d65b6471be323c5a5546093ecba2b3fd81d4a4200e76fe59e'))
 console.log(JSON.stringify(r,(k,v)=>typeof v==='bigint'?String(v):v,1))
}
