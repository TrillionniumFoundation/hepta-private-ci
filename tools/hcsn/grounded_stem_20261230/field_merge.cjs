"use strict";
// Three temporal triangular blocks. No I/O, imported weights, training or targets.
const D=8, L=3, f=Math.fround, rho=.25, eps=1e-6;
const tab=(n,fn)=>Array.from({length:n},(_,i)=>fn(i));
const assert=(x,why)=>{if(!x) throw new Error(why)};
const bits=new DataView(new ArrayBuffer(4));
function u32(x){bits.setFloat32(0,x);return bits.getUint32(0)}
function same(x,y){return x.length===y.length && x.every((v,i)=>u32(v)===u32(y[i]))}
function diff(x,y){return Math.max(...x.map((v,i)=>Math.abs(v-y[i])))}
const zero=Object.freeze(tab(D+1,()=>0));
const sigmoid=x=>1/(1+Math.exp(-x));
const delta=(a,b)=>Number(u32(a)!==u32(b));
function row(seed,i,diagonal=false,n=D){
  const vals=tab(n,j=>diagonal
    ? (i===j ? (3+((seed+i)%5))/8 : 0)
    : (((i+3)*(j+seed+2)+7*seed+5*j*j+3*i*i)%29-14)/32);
  return Object.freeze([...vals,((5*i+7*seed)%11-5)/32].map(f));
}
function affine(r,x){
  let v=r[x.length];
  for(let j=0;j<x.length;j++) v=f(v+f(r[j]*x[j]));
  return v;
}
const residual=(v,r,x)=>f(v+f(rho*affine(r,x)));
function norm(x){
  const rms=Math.sqrt(x.reduce((s,z)=>s+z*z,0)/x.length+eps);
  return x.map(z=>f(z/rms));
}
function parent(diagonal=true,normalized=true,revision=0){
  const projection=tab(D,i=>row(2,i,false,4));
  if(revision) projection[0]=Object.freeze(projection[0].map((x,i)=>i===0?f(x+.25):x));
  const blocks=tab(L,l=>Object.freeze(tab(4,site=>Object.freeze(tab(D,i=>
    row(3+5*l+site,i,l>0&&diagonal))))));
  // Identity includes the arithmetic, frozen parameter values, normalization and initial states.
  const identity=JSON.stringify(["tri-v1",D,L,rho,eps,normalized,projection,blocks]);
  return Object.freeze({projection:Object.freeze(projection),blocks:Object.freeze(blocks),normalized,identity});
}
const init=()=>tab(L,()=>tab(D,()=>[.5,.5]));
function pulse(drive,clock,gate,state){
  // Exact constant-input triangular flow. Transcendentals in binary64, state rounded to F32.
  const h=sigmoid(drive),v=.25+.30*sigmoid(2*drive);
  const t=.05+.95*sigmoid(clock),lambda=.5+h,mu=.75;
  const a=.5/lambda,b=v+h*a/4;
  const ea=Math.exp(-lambda*t),eb=Math.exp(-mu*t),gap=lambda-mu;
  const transfer=eb*(gap===0?t:-Math.expm1(-gap*t)/gap);
  const [a0,b0]=state;
  state[0]=f(a+(a0-a)*ea);
  state[1]=f(b+(b0-b)*eb+(mu*h/4)*(a0-a)*transfer);
  assert(state[0]>=0&&state[0]<=1&&state[1]>=0&&state[1]<=1,"state");
  return f(sigmoid(gate)*6*(state[1]-.375));
}
function advance(net,state,x,field={},leak=false){
  const input=net.projection.map(r=>affine(r,x));
  let y=input,phi0;
  for(let l=0;l<L;l++){
    const z=l===0||net.normalized?norm(y):y;
    const [W,T,G,O]=net.blocks[l];
    const phi=tab(D,i=>pulse(affine(W[i],z),affine(T[i],z),affine(G[i],z),state[l][i]));
    if(l===0) phi0=phi;
    y=tab(D,i=>{
      const r=!field[i]?O[i]:l===0?field[i]:zero;
      const v=residual(y[i],r,phi);
      return leak&&field[i]&&l===L-1?f(v+rho*.125):v;
    });
  }
  return {input,phi0,y};
}
function splice(frame,field,target=frame.y){
  const y=target.slice();
  for(const [j,r] of Object.entries(field)) y[j]=residual(frame.input[j],r,frame.phi0);
  return y;
}
function patches(net){
  const patch=(id,assignments)=>Object.freeze({id,base:net.identity,
    field:Object.freeze(Object.fromEntries(assignments.map(([i,seed])=>[i,row(seed,i)])))});
  return {A:patch("A",[[1,35],[2,37]]),B:patch("B",[[3,39],[4,41]]),
    C:patch("C",[[6,43]]),alias:patch("alias",[[2,37]]),
    conflict:patch("conflict",[[5,45],[2,47]])};
}
function merge(net,patches){
  const field={},owners={};
  // Build a fresh candidate. A conflict aborts the entire candidate without publishing a partial row.
  for(const p of patches){
    assert(p.base===net.identity,"stale parent");
    for(const [j,r] of Object.entries(p.field)){
      assert(String(Number(j))===j&&Number.isInteger(+j)&&+j>=0&&+j<D,"index");
      assert(r.length===D+1&&r.every(x=>Number.isFinite(x)&&x===f(x)),"parameter type");
      assert(!field[j]||same(field[j],r),"overlap");
      field[j]=Object.freeze(r.slice());
      (owners[j]??=new Set()).add(p.id);
    }
  }
  return {field:Object.freeze(field),owners};
}
function permutations(parts){
  if(!parts.length)return [[]];
  return parts.flatMap((x,i)=>permutations(parts.filter((_,j)=>j!==i)).map(t=>[x,...t]));
}
const events=[[1,0,0,1],[0,1,0,1],[-1,0,1,1],[0,-1,-1,1]];
function sequences(){
  const histories=[];
  for(const a of events)for(const b of events)for(const c of events)histories.push([a,b,c]);
  histories.push(tab(128,i=>events[((i*i+7*i+3)^(i>>2))&3]));
  return histories;
}
function rejected(fn,expected){
  try{fn()}catch(e){assert(e.message===expected,"unexpected refusal");return true}
  throw new Error("accepted invalid edit");
}
function bitrow(r){return r.map(u32).join(",")}
function fingerprint(field){
  return Object.entries(field).map(([j,r])=>j+"="+bitrow(r)).join("/");
}
function registryTests(net){
  const {A,B,C,alias,conflict}=patches(net);
  const universe=[A,B,C,alias],versions=permutations(universe);
  const truth=merge(net,universe),expected=fingerprint(truth.field);
  let restores=0;
  for(const order of versions){
    const m=merge(net,order);
    assert(fingerprint(m.field)===expected&&m.owners[2].size===2,"four orders");
    const surviving=order.filter(p=>p!==A);
    const y=merge(net,surviving);
    assert(!y.field[1]&&same(y.field[2],A.field[2])&&y.owners[2].has("alias"),"ownership");
    assert(fingerprint(merge(net,[...surviving,A]).field)===expected,"replay");
    restores++;
  }
  assert(fingerprint(merge(net,[A,A]).field)===fingerprint(A.field),"retry");
  rejected(()=>merge(net,[...universe,conflict]),"overlap");
  rejected(()=>merge(net,[conflict,...universe]),"overlap");
  rejected(()=>merge(net,[patches(parent(true,true,1)).A]),"stale parent");
  rejected(()=>merge(net,[{...A,field:{8:zero}}]),"index");
  rejected(()=>merge(net,[{...A,field:{2:[NaN,...zero.slice(1)]}}]),"parameter type");
  assert(!truth.field[5]&&fingerprint(truth.field)===expected,"atomic candidate");
  const nums=permutations([1,-1,2**-25]).map(xs=>xs.reduce((v,x)=>f(v+x),0));
  assert(new Set(nums).size===2,"nonassociative addition");
  return {orders:versions.length,remove_and_replay:restores,refused:5,
    repeated_idempotent:true,distinct_f32_delta_sums:[...new Set(nums)]};
}

function abi(net){
  const {A,B,C,conflict}=patches(net),all=[A,B,C];
  const fields=all.map(a=>a.field),merged=merge(net,all).field;
  const perms=permutations(fields),J=Object.keys(merged).map(Number),K=tab(D,i=>i).filter(j=>!J.includes(j));
  let positions=0,permutation_reads=0;
  const stats={};
  function observe(key,x,y,indices){
    const s=stats[key]??={cells:0,changed:0,max:0};
    for(const j of indices){
      s.cells++;s.changed+=delta(x[j],y[j]);s.max=Math.max(s.max,Math.abs(x[j]-y[j]));
    }
  }
  const features=[];
  for(const seq of sequences()){
    const state=init(),mixed=init(),leak=init(),states=all.map(init);
    for(const x of seq){
      const parentStep=advance(net,state,x),P=parentStep.y;
      const M=advance(net,mixed,x,merged),branch=splice(parentStep,merged);
      features.push(parentStep.phi0);
      positions++;
      assert(same(parentStep.phi0,M.phi0),"changed block-zero dynamics");
      observe("late_vs_parent",branch,P,K);
      observe("mixed_vs_parent",M.y,P,K);
      observe("late_vs_mixed",branch,M.y,J);
      for(let a=0;a<3;a++){
        const child=advance(net,states[a],x,fields[a]).y;
        observe("late_vs_standalone",branch,child,Object.keys(fields[a]).map(Number));
      }
      for(const order of perms){
        let y=P;
        for(const field of order) y=splice(parentStep,field,y);
        assert(same(y,branch),"disjoint order");
        permutation_reads++;
      }
      // Distinct observables. A final RMS is an extra operation after the splice.
      observe("final_norm_vs_parent",norm(branch),norm(P),K);
      observe("final_norm_vs_child",norm(branch),norm(M.y),J);
      observe("upper_bias",branch,advance(net,leak,x,merged,true).y,J);
      const ac=splice(parentStep,conflict.field,splice(parentStep,A.field));
      const ca=splice(parentStep,A.field,splice(parentStep,conflict.field));
      observe("overlap",ac,ca,[2]);
      // B' reads the written value of coordinate 2 on this very step.
      const consume=y=>{
        const z=splice(parentStep,B.field,y);
        z[3]=f(z[3]+f(.5*y[2]));
        return z;
      };
      const ab=consume(splice(parentStep,A.field));
      const ba=splice(parentStep,A.field,consume(P));
      observe("read_after_write",ab,ba,[3]);
      const frozen=(y)=>{
        const z=splice(parentStep,B.field,y);
        z[3]=f(z[3]+f(.5*P[2]));
        return z;
      };
      observe("immutable_read",frozen(splice(parentStep,A.field)),splice(parentStep,A.field,frozen(P)),[3]);
      observe("snapshot_vs_dependency",ab,frozen(splice(parentStep,A.field)),[3]);
    }
  }
  for(const k of ["late_vs_parent","late_vs_mixed","late_vs_standalone","immutable_read"])
    assert(stats[k].changed===0,"preservation "+k);
  for(const k of ["upper_bias","overlap","read_after_write","snapshot_vs_dependency","final_norm_vs_parent"])
    assert(stats[k].changed>0,"counterexample "+k);
  assert(stats.final_norm_vs_child.changed>0 || stats.mixed_vs_parent.changed===0,"readout normalization");
  return {stats,features,positions,permutation_reads};
}

// Exact rational rank for a matrix of stored IEEE binary32 values, represented in units 2^-149.
function exact(x){
  const b=u32(x),e=(b>>>23)&255,m=b&8388607;
  assert(e<255,"nonfinite");
  return (b>>>31?-1n:1n)*(e?BigInt(m+8388608)<<BigInt(e-1):BigInt(m));
}
function gcd(a,b){
  if(a<0n)a=-a;
  if(b<0n)b=-b;
  while(b){const r=a%b;a=b;b=r}
  return a;
}
function coverage(features){
  const basis=[],pivots=[];
  for(let i=0;i<features.length&&pivots.length<=D;i++){
    let v=[...features[i],1].map(exact);
    for(let j=0;j<=D;j++){
      if(v[j]===0n)continue;
      if(!basis[j]){basis[j]=v;pivots.push(i);break}
      const row=basis[j],factor=v[j];
      v=v.map((x,k)=>x*row[j]-factor*row[k]);
      const divisor=v.reduce(gcd,0n);
      if(divisor>1n)v=v.map(x=>x/divisor);
    }
  }
  assert(pivots.length===D+1,"real linear rank");
  const v=zero.slice();
  v[0]=1;v[D]=-features[0][0];
  assert(affine(v,features[0])===0,"training witness");
  const other=features.findIndex(x=>Math.abs(affine(v,x))>.001);
  assert(other>0,"unseen null witness");
  const first=zero.slice(),second=zero.slice();
  first[D]=second[D]=1;second[0]=2**-46;
  assert(!same(first,second)&&features.every(x=>affine(first,x)===affine(second,x)),
         "finite-precision alias");
  return {rank:pivots.length,pivots,rows:features.length,
    missing_probe:{first:0,alternative:other,delta:affine(v,features[other])},
    distinct_f32_rows_same_dot:features.length};
}

function temporal(net){
  const {A}=patches(net),J=Object.keys(A.field).map(Number),K=tab(D,i=>i).filter(i=>!J.includes(i));
  const state=init(),restored=init(),split=init(),replay=init();
  const seq=sequences().at(-1);
  let during=0,after=0,late=0,replayed=0,drift=0;
  for(let i=0;i<seq.length;i++){
    const on=i<32;
    const P=advance(net,state,seq[i]);
    const M=advance(net,restored,seq[i],on?A.field:{});
    const independent=advance(net,split,seq[i]);
    const candidate=on?splice(independent,A.field):independent.y;
    if(on){
      for(const j of K) during+=delta(P.y[j],M.y[j]);
      continue;
    }
    if(i===32)for(let j=0;j<32;j++)advance(net,replay,seq[j]);
    const reset=advance(net,replay,seq[i]).y;
    for(let j=0;j<D;j++){
      after+=delta(P.y[j],M.y[j]);late+=delta(P.y[j],candidate[j]);replayed+=delta(P.y[j],reset[j]);
    }
    drift=Math.max(drift,diff(P.y,M.y));
  }
  assert(during&&after&&late===0&&replayed===0,"causal rollback");
  const pair=[0,1].map(index=>{
    const s=init();
    advance(net,s,events[index]);
    const q=advance(net,s,events[3]);
    return {input:q.input,feature:q.phi0,read:splice(q,A.field)[2]};
  });
  assert(same(pair[0].input,pair[1].input)&&delta(pair[0].read,pair[1].read),"temporal alias");
  const open=init(),loop=init(),a=advance(net,open,events[0]),b=advance(net,loop,events[0]);
  const feedback=v=>[f(.25*v),1,0,1];
  const pa=advance(net,open,feedback(a.y[2]));
  const pb=advance(net,loop,feedback(splice(b,A.field)[2]));
  const corrupted=K.filter(j=>delta(pa.y[j],pb.y[j])).length;
  assert(corrupted>0,"closed-loop drift");
  return {on_steps:32,off_steps:96,shared_during_drift:during,weight_only_restore_drift:after,
    restored_max:drift,immutable_parent_drift:late,checkpoint_replay_drift:replayed,
    same_final_event_features_max:diff(pair[0].feature,pair[1].feature),same_final_event_reads:pair.map(z=>z.read),
    feedback_complement_drift:corrupted,feedback_complement_size:K.length};
}

function execute(){
  const net=parent(),modes={};
  let rank;
  for(const diagonal of [true,false])for(const normalized of [true,false]){
    const key=(diagonal?"diagonal":"dense")+(normalized?"_rms":"_identity");
    const {stats,features,positions,permutation_reads}=abi(parent(diagonal,normalized));
    assert((stats.mixed_vs_parent.changed===0)===(diagonal&&!normalized),"mixing control");
    modes[key]={stats,positions,permutation_reads};
    if(diagonal&&normalized)rank=coverage(features);
  }
  const count=(25n**BigInt(5*(D+1))-1n).toString(2).length;
  return {schema:"field.merge.v1",width:D,layers:L,streams:sequences().length,
    parent_static_scalars:D*5+4*L*D*(D+1),carried_f32:2*D*L,
    edit_scalars:5*(D+1),late_multiplications:5*(D+1),
    integer_undo_payload_bits:count,registry:registryTests(net),modes,rank,temporal:temporal(net),
    real_weights:false,real_devices:false,cached_predictions:false};
}
if(typeof module!=="undefined"){
  module.exports={execute,parent,patches,init,advance,splice,merge};
  if(require.main===module) process.stdout.write(JSON.stringify(execute(),null,2)+"\n");
}
