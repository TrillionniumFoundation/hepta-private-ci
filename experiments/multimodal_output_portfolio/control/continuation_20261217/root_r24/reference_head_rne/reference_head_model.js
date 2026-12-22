function makeBinary32Implementation() {
  "use strict";
  const U64=(1n<<64n)-1n, SIGN=0x80000000;
  const bitLength=n=>n===0n?0:n.toString(2).length;
  function bounded(n){if(n<0n||n>U64)throw Error("InternalU64");return n;}
  function shift(n,s){if(!Number.isInteger(s)||s<0||s>=64)throw Error("InternalShift");return bounded(n<<BigInt(s));}
  function parts(w){if(!Number.isInteger(w)||w<0||w>0xffffffff)throw Error("WordRange");const f=(w>>>23)&255;if(f===255)throw Error("NonFinite");return {s:(w>>>31)!==0,m:BigInt((w&0x7fffff)+(f?0x800000:0)),e:f?f-150:-149};}
  function rightEven(n,s){if(s===0)return n;if(s>64)return 0n;if(s===64)return n>(1n<<63n)?1n:0n;const q=n>>BigInt(s),r=n&((1n<<BigInt(s))-1n),h=1n<<BigInt(s-1);return q+(r>h||(r===h&&(q&1n)!==0n)?1n:0n);}
  function encode(s,n,e){bounded(n);const sign=s?SIGN:0;if(n===0n)return sign;const top=bitLength(n)-1;let p=top+e;if(p>127)throw Error("Overflow");if(p>=-126){let m=top>23?rightEven(n,top-23):shift(n,23-top);if(m===(1n<<24n)){m>>=1n;p++;if(p>127)throw Error("Overflow");}return (sign|((p+127)<<23)|(Number(m)&0x7fffff))>>>0;}const t=-149-e,m=t>0?rightEven(n,t):shift(n,-t);if(m>(1n<<23n))throw Error("InternalSubnormal");return (sign|Number(m))>>>0;}
  function add(a,b){const x=parts(a),y=parts(b);if(x.m===0n&&y.m===0n)return x.s&&y.s?SIGN:0;if(x.m===0n)return b;if(y.m===0n)return a;if(x.e-y.e>32)return a;if(y.e-x.e>32)return b;const e=Math.min(x.e,y.e),aa=shift(x.m,x.e-e),bb=shift(y.m,y.e-e),n=(x.s?-aa:aa)+(y.s?-bb:bb);if(n<=-(1n<<63n)||n>=(1n<<63n))throw Error("InternalI64");return encode(n<0n,n<0n?-n:n,e);}
  function mul(a,b){const x=parts(a),y=parts(b);return encode(x.s!==y.s,bounded(x.m*y.m),x.e+y.e);}
  function ratio(n,d){bounded(n);bounded(d);if(d===0n)throw Error("InternalDivide");const q=n/d,r=n%d,c=d-r;return q+(r>c||(r===c&&(q&1n)!==0n)?1n:0n);}
  function div(a,b){const x=parts(a),y=parts(b);if(y.m===0n)throw Error("DivisionByZero");const s=x.s!==y.s;if(x.m===0n)return s?SIGN:0;let k=bitLength(x.m)-bitLength(y.m);if(k>=0?x.m<shift(y.m,k):shift(x.m,-k)<y.m)k--;const p=k+x.e-y.e;if(p>127)throw Error("Overflow");if(p>=-126)return encode(s,ratio(shift(x.m,23-k),y.m),p-23);const t=x.e-y.e+149;let n,d;if(t>=0){n=shift(x.m,t);d=y.m;}else{const r=-t;if(r>24)return s?SIGN:0;n=x.m;d=shift(y.m,r);}return encode(s,ratio(n,d),-149);}
  function binary(op,a,b){if(op==="add")return add(a,b);if(op==="mul")return mul(a,b);if(op==="div")return div(a,b);throw Error("UnknownOperation");}
  function rWord(x){parts(x);if((x&0x7fffffff)>0x3f900000)throw Error("OutOfDomain");const t=mul(x,x),p=add(0x41d80000,t),n=mul(x,p),q=mul(0x41100000,t),d=add(0x41d80000,q);return div(n,d);}
  function affine16(w,x,b){if(w.length!==16||x.length!==16)throw Error("Shape");parts(b);let y=b;for(let i=0;i<16;i++)y=add(y,mul(w[i],x[i]));return y;}
  return {binary,rWord,affine16,parts,rightEven,encode};
}