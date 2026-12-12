"use strict";
// Exact polynomial checks for two different relaxed controls with identical endpoints.
// Representation uses integer coefficients with a separate scaling denominator.
const demand=(v,msg)=>{if(!v)throw Error(msg);};
const add=(a,b)=>Array.from({length:Math.max(a.length,b.length)},(_,i)=>(a[i]||0n)+(b[i]||0n));
const scale=(v,k)=>v.map(x=>x*k);
const neg=v=>scale(v,-1n);
const deriv=v=>v.slice(1).map((x,i)=>x*BigInt(i+1));
const at=(v,t)=>v.reduceRight((s,w)=>s*t+w,0n);
function rationalFamily(){
 const phi=[0n,0n,1n,-2n,1n],den=8192n;
 const controls=new Set(),midpoints=new Set();
 for(let j=0n;j<=1024n;j++){
    const U=add([den/2n],scale(phi,j)),Y=neg(deriv(U));
    const c=add([den/2n],scale(add(phi,neg(deriv(deriv(phi)))),j));
    demand(add(deriv(U),Y).every(x=>x===0n)&&add(add(deriv(Y),U),neg(c)).every(x=>x===0n),"dynamics");
    for(const t of [0n,1n])demand(at(U,t)===den/2n&&at(Y,t)===0n,"endpoints");
    // Bernstein basis of degree four puts all c(t) between its coefficient bounds.
    const choose=(n,k)=>{let s=1n;for(let a=0;a<k;a++)s=s*BigInt(n-a)/BigInt(a+1);return s;};
    for(let k=0;k<=4;k++){
       let b=0n;
       for(let i=0;i<=k;i++)b+=c[i]*choose(k,i)*(12n/choose(4,i));
       demand(b>=0n&&b<=12n*den,"admissible control");
    }
    controls.add(c.join(","));
    midpoints.add(U.reduce((s,x,i)=>s+x*2n**BigInt(4-i),0n).toString());
 }
 return {controls:controls.size,distinctMidpoints:midpoints.size,endpoints:[.5,0,.5,0]};
}
function ambiguity(){
 // vectors in units sqrt(512*epsilon), represented as multiples of 1 and sqrt(3).
 const left=[0,0,1],right=[0,1,0],altLeft=[0,-1,2],altRight=[0,2,-1],c=[1,-1,-1];
 const norm=v=>1+v[0]**2+3*v[1]**2+3*v[2]**2;
 const combine=(x,y)=>c.map((v,j)=>v+x[j]+y[j]);
 const z=combine(left,right),q=combine(altLeft,altRight);
 demand(z.join()===q.join(),"consistency");
 for(const [a,b,omit] of [[left,altLeft,1],[right,altRight,2]]){
   demand(norm(b)===4*norm(a)&&a.every((v,i)=>i===omit||2*v===b[i]),"norm");
 }
 return {squaredScales:[[norm(left),norm(right),norm(z)],[norm(altLeft),norm(altRight),norm(q)]],
   equalReadings:true,distinctFields:left[1]!==altLeft[1]};
}
function run(){
 const scalar=rationalFamily(),twoBranches=ambiguity();
 const constantControl=[0,1].map(c=>c+(1-c)/Math.cosh(1));
 const inverseChecks=[];
 for(let k=1;k<=10;k++){
   const u=2**-k,utility=u*u/(Math.sqrt(1+u*u)+1);
   const recovered=Math.sqrt(utility*(utility+2));
   demand(Math.abs(recovered-u)<1e-14,"inverse");
   inverseChecks.push({u,utility,recovered});
 }
 // Check the shared-logit example using the highest-cost path; non-grid proof in THEORY.
 let min=Infinity;
 for(let k=0;k<=4096;k++){
   const x=2+k/1024;
   const d=Math.max((1+x)/2,(1+x)*(1+x*x)/(4*x));
   min=Math.min(min,d);
 }
 demand(min===15/8,"shared");
 return {scalar,constantControl,inverseChecks,twoBranches,sharedPathFactor:min,independentPathFactor:1.5};
}
module.exports=run;
if(require.main===module)console.log(JSON.stringify(run(),null,2));
