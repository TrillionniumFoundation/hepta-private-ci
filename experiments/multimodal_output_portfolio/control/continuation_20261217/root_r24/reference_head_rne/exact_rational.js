function makeBinary32Oracle() {
  "use strict";
  function gcd(a,b){a=a<0n?-a:a;while(b){const t=a%b;a=b;b=t;}return a;}
  function F(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero rational denominator");if(d<0n){n=-n;d=-d;}if(n===0n)return {n:0n,d:1n};const g=gcd(n,d);return {n:n/g,d:d/g};}
  const plus=(a,b)=>F(a.n*b.d+b.n*a.d,a.d*b.d);
  const minus=(a,b)=>F(a.n*b.d-b.n*a.d,a.d*b.d);
  const times=(a,b)=>F(a.n*b.n,a.d*b.d);
  const over=(a,b)=>F(a.n*b.d,a.d*b.n);
  const cmp=(a,b)=>{const z=a.n*b.d-b.n*a.d;return z<0n?-1:z>0n?1:0;};
  const abs=a=>F(a.n<0n?-a.n:a.n,a.d);
  function pow2(e){return e>=0?F(1n<<BigInt(e)):F(1n,1n<<BigInt(-e));}
  function decode(word){
    if(!Number.isInteger(word)||word<0||word>0xffffffff)throw Error("WordRange");
    const ef=(word>>>23)&255,m=BigInt((word&0x7fffff)+(ef?0x800000:0));
    if(ef===255)throw Error("NonFinite");
    const v=times(F(m),pow2(ef?ef-150:-149));
    return (word>>>31)?F(-v.n,v.d):v;
  }
  function encode(value,negativeZero=false){
    if(value.n===0n)return negativeZero?0x80000000:0;
    const sign=value.n<0n?0x80000000:0,a=abs(value);
    const max=decode(0x7f7fffff),overflow=minus(pow2(128),pow2(103));
    if(cmp(a,overflow)>=0)throw Error("Overflow");
    if(cmp(a,max)>=0)return (0x7f7fffff+sign)>>>0;
    let lo=0,hi=0x7f7fffff;
    while(lo<hi){const mid=lo+Math.floor((hi-lo+1)/2);if(cmp(decode(mid),a)<=0)lo=mid;else hi=mid-1;}
    const lower=decode(lo);
    if(cmp(a,lower)===0)return (lo+sign)>>>0;
    const upper=decode(lo+1),twice=times(F(2),a),sum=plus(lower,upper),c=cmp(twice,sum);
    const rounded=c<0?lo:c>0?lo+1:(lo&1)?lo+1:lo;
    return (rounded+sign)>>>0;
  }
  function binary(op,a,b){
    const x=decode(a),y=decode(b);
    if(op==="add"){const z=plus(x,y);return encode(z,z.n===0n&&x.n===0n&&y.n===0n&&(a>>>31)!==0&&(b>>>31)!==0);}
    const sign=((a>>>31)^(b>>>31))!==0;
    if(op==="mul")return encode(times(x,y),sign);
    if(op==="div"){if(y.n===0n)throw Error("DivisionByZero");return encode(over(x,y),sign);}
    throw Error("unknown binary operation");
  }
  function rWord(x){
    decode(x);
    if((x&0x7fffffff)>0x3f900000)throw Error("OutOfDomain");
    const t=binary("mul",x,x),p=binary("add",0x41d80000,t);
    const n=binary("mul",x,p),q=binary("mul",0x41100000,t);
    const d=binary("add",0x41d80000,q);
    return binary("div",n,d);
  }
  function affine16(w,x,b){if(w.length!==16||x.length!==16)throw Error("Shape");decode(b);let y=b;for(let i=0;i<16;i++)y=binary("add",y,binary("mul",w[i],x[i]));return y;}
  function exactR(x){const xx=times(x,x);return over(times(x,plus(F(27),xx)),plus(F(27),times(F(9),xx)));}
  function hex(w){return (w>>>0).toString(16).padStart(8,"0");}
  function pair(x){return [x.n.toString(),x.d.toString()];}
  return {F,plus,minus,times,over,cmp,abs,pow2,decode,encode,binary,rWord,affine16,exactR,hex,pair};
}
