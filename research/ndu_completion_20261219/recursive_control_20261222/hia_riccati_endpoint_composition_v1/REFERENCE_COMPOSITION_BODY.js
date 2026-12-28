function makeRiccatiEndpoint(word){
 const Q=2**32,S=2**48,B=65536,limit=4*Q;
 const encode=x=>{if(!Number.isSafeInteger(x)||x<0)throw Error("scalar_domain");const a=[];for(let i=0;i<8;i++){a.push(x%B);x=Math.floor(x/B);}if(x)throw Error("scalar_overflow");return a;};
 const cmp=(a,b)=>{for(let i=7;i>=0;i--){if(a[i]<b[i])return -1;if(a[i]>b[i])return 1;}return 0;};
 const scalar=a=>{if(cmp(a,encode(limit))>0)throw Error("output_domain");let x=0;for(let i=7;i>=0;i--)x=x*B+a[i];return x;};
 function point(e,z,m){
  if(!Number.isSafeInteger(e)||e<S||2*e>=5*S)throw Error("exponent_domain");
  if(!Number.isInteger(m)||m<1||m>64)throw Error("mass_domain");
  if(!Number.isSafeInteger(z)||z<0||z>4*Q*m)throw Error("mean_domain");
  const multiply=(...xs)=>xs.map(encode).reduce((a,b)=>word.multiply(a,b));
  const n=multiply(4,e,z,Q),d=word.add(multiply(4,S,m,Q),multiply(e-S,z));
  const x=word.divide(n,d),floor=scalar(x.quotient);
  const ceil=scalar(x.remainder.some(v=>v!==0)?word.add(x.quotient,[1,0,0,0,0,0,0,0]):x.quotient);
  return {lower_raw:-ceil,upper_raw:-floor,numerator_limbs:n,denominator_limbs:d,remainder_limbs:x.remainder};
 }
 function enclose(eLo,eHi,zLower,zUpper,m){
  if(eLo>eHi||zLower<zUpper)throw Error("interval_order");
  const lower=point(eHi,zLower,m),upper=point(eLo,zUpper,m);
  return {lower_raw:lower.lower_raw,upper_raw:upper.upper_raw};
 }
 return {point,enclose};
}
function verifyRiccatiEndpoint(makeWord){
 const word=makeWord(),f=makeRiccatiEndpoint(word),checks=[],Q=1n<<32n,S=1n<<48n;
 const ck=(name,ok)=>checks.push({name,passed:!!ok});
 const decode=a=>a.reduceRight((v,x)=>v*65536n+BigInt(x),0n);
 const rational=(e,z,m)=>({n:4n*BigInt(e)*BigInt(z)*Q,d:4n*S*BigInt(m)*Q+(BigInt(e)-S)*BigInt(z)});
 const masses=[1,2,7,31,64],es=[Number(S),Number(S+1n),Number(2n*S),Number(5n*S/2n-1n)];
 let points=0,intervals=0;
 for(const m of masses){const cap=4n*Q*BigInt(m),zs=[0n,1n,Q,cap/3n,cap/2n,cap-1n,cap];
  for(const e of es)for(const z of zs){const r=f.point(e,Number(z),m),v=rational(e,z,m);ck("point "+m+"/"+e+"/"+z,BigInt(-r.upper_raw)===v.n/v.d&&BigInt(-r.lower_raw)===(v.n+v.d-1n)/v.d&&decode(r.numerator_limbs)===v.n&&decode(r.denominator_limbs)===v.d&&decode(r.remainder_limbs)===v.n%v.d&&r.lower_raw>=-Number(4n*Q)&&r.upper_raw<=0&&r.upper_raw-r.lower_raw<=1);points++;}
 }
 for(const m of [1,7,64]){const cap=4n*Q*BigInt(m),bands=[[0n,0n],[cap/4n,cap/2n],[cap-1n,cap]];
  for(const [zSmall,zLarge]of bands)for(const [eLo,eHi]of [[Number(S),Number(S)],[Number(S),Number(5n*S/2n-1n)],[Number(2n*S),Number(5n*S/2n-1n)]]){
   const r=f.enclose(eLo,eHi,Number(zLarge),Number(zSmall),m),eMid=Math.floor((eLo+eHi)/2),zMid=(zSmall+zLarge)/2n;
   let ok=r.lower_raw<=r.upper_raw;for(const e of [eLo,eMid,eHi])for(const z of [zSmall,zMid,zLarge]){const v=rational(e,z,m);ok=ok&&BigInt(r.lower_raw)*v.d<=-v.n&&-v.n<=BigInt(r.upper_raw)*v.d;}
   ck("cross-monotone interval "+m+"/"+zSmall+"/"+zLarge+"/"+eLo+"/"+eHi,ok);intervals++;
  }
 }
 const bad=[["exponent_domain",()=>f.point(Number(S-1n),0,1)],["exponent_domain",()=>f.point(Number(5n*S/2n),0,1)],["mass_domain",()=>f.point(Number(S),0,0)],["mass_domain",()=>f.point(Number(S),0,65)],["mass_domain",()=>f.point(Number(S),0,1.5)],["mean_domain",()=>f.point(Number(S),-1,1)],["mean_domain",()=>f.point(Number(S),Number(4n*Q+1n),1)],["interval_order",()=>f.enclose(Number(S+1n),Number(S),0,0,1)]];
 for(const [wanted,run]of bad){let got;try{run();}catch(e){got=e.message;}ck("domain reject "+wanted,got===wanted);}
 return {schema:"hepta.hia-riccati-endpoint-composition.reference.v2",passed:checks.every(x=>x.passed),checks:checks.length,failures:checks.filter(x=>!x.passed),results:checks,points,intervals,domain_rejections:bad.length,primitive_regressions_rerun:0,native_HIA_runs:0,native_Rust_runs:0,model_runs:0,scope:"New bounded primitive composition, BigInt oracle; uniform mass<=64. Counted-law weighted mean must first be outward enclosed and then use mass=1."};
}
return {makeRiccatiEndpoint,verifyRiccatiEndpoint};
