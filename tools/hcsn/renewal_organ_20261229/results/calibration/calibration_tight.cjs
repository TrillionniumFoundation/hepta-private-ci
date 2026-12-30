function check(x,s){if(!x)throw Error(s)}
const sum=v=>v.reduce((a,b)=>a+b,0n)
const min=(a,b)=>a<b?a:b
const max=(a,b)=>a>b?a:b
function domain(l,q,e,s){
 const k=l.length
 check(Array.isArray(l)&&Array.isArray(q)&&q.length===k&&k>=1&&k<=16,'dimension')
 check([s,e,...l,...q].every(x=>typeof x==='bigint'&&x>=0n)&&s>0n&&e<=s,'nonnegative')
 check(sum(q)===s&&sum(l)<=s,'mass')
}
function bounds(l,q,e,s){
 domain(l,q,e,s)
 const k=l.length,end=(1<<k)-1,m=s-sum(l)
 const d=sum(l.map((v,i)=>max(0n,v-q[i])))
 const coarse=min(s,e+m+d)
 let high=0n,mask=0,u=0n,v=0n,prior=0
 for(let j=1;j<=end;j++){
  const next=j^(j>>1),diff=next^prior,idx=31-Math.clz32(diff),sign=(next&diff)?1n:-1n
  u+=sign*l[idx];v+=sign*q[idx];prior=next
  if(next===end)continue
  const candidate=min(s,u+m+e)-v
  if(candidate>high){high=candidate;mask=next}
 }
 const witness=l.slice()
 if(mask){
  const i=31-Math.clz32(mask)
  witness[i]+=m
  let left=e
  for(let j=0;j<k;j++)if(!(mask&(1<<j))){
   const move=min(left,witness[j])
   witness[i]+=move;witness[j]-=move;left-=move
  }
 }else witness[0]+=m
 check(sum(witness)===s&&sum(witness.map((p,i)=>max(0n,l[i]-p)))<=e,'witness feasibility')
 check(sum(witness.map((p,i)=>max(0n,p-q[i])))===high&&high<=coarse,'witness value')
 return {low:max(0n,d-e),high,mask,witness,coarse,d,missing:m,member:d<=e}
}
function robust(l,g,e,s){
 check(Array.isArray(g)&&g.length===l.length&&g.every(x=>typeof x==='bigint'),'payoff')
 const indices=g.map((_,i)=>i).sort((a,b)=>g[a]>g[b]?-1:g[a]===g[b]?a-b:1)
 const i=indices.at(-1),witness=l.slice()
 witness[i]+=s-sum(l)
 domain(l,witness,e,s)
 let left=e
 for(const j of indices){
  if(g[j]===g[i]||!left)break
  const move=min(left,witness[j]);left-=move
  witness[j]-=move;witness[i]+=move
 }
 check(sum(witness.map((p,j)=>max(0n,l[j]-p)))<=e,'robust witness')
 return {numerator:sum(g.map((v,j)=>witness[j]*v)),denominator:s,witness}
}
function vectors(n,k){
 const out=[]
 function draw(t,p){
  if(p.length===k-1){out.push([...p,t]);return}
  for(let j=0;j<=t;j++)draw(t-j,[...p,j])
 }
 draw(n,[]);return out
}
function enumerate(){
 let cases=0,candidates=0,strict=0,widest=[0,1],example=null,linear=0
 const dist=(a,b)=>a.reduce((u,x,i)=>u+Math.max(0,x-b[i]),0)
 for(let k=1;k<=4;k++)for(let n=1;n<=6;n++){
  const V=vectors(n,k)
  const maps=V.map(q=>q.map(BigInt))
  const distances=V.map(q=>V.map(p=>dist(p,q)))
  for(const partial of vectors(n,k+1)){
   const l=partial.slice(0,k),L=l.map(BigInt),m=partial[k]
   const gap=V.map(p=>dist(l,p))
   const g=[-2,3,-1,5].slice(0,k)
   const cost=V.map(p=>p.reduce((s,x,i)=>s+x*g[i],0))
   for(let e=0;e<=n;e++){
    const eligible=gap.flatMap((v,i)=>v<=e?[i]:[])
    const want=Math.min(...eligible.map(i=>cost[i]))
    const actual=robust(L,g.map(BigInt),BigInt(e),BigInt(n))
    check(Number(actual.numerator)===want,'min payoff')
    linear++
    for(let z=0;z<V.length;z++){
     const q=V[z],d=distances[z]
     let lo=n+1,hi=-1
     for(let i of eligible){lo=Math.min(lo,d[i]);hi=Math.max(hi,d[i])}
     const ans=bounds(L,maps[z],BigInt(e),BigInt(n))
     check(Number(ans.high)===hi&&Number(ans.low)===lo,'range')
     const delta=Number(ans.coarse)-hi
     cases++;candidates+=eligible.length
     if(delta>0)strict++
     if(k>=2&&m<n&&delta*widest[1]>n*widest[0]){
      widest=[delta,n];example={l,q,e,n,lo,hi,coarse:Number(ans.coarse)}
     }
    }
   }
  }
 }
 return {cases,candidates,strict,widest,example,linear}
}
const S=1n<<32n,H=1n<<80n,F=(1n<<128n)-1n,N=(1n<<63n)-1n,R=(1n<<31n)-1n
function ceil(a,b){return (a+b-1n)/b}
function ceilroot(a,b){
 let u=0n,v=1n
 while(v*v*b<a)v*=2n
 while(u<v){const m=(u+v)>>1n;if(m*m*b>=a)v=m;else u=m+1n}
 check(u*u*b>=a&&(u===0n||(u-1n)*(u-1n)*b<a),'root')
 return u
}
function atanh(x,y){
 check(x>=0n&&3n*x<=y&&y>0n,'normalization')
 const x2=x*x,y2=y*y
 let a=x,b=y,h=0n,l=0n
 for(let j=1n;j<49n;j+=2n){
  const n=2n*a*H,d=j*b
  l+=n/d;h+=ceil(n,d)
  a*=x2;b*=y2
 }
 return [l,h+ceil(2n*a*y2*H,49n*b*(y2-x2))]
}
const ln2=atanh(1n,3n)
function oldLog(){
 let a=0n,b=1n
 for(let i=1n;i<=15n;i+=2n){
  const d=i*3n**i
  a=a*d+2n*b;b*=d
 }
 const den=68n*3n**17n
 return [a*den+b*9n,b*den]
}
const [oldA,oldB]=oldLog()
function radius(k,r,n,x,y){
 check([k,r,n,x,y].every(t=>typeof t==='bigint'),'integer')
 check(1n<=k&&k<=16n&&1n<=r&&r<=R&&0n<=n&&n<=N&&0n<x&&x<y&&y<=F,'range')
 if(!n)return {old:S,hi:S,lo:S,power:null}
 const a=(1n<<k)*r*n*(n+1n)*y
 let t=0n,b=x
 while(2n*b<=a){t++;b*=2n}
 const j=t+BigInt(a>b)
 check((x<<(j-1n))<a&&a<=(x<<j),'exponent')
 const [low,high]=atanh(a-b,a+b)
 const upper=t*ln2[1]+high,lower=t*ln2[0]+low
 check(upper*oldB<=oldA*j*H,'narrower')
 const old=min(S,ceilroot(oldA*j*S*S,2n*n*oldB))
 const hi=min(S,ceilroot(upper*S*S,2n*n*H))
 const lo=min(S,ceilroot(lower*S*S,2n*n*H))
 check(lo<=hi&&hi<=old,'interval')
 return {old,hi,lo,power:j}
}
function compare(){
 let checked=0,narrowed=0,tied=0,wide=0,peak=0n,sample
 for(let k of [1n,2n,3n,16n])for(let r of [1n,37n,R])
 for(let n of [0n,1n,2n,7n,17n,64n,1000n,23385n,1n<<40n,N])
 for(let [x,y]of [[1n,2n],[1n,20n],[1n,F],[F-1n,F]]){
  let v=radius(k,r,n,x,y)
  checked++;narrowed+=v.old>v.hi;tied+=v.lo===v.hi;wide+=v.hi===S
  if(v.old-v.hi>peak){peak=v.old-v.hi;sample={k,r,n,x,y,...v}}
 }
 return {checked,narrowed,tied,wide,peak,sample}
}
function large(){
 const s=(1n<<128n)-3n
 const inputs=[]
 for(let i=0;i<=16;i++){
  const v=Array.from({length:16},(_,k)=>k<i?(s/16n):0n)
  const q=Array.from({length:16},(_,k)=>(k===1?s/2n:k===15?s-s/2n:0n))
  const eps=(s*BigInt(i))/48n
  const x=bounds(v,q,eps,s)
  let exact=0n
  // Use the complement formula and binary recursion independent of the Gray order.
  function branch(k,yes,no,inside=0){
   if(k===16){if(inside>0&&inside<16)exact=max(exact,min(yes,yes-no+eps));return}
   branch(k+1,yes+q[k],no+v[k],inside+1)
   branch(k+1,yes,no,inside)
  }
  branch(0,0n,0n)
  check(exact===x.high,'subset')
  inputs.push([i,x.high,x.coarse])
 }
 return {s,inputs}
}
function stress(src){
 const x=src.scores.comparisons['edited/initial'].joint
 const n=BigInt(src.scores.results.edited.independent.all.n)
 check(n===23385n&&x.lost===0&&x.won===97&&x.negative===0&&x.worlds===168&&x.positive===46,'source')
 const out=[]
 for(const [level,num,pos]of [['row',n,BigInt(x.won)],['world_sign',BigInt(x.worlds),BigInt(x.positive)]]){
  for(const locked of [false,true])for(const rows of [1n,15n]){
   const k=locked?2n:3n,r=radius(k,rows,num,1n,20n)
   const q=locked?[num-pos,pos]:[0n,num-pos,pos],g=locked?[0n,1n]:[-1n,0n,1n]
   function impact(y){
    const v=robust(q.map(a=>a*S),g,num*y,num*S)
    return {value:v.numerator,total:v.denominator,sign:v.numerator>0n?1:v.numerator<0n?-1:0}
   }
   out.push({level,num,pos,locked,rows,k,r,old:impact(r.old),tight:impact(r.hi)})
  }
 }
 return out
}
function result(source){
 let coarse=compare(),grid=enumerate(),big=large(),probe=stress(source)
 const guard=[()=>bounds([],[],1n,2n),()=>bounds([0n],[1n],1n,2n),()=>bounds([0n,0n],[1n,1n],3n,2n),
  ()=>robust([1n,2n],[0n,1n],0n,2n),()=>radius(0n,1n,1n,1n,2n),()=>radius(17n,1n,0n,1n,2n),
  ()=>radius(2n,1n,1n,0n,2n),()=>radius(2n,1n,1n,2n,2n),()=>radius(2n,1n,1n,1n,1n<<128n),
  ()=>radius(2n,1n,1n,1,2n)]
 let refused=0
 for(let call of guard)try{call()}catch(e){refused++}
 check(refused===guard.length,'negative test')
 return {version:1,scale:S,denominator_log:H,coarse,grid,big,probe,refused,verified_sampling:false,production:false}
}
function report(s){return JSON.stringify(result(s),(k,v)=>typeof v==='bigint'?String(v):v,1)+'\n'}

const fs=require('node:fs'),crypto=require('node:crypto')
const raw=fs.readFileSync(__dirname+'/../blocks/write_check.json')
check(crypto.createHash('sha256').update(raw).digest('hex')==='0e300f572a7590c0b8c6c4c47cda367c4b7b58723ebaa086b8c1431160862865','source hash')
const data=report(JSON.parse(raw.toString('utf8')))
check(data===fs.readFileSync(__dirname+'/calibration_tight.json','utf8'),'record')
process.stdout.write(data)
