function evidenceHelpers(){
function need(x,s){if(!x)throw new Error(s);}
function abs(x){return x<0n?-x:x;}
function gcd(a,b){a=abs(a);b=abs(b);while(b){const r=a%b;a=b;b=r;}return a;}
function rat(n,d=1n){need(d!==0n,'zero denominator');if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];}
function error(a,b){return rat(abs(a[0]*b[1]-b[0]*a[1]),a[1]*b[1]);}
function larger(a,b){return a[0]*b[1]>b[0]*a[1]?a:b;}
function show(a){return{numerator:a[0].toString(),denominator:a[1].toString()};}
function qeq(a,b){return a[0]*b[1]===b[0]*a[1];}
function binaryRational(word,expbits,fracbits,bias){const w=BigInt(word),fb=BigInt(fracbits),mask=(1n<<fb)-1n,em=(1n<<BigInt(expbits))-1n;const sign=(w>>(fb+BigInt(expbits)))&1n,e=(w>>fb)&em,f=w&mask;need(e!==em,'nonfinite binary word');if(e===0n&&f===0n)return[0n,1n];const n=(e===0n?f:(1n<<fb)+f)*(sign?-1n:1n);const power=(e===0n?1:Number(e))-bias-fracbits;return power>=0?rat(n<<BigInt(power)):rat(n,1n<<BigInt(-power));}
function exact32(w){return binaryRational(w,8,23,127);}
function exact64Hex(h){need(/^[0-9a-f]{16}$/.test(h),'binary64 hex');return binaryRational(BigInt('0x'+h),11,52,1023);}
function number64(h){const v=new DataView(new ArrayBuffer(8));v.setUint32(0,parseInt(h.slice(0,8),16),false);v.setUint32(4,parseInt(h.slice(8),16),false);return v.getFloat64(0,false);}
return{need,abs,rat,error,larger,show,qeq,exact32,exact64Hex,number64};
}
