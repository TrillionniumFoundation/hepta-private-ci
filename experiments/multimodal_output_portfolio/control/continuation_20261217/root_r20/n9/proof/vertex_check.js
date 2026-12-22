function rationalTools(){
 const abs=x=>x<0n?-x:x;
 function gcd(a,b){a=abs(a);b=abs(b);while(b){let z=a%b;a=b;b=z;}return a;}
 function F(a,b=1n){a=BigInt(a);b=BigInt(b);if(b<0n){a=-a;b=-b;}if(!b)throw Error("zero denominator");let g=gcd(a,b);return[a/g,b/g];}
 const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
 const mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]);
 const div=(a,b)=>F(a[0]*b[1],a[1]*b[0]);
 const square=a=>mul(a,a);
 const eq=(a,b)=>a[0]*b[1]===b[0]*a[1];
 const le=(a,b)=>a[0]*b[1]<=b[0]*a[1];
 const sum=xs=>xs.reduce(add,F(0));
 const pair=x=>x.map(String),value=x=>Number(x[0])/Number(x[1]);
 function words(hex){
  if(typeof hex!=="string"||hex.length%8||!/^[0-9a-f]+$/.test(hex))throw Error("whole F32 hex");
  const bytes=Uint8Array.from(hex.match(/../g).map(x=>parseInt(x,16))),dv=new DataView(bytes.buffer);
  const vals=[],exact=[];
  for(let i=0;i<bytes.length;i+=4){
   const word=dv.getUint32(i,true),v=dv.getFloat32(i,true),exponent=(word>>>23)&255;
   if(!Number.isFinite(v))throw Error("nonfinite F32");
   let m=BigInt(word&8388607),power=exponent===0?-149:exponent-127-23;
   if(exponent!==0)m+=1n<<23n;if(word>>>31)m=-m;
   exact.push(power<0?F(m,1n<<BigInt(-power)):F(m<<BigInt(power)));vals.push(v);
  }
  return{vals,exact};
 }
 return{F,add,sub,mul,div,square,eq,le,sum,pair,value,words};
}
function verifyConditionalLogoddsPolytope(){
 const{F,add,sub,mul,square,le,sum,pair,value}=rationalTools();
 const lower=[F(89,1000),F(89,1000),F(89,1000),F(91,250)];
 const upper=[F(139,500),F(139,500),F(139,500),F(13,20)];
 const derivative=[F(3,2),F(3,2),F(3,2),F(91,100)];
 let enumerated=0,feasible=0,maximum=F(0),maxVertex=null;const unique=new Set();
 for(let free=0;free<4;free++)for(let bits=0;bits<8;bits++){
  enumerated++;const w=Array(4),fixed=[];let digit=0;
  for(let i=0;i<4;i++)if(i!==free){w[i]=(bits&(1<<digit++))?upper[i]:lower[i];fixed.push(w[i]);}
  w[free]=sub(F(1),sum(fixed));
  if(!w.every((v,i)=>le(lower[i],v)&&le(v,upper[i])))continue;
  feasible++;unique.add(JSON.stringify(w.map(pair)));
  const term=sum(w.map((v,i)=>square(mul(v,derivative[i]))));
  if(le(maximum,term)){maximum=term;maxVertex=w;}
 }
 if(enumerated!==32||feasible!==12||unique.size!==12)throw Error("whole exact vertex inventory");
 const gradientSquared=add(F(9,4),maximum),L=F(33,20),drop=mul(L,F(7,25));
 if(!le(gradientSquared,square(L)))throw Error("global conditional derivative bound");
 const denom=mul(F(25,4),F(159,100)),pLower=F(16,175);
 if(!le(F(1,11),pLower)||!le(denom,F(159,16)))throw Error("count1 threshold contradiction");
 return {schema:"N9.independent-conditional-gradient-polytope-subllemma.v1",
  success:true,vertices_enumerated:enumerated,feasible_unique_vertices:unique.size,
  maximum_conditional_gradient_squared:pair(maximum),maximum_approx:value(maximum),
  maximizer:maxVertex.map(pair),full_gradient_squared_upper:pair(gradientSquared),
  Lipschitz_bound:pair(L),maximum_logodds_drop:pair(drop),
  probability_lower_conditional_on_transcendental_bounds:pair(pLower),
  scope:"Exact convex-quadratic maximum on claimed conditional-weight box/simplex. Transcendental box and exp bounds must still be independently established.",
  global_infeasibility_claimed:false,actual_model_calls:0,solver_calls:0};
}
