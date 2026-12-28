function makePacked32Multiply(){
 const B=1n<<32n,MASK=B-1n,U64=(1n<<64n)-1n;let maxIntermediate=0n,products=0;
 function check16(a){if(!Array.isArray(a)||a.length!==8)throw Error("limb_domain");for(let i=0;i<8;i++)if(!Number.isInteger(a[i])||a[i]<0||a[i]>=65536)throw Error("limb_domain");}
 const pack=a=>{check16(a);return Array.from({length:4},(_,i)=>BigInt(a[2*i])+(BigInt(a[2*i+1])<<16n));};
 const add64=(a,b)=>{const x=a+b;if(x>U64)throw Error("u64_overflow");if(x>maxIntermediate)maxIntermediate=x;return x;};
 const mul64=(a,b)=>{const x=a*b;products++;if(x>U64)throw Error("u64_overflow");if(x>maxIntermediate)maxIntermediate=x;return x;};
 function multiply(left,right){
  const a=pack(left),b=pack(right),r=Array(8).fill(0n);
  for(let i=0;i<4;i++){
   let carry=0n;
   for(let j=0;j<4;j++){
    const t=add64(add64(mul64(a[i],b[j]),r[i+j]),carry);
    r[i+j]=t&MASK;carry=t>>32n;
    if(carry>=B)throw Error("carry_invariant");
   }
   if(r[i+4]!==0n)throw Error("fresh_high_invariant");
   r[i+4]=carry;
  }
  if(r.slice(4).some(x=>x!==0n))throw Error("u128_overflow");
  return Array.from({length:8},(_,i)=>Number((r[Math.floor(i/2)]>>BigInt(16*(i%2)))&65535n));
 }
 return {multiply,maximum:()=>maxIntermediate,products:()=>products};
}
function verifyPacked32Multiply(){
 const impl=makePacked32Multiply(),MAX=(1n<<128n)-1n,checks=[];
 const ck=(name,ok)=>checks.push({name,passed:!!ok});
 const encode=n=>Array.from({length:8},(_,i)=>Number((n>>BigInt(16*i))&65535n));
 const decode=a=>a.reduceRight((v,x)=>v*65536n+BigInt(x),0n);
 const values=[0n,1n,2n,65535n,65536n,(1n<<32n)-1n,1n<<48n,(1n<<64n)-1n,1n<<64n,(1n<<90n)-1n,(1n<<124n)-1n,MAX];
 let valid=0,overflow=0;
 for(const a of values)for(const b of values){
  const left=encode(a),right=encode(b),before=JSON.stringify([left,right]),start=impl.products();let actual,error;
  try{actual=impl.multiply(left,right);}catch(e){error=e.message;}
  const expected=a*b,ok=expected<=MAX?(error===undefined&&decode(actual)===expected):error==="u128_overflow";
  if(expected<=MAX)valid++;else overflow++;
  ck("exact product "+a+" * "+b,ok&&impl.products()-start===16&&JSON.stringify([left,right])===before);
 }
 const invalid=[Array(8),[0,0,0,0,,0,0,0],[-1,0,0,0,0,0,0,0],[65536,0,0,0,0,0,0,0],[NaN,0,0,0,0,0,0,0],[Infinity,0,0,0,0,0,0,0],[0.5,0,0,0,0,0,0,0],[0,0,0,0,0,0,0]];
 for(const [i,input]of invalid.entries()){const start=impl.products();let error;try{impl.multiply(input,encode(1n));}catch(e){error=e.message;}ck("input reject "+i,error==="limb_domain"&&impl.products()===start);}
 ck("full unsigned64 boundary exercised",impl.maximum()===(1n<<64n)-1n);
 return {schema:"hepta.hia-packed32-multiply.reference.v1",passed:checks.every(x=>x.passed),checks:checks.length,failures:checks.filter(x=>!x.passed),results:checks,products:impl.products(),valid,overflow,maximum_u64_intermediate:impl.maximum().toString(),limb_products_per_attempt:16,prior_limb16_products_per_attempt:64,new_native_runs:0,new_compiler_calls:0,oracle:"Checked u64 scalar emulation uses BigInt; direct arbitrary-width multiplication supplies expected u128 value/overflow. No Number multiplication above its exact domain.",scope:"Candidate optimization of multiplication only; unchanged 8x16 external values; no speed or native equivalence claim."};
}
return {makePacked32Multiply,verifyPacked32Multiply};
