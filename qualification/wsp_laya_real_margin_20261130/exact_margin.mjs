// Exact real-ball certificates and an explicitly scalar binary32 witness.
// This module does not emulate a CUDA/ROCm GEMM or certify model quality.
// Exact rational zero rounds to +0; negative underflow retains its sign.
// NaN, infinity, exception flags and GPU reduction traces are outside this module.
export class Q {
  constructor(n, d=1n) {
    n=BigInt(n);d=BigInt(d);if(d===0n)throw new RangeError("zero denominator");
    if(d<0n){n=-n;d=-d;}
    let a=n<0n?-n:n,b=d;while(b){const t=a%b;a=b;b=t;}
    this.n=n/(a||1n);this.d=d/(a||1n);
  }
  add(v){v=Q.from(v);return new Q(this.n*v.d+v.n*this.d,this.d*v.d);}
  sub(v){v=Q.from(v);return new Q(this.n*v.d-v.n*this.d,this.d*v.d);}
  mul(v){v=Q.from(v);return new Q(this.n*v.n,this.d*v.d);}
  div(v){v=Q.from(v);return new Q(this.n*v.d,this.d*v.n);}
  neg(){return new Q(-this.n,this.d);}
  sq(){return new Q(this.n*this.n,this.d*this.d);}
  cmp(v){v=Q.from(v);const x=this.n*v.d-v.n*this.d;return x<0n?-1:x>0n?1:0;}
  toJSON(){return {numerator:this.n.toString(),denominator:this.d.toString()};}
  static from(x){
    if(x instanceof Q)return x;
    if(typeof x!=="number"||!Number.isFinite(x))throw new TypeError("finite represented number");
    const v=new DataView(new ArrayBuffer(8));v.setFloat64(0,x,false);
    const w=v.getBigUint64(0,false),sign=(w>>63n)?-1n:1n;
    const e=Number((w>>52n)&2047n),f=w&((1n<<52n)-1n);
    if(e===0&&f===0n)return new Q(0n);
    const m=e===0?f:(1n<<52n)|f,k=e===0?-1074:e-1075;
    return k>=0?new Q(sign*(m<<BigInt(k))):new Q(sign*m,1n<<BigInt(-k));
  }
}
const zero=()=>new Q(0n);
const power2=e=>e>=0?new Q(1n<<BigInt(e)):new Q(1n,1n<<BigInt(-e));
export function word32(x){
  if(typeof x!=="number"||!Number.isFinite(x)||!Object.is(Math.fround(x),x))
    throw new TypeError("exact finite binary32 input");
  const d=new DataView(new ArrayBuffer(4));d.setFloat32(0,x,false);return d.getUint32(0,false);
}
function fromWord32(w){
  const d=new DataView(new ArrayBuffer(4));d.setUint32(0,w,false);return d.getFloat32(0,false);
}
export function rne32(value){
  let q=Q.from(value);if(q.n===0n)return 0;
  const sign=q.n<0n?0x80000000:0;if(sign)q=q.neg();
  let e=q.n.toString(2).length-q.d.toString(2).length;
  if(q.cmp(power2(e))<0)e--;
  const unit=Math.max(e-23,-149),scaled=q.div(power2(unit));
  let k=scaled.n/scaled.d;const rem=scaled.n%scaled.d;
  if(2n*rem>scaled.d||(2n*rem===scaled.d&&(k&1n)))k++;
  if(k===0n)return fromWord32(sign);
  if(unit===-149&&k<(1n<<23n))return fromWord32(sign+Number(k));
  let normalExponent=unit+23;
  if(k===(1n<<24n)){k>>=1n;normalExponent++;}
  if(normalExponent>127)throw new RangeError("binary32 overflow");
  if(normalExponent < -126 || k<(1n<<23n)||k>=(1n<<24n))
    throw new RangeError("normal encoding invariant");
  return fromWord32(sign+(normalExponent+127)*2**23+Number(k-(1n<<23n)));
}
export function dot32(a,b,{fused=true,reverse=false}={}){
  if(!Array.isArray(a)||!Array.isArray(b)||a.length!==b.length||a.length>4096)
    throw new RangeError("bounded paired vectors");
  a.forEach(word32);b.forEach(word32);let out=0;
  for(let t=0;t<a.length;t++){
    const j=reverse?a.length-1-t:t,p=Q.from(a[j]).mul(b[j]);
    out=rne32(Q.from(out).add(fused?p:Q.from(rne32(p))));
  }
  return out;
}
function vector(a){
  if(!Array.isArray(a)||a.length===0||a.length>4096)throw new RangeError("bounded nonempty vector");
  return a.map(Q.from);
}
function dot(a,b){
  if(a.length!==b.length)throw new RangeError("vector shape");
  return a.reduce((s,v,j)=>s.add(v.mul(b[j])),zero());
}
export function ballHalfspaceObstruction(matrix,rhs,dual,radiusSquared){
  if(!Array.isArray(matrix)||matrix.length===0||matrix.length>4096)
    throw new RangeError("bounded rows");
  const a=matrix.map(vector),n=a[0].length;
  if(a.some(r=>r.length!==n)||a.length*n>1048576)throw new RangeError("bounded rectangle");
  const b=vector(rhs),lam=vector(dual),r2=Q.from(radiusSquared);
  if(b.length!==a.length||lam.length!==a.length||r2.cmp(0)<0||lam.some(v=>v.cmp(0)<0))
    throw new RangeError("nonnegative dual/radius and matching rows");
  const v=Array.from({length:n},zero);
  for(let i=0;i<a.length;i++)for(let j=0;j<n;j++)v[j]=v[j].add(lam[i].mul(a[i][j]));
  const lower=dot(lam,b),supportSquared=r2.mul(dot(v,v));
  const excluded=lower.cmp(0)>0&&lower.sq().cmp(supportSquared)>0;
  return {status:excluded?"EXACT_REAL_BALL_EXCLUSION":"NO_EXCLUSION",
    lower,lowerSquared:lower.sq(),supportSquared,radiusSquared:r2,
    nonnegativeDual:lam,normal:v,
    scope:"real inequalities A*delta >= b and the stated exact L2 ball only",
    floatingFactorForwardCertified:false,candidateProduced:false};
}
export function finalRowObstruction(parent,truthFeature,otherFeature,relativeLimit,margin=0){
  const p=vector(parent),hy=vector(truthFeature),hj=vector(otherFeature),limit=Q.from(relativeLimit);
  if(p.length!==hy.length||p.length!==hj.length||limit.cmp(0)<0)
    throw new RangeError("equal shapes and nonnegative limit");
  const diff=hy.map((v,j)=>v.sub(hj[j])),oldMargin=dot(p,diff),target=Q.from(margin);
  const r2=limit.sq().mul(dot(p,p));
  return {...ballHalfspaceObstruction([diff],[target.sub(oldMargin)],[1],r2),
    oldMargin,targetMargin:target,featureArithmetic:"represented inputs interpreted as exact reals",
    scope:"fixed features, one final effective row, explicit exact relative L2 ball; not the full original floating-factor family"};
}
export function minimumSingleHalfspace(normal,lower){
  const a=vector(normal),b=Q.from(lower),n2=dot(a,a);
  if(b.cmp(0)<=0)return {status:"ZERO_MINIMUM",delta:a.map(zero),normSquared:zero()};
  if(n2.cmp(0)===0)return {status:"EMPTY_HALFSPACE",delta:null,normSquared:null};
  const delta=a.map(v=>v.mul(b).div(n2));
  return {status:"EXACT_REAL_MINIMUM",delta,normSquared:b.sq().div(n2)};
}
export function factorCounterexample(){
  const A=[[2**24,1],[2**24,0]],B=[1,-1],x=[1,1];
  const canonicalA=[[0,1],[0,0]],canonicalB=[1,0],cases=[];
  for(const fused of [false,true])for(const reverse of [false,true]){
    const option={fused,reverse};
    const effective=[0,1].map(j=>dot32(B,A.map(r=>r[j]),option));
    const canonicalEffective=[0,1].map(j=>dot32(canonicalB,canonicalA.map(r=>r[j]),option));
    const split=dot32(B,A.map(row=>dot32(row,x,option)),option);
    const canonicalSplit=dot32(canonicalB,canonicalA.map(row=>dot32(row,x,option)),option);
    const merged=dot32(effective,x,option);
    cases.push({fused,reverse,effectiveWords:effective.map(word32),
      canonicalEffectiveWords:canonicalEffective.map(word32),
      splitWord:word32(split),canonicalSplitWord:word32(canonicalSplit),mergedWord:word32(merged)});
  }
  return {schema:"hepta.scalar-f32-factor-counterexample.v1",A,B,x,canonicalA,canonicalB,cases,
    originalCheckpointEvaluations:0,GPUCalls:0,
    scope:"explicit finite scalar RNE folds with both two-term orders and fused/unfused products; no generic GPU emulator claim"};
}
