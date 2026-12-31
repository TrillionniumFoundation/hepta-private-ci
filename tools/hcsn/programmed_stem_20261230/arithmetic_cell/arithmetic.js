// Two-event HCSN numerical cell. No imports, I/O, host arithmetic fallback or training.
// Constants and recurrence follow ../stem_capacity/bank.py. The three operations
// share a state bank and have separate signed BCD outputs.
const N=10, M=128, K=N*M, D=2048, L=30, P=7, BASE=128;
const F=Math.fround, inverseScale=Math.sqrt(L), scale=F(1/inverseScale);
const symbols="0123456789";
const width={add:5,sub:5,mul:8}, offset={add:0,sub:5,mul:10};
const operation=x=>x==="add"||x==="sub"||x==="mul";
const number=x=>typeof x==="string"&&x.length>=1&&x.length<=32&&/^[0-9]+$/.test(x);
const scalar=x=>typeof x==="string"&&x.length===1&&symbols.includes(x);
const valid=(op,x,y,c)=>operation(op)&&scalar(x)&&scalar(y)&&scalar(c)&&
  (op==="mul"||c==="0"||c==="1");
// Lexicographic enumeration of (incoming digit, second input). No result columns here.
const addresses=new Map();
for(const carry of symbols)for(const y of symbols)addresses.set(carry.concat(y),addresses.size);

function transition(drive,dt,b,a,round,skipCoupling=false) {
  const plus=(x,y)=>round(round(x)+round(y)),times=(x,y)=>round(round(x)*round(y));
  const ratio=(x,y)=>round(round(x)/round(y)),exp=x=>round(Math.exp(x)),em1=x=>round(Math.expm1(x));
  const z=plus(.825,-drive),y=Math.max(0,z),r=exp(-y),d=-em1(-y),rr=times(r,r);
  const u=times(469/2474,plus(2,r)),v=times(2944/11133,plus(plus(3,times(2,r)),rr));
  const call=plus(times(times(d,d),plus(u,v)),times(640/3711,plus(times(times(y,rr),rr),-d)));
  const put=times(plus(1,times(3,y)),exp(times(-3,y)));
  const hit=z>=0?times(plus(.625,times(.5,y)),rr):plus(1,-times(.375,exp(times(2,z))));
  const lam=plus(.5,hit),eq=ratio(.5,lam),clip=x=>Math.max(0,Math.min(x,1));
  const steady=ratio(plus(plus(times(3,clip(call)),times(9,clip(put))),times(times(4,eq),hit)),16);
  const db=exp(times(-.75,dt)),da=exp(times(-lam,dt)),gap=times(plus(lam,-.75),dt);
  const phi=Math.abs(gap)<1e-4 ?
    times(db,plus(1,times(gap,plus(-.5,times(gap,plus(1/6,-ratio(gap,24))))))) :
    times(gap>=0?db:da,ratio(-em1(-Math.abs(gap)),Math.abs(gap)));
  const g=skipCoupling?0:times(times(.1875,hit),times(dt,phi));
  return [
    plus(plus(times(db,b),times(g,a)),plus(times(-em1(times(-.75,dt)),steady),-times(g,eq))),
    plus(times(da,a),times(-em1(times(-lam,dt)),eq))
  ];
}

// Compiler only. This is the only part that uses arithmetic on input values.
// No input/output examples, teacher values or masks survive in the returned vector.
function compile() {
  function walsh(z){
    for(let d=1;d<M;d*=2)for(let j=0;j<M;j+=2*d)for(let i=j;i<j+d;i++){
      const x=z[i],y=z[i+d];
      z[i]=x+y;z[i+d]=x-y;
    }
    return z;
  }
  const eigen=walsh(Float64Array.from({length:M},(_,key)=>{
    let h=0;
    for(let mask=key;mask;mask>>>=1)h+=mask&1;
    return 1/(1+BASE**(2*h-1));
  }));
  const real=z=>z;
  function boundary(u){
    const [b,a]=transition(u,.35,.5,.5,real);
    return 6*(transition(0,.35,b,a,real)[0]-.375);
  }
  const lower=boundary(0),upper=boundary(.8);
  const correction=lower/(upper+(N-1)*lower),gain=inverseScale/(upper-lower);
  if(!(Math.min(...eigen)>0&&Number.isFinite(gain)&&Number.isFinite(correction)))
    throw Error("singular profile");
  const out=new Float32Array(18*K);
  for(const op of ["add","sub","mul"]){
    const planes=Array.from({length:width[op]},()=>Array.from({length:N},()=>new Float64Array(M)));
    const limit=op==="mul"?10:2;
    for(let x=0;x<N;x++)for(let y=0;y<N;y++)for(let c=0;c<limit;c++){
      const v=op==="add"?x+y+c:op==="sub"?x-y-c:x*y+c;
      const ones=(v+10)%10,tens=v<0?1:Math.floor(v/10);
      const label=ones|(tens<<4),index=10*c+y;
      planes.forEach((T,h)=>{T[x][index]=(label&(1<<h))?1:-1});
    }
    planes.forEach((T,h)=>{
      const sums=new Float64Array(M);
      for(const row of T){
        walsh(row);
        for(let i=0;i<M;i++)row[i]/=M*eigen[i];
        walsh(row);
        for(let i=0;i<M;i++)sums[i]+=row[i];
      }
      for(let r=0;r<N;r++)for(let i=0;i<M;i++)
        out[(offset[op]+h)*K+r*M+i]=gain*(T[r][i]-correction*sums[i]);
    });
  }
  return out;
}

// Inference. All drives are tied within each of two equivalence classes of rows.
// Evaluate the two representatives freshly, without precomputed state or gate tables.
const norm=v=>F(1/F(Math.sqrt(F(F(v/D)+F(1e-6)))));
const active=F(F(.8*Math.sqrt(1/D+1e-6))*norm(1));
const axis=F(F(Math.log(BASE)*Math.sqrt(P/D+1e-6))*norm(P));
const bias=F(-(P-1)*Math.log(BASE));
const dt=F(F(.05)+F(F(.95)/F(1+F(Math.exp(-F(Math.log((.35-.05)/(1-.35))))))));
function timedFactors(slot,fault){
  const b=new Float32Array(2);
  for(let g=0;g<2;g++){
    const [first,ready]=fault==="reset"?[.5,.5]:transition(g?active:0,dt,.5,.5,F,fault==="uncoupled");
    const [final]=transition(0,dt,first,fault==="resetReady"?.5:ready,F,fault==="uncoupled");
    b[g]=F(6*F(final-.375));
  }
  const gate=new Float32Array(M);
  for(let j=0;j<M;j++){
    let value=0;
    if(fault!=="noWord")for(let k=0;k<P;k++){
      value=F(value+(((slot^j)&(1<<k))?-axis:axis));
    }
    gate[j]=F(1/F(1+F(Math.exp(-F(value+bias)))));
  }
  return {b,gate};
}
function features(source,slot,fault){
  const {b,gate}=timedFactors(slot,fault);
  const z=new Float32Array(K);
  for(let r=0;r<N;r++){
    const boundary=b[Number(r===source)];
    for(let j=0;j<M;j++)z[r*M+j]=F(boundary*gate[j]);
  }
  return z;
}
function logits(w,op,source,slot,fault="none"){
  const hidden=features(source,slot,fault),out=new Float32Array(width[op]);
  for(let h=0;h<out.length;h++){
    const start=(offset[op]+h)*K;
    let score=0;
    for(let i=0;i<K;i++)score=F(score+F(hidden[i]*w[start+i]));
    out[h]=F(scale*score);
  }
  return out;
}
function decode(out){
  let code=0,minMargin=Infinity;
  for(let h=0;h<out.length;h++){
    const s=out[h];
    if(!Number.isFinite(s)||Math.abs(s)<.5)return null;
    if(s>0)code|=1<<h;
    minMargin=Math.min(minMargin,Math.abs(s));
  }
  const digit=symbols[code&15],carry=symbols[code>>>4];
  return digit&&carry?{digit,carry,minMargin}:null;
}
// Diagnostic only. The main inference object has no fault selector.
export function probeArithmetic(weights,op,source,slot,fault="none"){
  if(!(weights instanceof Float32Array)||weights.length!==18*K||!operation(op)||
     !Number.isInteger(source)||source<0||source>=N||!Number.isInteger(slot)||slot<0||slot>=M||
     !["none","reset","resetReady","noWord","uncoupled"].includes(fault))return null;
  const scores=logits(weights,op,source,slot,fault);
  return {scores,read:decode(scores)};
}

// Only column addresses, loop bounds, string layout and control decisions live here.
// A supplied direct control can use this same schedule, but cannot replace the
// closed-over reader returned by makeArithmetic or restoreArithmetic.
export function routeColumns(reader,op,x,y){
  if(!operation(op)||!number(x)||!number(y))return null;
  const left=Array.from(x).reverse(),right=Array.from(y).reverse();
  let steps=0,minMargin=Infinity;
  function cell(kind,u,v,c){
    const read=reader(kind,u,v,c);
    if(!read)throw new Error("cell refused");
    minMargin=Math.min(minMargin,read.minMargin);
    steps++;
    return read;
  }
  function pass(type,a,b){
    const size=Math.max(a.length,b.length),out=[];
    let state="0";
    for(let k=0;k<size;k++){
      const item=cell(type,a[k]??"0",b[k]??"0",state);
      state=item.carry;
      out.push(item.digit);
    }
    return {out,state};
  }
  try{
    let out,negative=false;
    if(op==="mul"){
      out=[];
      for(let i=0;i<left.length;i++){
        let state="0";
        for(let j=0;j<right.length;j++){
          const k=i+j;
          const u=cell("mul",left[i],right[j],state);
          const v=cell("add",u.digit,out[k]??"0","0");
          const w=cell("add",u.carry,v.carry,"0");
          if(w.carry!=="0")return null;
          out[k]=v.digit;
          state=w.digit;
        }
        out[i+right.length]=state;
      }
    }else{
      const z=pass(op,left,right);
      out=z.out;
      if(op==="add")out.push(z.state);
      if(op==="sub"&&z.state==="1"){
        const magnitude=pass("sub",right,left);
        if(magnitude.state!=="0")return null;
        out=magnitude.out;negative=true;
      }
    }
    const digits=out.reverse().join("").replace(/^0+(?=.)/,"");
    const answer=negative&&digits!=="0"?"-".concat(digits):digits;
    return {answer,steps,minMargin};
  }catch{return null}
}
export function restoreArithmetic(weights){
  if(!(weights instanceof Float32Array)||weights.length!==18*K||!weights.every(Number.isFinite))
    throw new TypeError("expected finite Float32Array[23040]");
  const w=new Float32Array(weights);
  function digit(op,x,y,c="0"){
    if(!valid(op,x,y,c))return null;
    return decode(logits(w,op,symbols.indexOf(x),addresses.get(c.concat(y))));
  }
  return Object.freeze({
    digit,run:(op,x,y)=>routeColumns(digit,op,x,y),
    weights:()=>new Float32Array(w)
  });
}
export function makeArithmetic(){return restoreArithmetic(compile())}

// Algebraic factorization of the same two-state front end. The extra vector is
// only a sum of coefficient rows, independent of the source, query and output.
// It has no materialized gate or result columns.
export function restoreFastArithmetic(weights){
  if(!(weights instanceof Float32Array)||weights.length!==18*K||!weights.every(Number.isFinite))
    throw new TypeError("expected finite Float32Array[23040]");
  const w=new Float32Array(weights),common=new Float32Array(18*M);
  for(let h=0;h<18;h++)for(let r=0;r<N;r++)for(let j=0;j<M;j++)
    common[h*M+j]=F(common[h*M+j]+w[h*K+r*M+j]);
  function probe(op,source,slot,fault="none"){
    if(!operation(op)||!Number.isInteger(source)||source<0||source>=N||
        !Number.isInteger(slot)||slot<0||slot>=M||
        !["none","reset","resetReady","noWord","uncoupled"].includes(fault))return null;
    const {b,gate}=timedFactors(slot,fault),scores=new Float32Array(width[op]);
    const low=b[0],delta=F(b[1]-low);
    for(let h=0;h<scores.length;h++){
      const row=offset[op]+h,base=row*M,idx=row*K+source*M;
      let acc=0;
      for(let j=0;j<M;j++){
        const sum=F(F(low*common[base+j])+F(delta*w[idx+j]));
        acc=F(acc+F(gate[j]*sum));
      }
      scores[h]=F(scale*acc);
    }
    return {scores,read:decode(scores)};
  }
  function digit(op,x,y,c="0"){
    if(!valid(op,x,y,c))return null;
    return probe(op,symbols.indexOf(x),addresses.get(c.concat(y))).read;
  }
  return Object.freeze({
    digit,probe,run:(op,x,y)=>routeColumns(digit,op,x,y),weights:()=>new Float32Array(w)
  });
}
export function makeFastArithmetic(){return restoreFastArithmetic(compile())}
