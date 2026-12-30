'use strict'
// Compare w*ln(1+1/a) with v*ln(1+1/b), positive safe counts <=2^21.
// Scaled lower sums are integers; rounding and tail estimates are outward.
function enclosure(a,w,bits){
 const D=1n<<bits,z=BigInt(2*a+1),z2=z*z
 let power=z,odd=1n,total=0n,extra=0n
 while(true){
    const denominator=power*odd
    if(denominator>4n*D)break
    total+=(2n*D)/denominator
    extra++
    power*=z2;odd+=2n
 }
 // Remaining scaled series < (1/2)/(1-1/9) < 1.
 return [BigInt(w)*total,BigInt(w)*(total+extra+1n)]
}
function cmp(a,w,b,v) {
 if(a===b)return Math.sign(w-v)
 if(w===v)return Math.sign(b-a)
 // 1/(a+1) < ln(1+1/a) < 1/a
 if(w*b>=v*(a+1))return 1
 if(w*(b+1)<=v*a)return -1
 for(let bits=48n;;bits*=2n){
    const [l,h]=enclosure(a,w,bits)
    const [L,H]=enclosure(b,v,bits)
    if(l>=H)return 1
    if(h<=L)return -1
 }
}
function optimize(start,p,q,C,K) {
 const x=start.slice()
 let moves=0
 for(;;){
   let i=0,j=-1
   for(let k=0;k<6;k++){
      if(cmp(x[k],q[k],x[i],q[i])>0)i=k
      if((x[k]-1)*C<p[k]*K)continue
      if(j===-1||cmp(x[k]-1,q[k],x[j]-1,q[j])<0)j=k
   }
   if(j<0||i===j||cmp(x[i],q[i],x[j]-1,q[j])<=0)return {x,moves}
   x[j]--;x[i]++;moves++
 }
}
module.exports={optimize,cmp}
