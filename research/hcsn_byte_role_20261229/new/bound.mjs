function lowerBound() {
 const Q=1n<<27n, R=1n<<52n
 const near=(n,d)=>(n+d/2n)/d
 const residual=(x,lambda)=>x-near(x*lambda,Q)
 let prev=Array(385),paths=Array(385)
 for(let i=1;i<=384;i++){
  const p=BigInt(i)
  prev[i]=R
  paths[i]=[i]
 }
 let edges=0
 for(let k=1;k<=6;k++){
   const out=Array(385),next=Array(385)
   for(let i=1;i<=384;i++)for(let j=1;j<=i;j++){
    const p=BigInt(i),n=BigInt(j)
    const gain=near((7n*Q/8n)*(p-n),p)
    const lam=near(n*gain*Q,n*gain+Q)
    const val=residual(prev[j],lam)
    if(!out[i]||val<out[i]){out[i]=val;next[i]=[i,...paths[j]]}
    edges++
   }
   prev=out;paths=next
 }
 for(let i=1;i<=384;i++){const p=BigInt(i);prev[i]=residual(prev[i],near(3n*p*Q,3n*p+4n))}
 let best=1
 for(let i=2;i<=384;i++)if(prev[i]<prev[best])best=i
 const min=prev[best],mass=min/256n
 return {edges,minimum:String(min),relaxed_path:paths[best],per_byte:String(mass),cdf_only_log:Math.log1p(8/Number(mass)),
         masked_q52_vs_q27_log:Math.log1p(11.5/Number(mass))+Math.log1p(11.5*1023/Number(R))}
}
const bound=lowerBound()
if(bound.minimum!=='7499'||bound.per_byte!=='29'||bound.edges!==443520)throw Error('relaxation')
console.log(JSON.stringify(bound))
