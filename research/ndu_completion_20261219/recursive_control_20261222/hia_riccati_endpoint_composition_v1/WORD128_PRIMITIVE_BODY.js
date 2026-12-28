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
return makeWord128Reference;
