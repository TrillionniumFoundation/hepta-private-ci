function makeWord128Reference(){
 const B=65536,N=8;let maximumColumn=0;
 const zero=()=>Array(N).fill(0);
 function valid(a){if(!Array.isArray(a)||a.length!==N)throw Error("invalid_limb");for(let i=0;i<N;i++){const x=a[i];if(!Number.isInteger(x)||x<0||x>=B)throw Error("invalid_limb");}}
 function cmp(a,b){for(let i=N-1;i>=0;i--){if(a[i]<b[i])return-1;if(a[i]>b[i])return 1;}return 0;}
 function add(a,b){valid(a);valid(b);const c=zero();let carry=0;for(let i=0;i<N;i++){const t=a[i]+b[i]+carry;c[i]=t%B;carry=Math.floor(t/B);}if(carry)throw Error("overflow");return c;}
 function subtract(a,b){if(cmp(a,b)<0)throw Error("negative_subtraction");const c=zero();let borrow=0;for(let i=0;i<N;i++){let t=a[i]-b[i]-borrow;borrow=t<0?1:0;if(borrow)t+=B;c[i]=t;}if(borrow)throw Error("borrow_invariant");return c;}
 function multiply(a,b){valid(a);valid(b);const c=Array(16).fill(0);let carry=0;
  for(let k=0;k<16;k++){let t=carry;for(let i=Math.max(0,k-7);i<=Math.min(7,k);i++)t+=a[i]*b[k-i];
   if(!Number.isInteger(t)||t>=2**35)throw Error("column_invariant");maximumColumn=Math.max(maximumColumn,t);c[k]=t%B;carry=Math.floor(t/B);
  }
  if(carry||c.slice(N).some(x=>x!==0))throw Error("overflow");return c.slice(0,N);
 }
 function shiftBit(a,bit){const c=zero();let carry=bit;for(let i=0;i<N;i++){const t=2*a[i]+carry;c[i]=t%B;carry=Math.floor(t/B);}if(carry)throw Error("shift_overflow");return c;}
 function divide(n,d){valid(n);valid(d);if(d.every(x=>x===0))throw Error("division_by_zero");
  if(d[7]!==0||d[6]!==0||d[5]>=1024)throw Error("denominator_domain");
  let remainder=zero();const quotient=zero();
  for(let k=127;k>=0;k--){const bit=Math.floor(n[Math.floor(k/16)]/2**(k%16))%2;remainder=shiftBit(remainder,bit);
   if(cmp(remainder,d)>=0){remainder=subtract(remainder,d);quotient[Math.floor(k/16)]+=2**(k%16);}
  }
  if(cmp(remainder,d)>=0)throw Error("remainder_invariant");return{quotient,remainder};
 }
 function ceilDivide(n,d){const x=divide(n,d);return x.remainder.some(v=>v!==0)?add(x.quotient,[1,0,0,0,0,0,0,0]):x.quotient;}
 return{add,multiply,divide,ceilDivide,validate:valid,maximumColumn:()=>maximumColumn};
}
function verifyWord128Reference(){
 const word=makeWord128Reference(),B=65536n,MAX=(1n<<128n)-1n;
 function encode(n){if(n<0n||n>MAX)throw Error("oracle_input");const a=[];for(let i=0;i<8;i++){a.push(Number(n%B));n/=B;}return a;}
 function decode(a){return a.reduceRight((n,x)=>n*B+BigInt(x),0n);}
 const checks=[];const check=(name,passed)=>checks.push({name,passed:!!passed});
 const values=[0n,1n,2n,65535n,65536n,(1n<<32n)-1n,1n<<48n,(1n<<64n)-1n,1n<<64n,(1n<<90n)-1n,(1n<<124n)-1n,MAX];
 for(const a of values)for(const b of values){
  let result,error;try{result=decode(word.multiply(encode(a),encode(b)));}catch(e){error=String(e);}
  check("multiply "+a+" "+b,a*b<=MAX?result===a*b:error==="Error: overflow");
  let sum,addError;try{sum=decode(word.add(encode(a),encode(b)));}catch(e){addError=String(e);}
  check("add "+a+" "+b,a+b<=MAX?sum===a+b:addError==="Error: overflow");
 }
 const denominators=[1n,2n,65535n,65536n,65537n,1n<<38n,40n*(1n<<38n),(1n<<64n)-1n,(1n<<88n)-1n,(1n<<90n)-1n];
 for(const n of values)for(const d of denominators){
  const x=word.divide(encode(n),encode(d)),q=decode(x.quotient),r=decode(x.remainder),ceil=decode(word.ceilDivide(encode(n),encode(d)));
  check("division "+n+" "+d,q===n/d&&r===n%d&&q*d+r===n&&r<d);
  check("ceil "+n+" "+d,ceil===(n+d-1n)/d);
 }
 const invalids=[["division_by_zero",()=>word.divide(encode(1n),encode(0n))],["denominator_domain",()=>word.divide(encode(MAX),encode(1n<<90n))],["invalid_limb",()=>word.add([-1,0,0,0,0,0,0,0],encode(0n))],["invalid_limb",()=>word.multiply([65536,0,0,0,0,0,0,0],encode(1n))],["invalid_limb",()=>word.divide([0,0,0,0,0,0,0],encode(1n))],["invalid_limb",()=>word.add([0.5,0,0,0,0,0,0,0],encode(0n))],["invalid_limb",()=>word.add(Array(8),encode(0n))],["invalid_limb",()=>word.multiply([0,0,0,0,,0,0,0],encode(1n))],["invalid_limb",()=>word.divide([NaN,0,0,0,0,0,0,0],encode(1n))],["invalid_limb",()=>word.ceilDivide([Infinity,0,0,0,0,0,0,0],encode(1n))]];
 for(const [label,invoke] of invalids){let error;try{invoke();}catch(e){error=String(e);}check("reject "+label,error==="Error: "+label);}
 check("observed column below proved signed64 bound",word.maximumColumn()<2**35);
 return{schema:"hepta.ndu-word128-reference.v2",passed:checks.every(x=>x.passed),checks:checks.length,failures:checks.filter(x=>!x.passed),results:checks,multiply_pairs:144,add_pairs:144,division_pairs:120,ceil_pairs:120,domain_rejections:10,maximum_column_observed:word.maximumColumn(),proved_column_upper_exclusive:2**35,oracle:"JavaScript BigInt used only by test encoding/decoding/comparison; primitive bodies use exact bounded integer Number operations.",native_HIA_executions:0,native_Rust_executions:0,model_executions:0,scope:"Independent bounded-limb arithmetic reference and proof preparation. No HIA backend support or performance claim."};
}
return verifyWord128Reference();
