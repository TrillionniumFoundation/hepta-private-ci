#!/usr/bin/env node
'use strict';
// No dependencies. Run from any directory in a checkout with the frozen R2/R3 inputs.
// node route_belief.cjs [tools/hcsn] > NEW.json
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const {inflateRawSync,gunzipSync}=require('node:zlib');
const hash=b=>createHash('sha256').update(b).digest('hex');

// Operate on the pinned ZIP/NPZ bytes only. Never extract other panel members.
function member(bytes,key) {
  const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
  const u=p=>view.getUint16(p,true), v=p=>view.getUint32(p,true);
  let e=bytes.length-22;
  while(e>=0 && v(e)!==0x06054b50) e--;
  check(e>=0,'missing end record');
  let p=v(e+16);
  for(let k=0;k<u(e+10);k++) {
    check(v(p)===0x02014b50,'invalid directory');
    const file=String.fromCharCode(...bytes.subarray(p+46,p+46+u(p+28)));
    if(file===key) {
      const offset=v(p+42);
      check(v(offset)===0x04034b50 && [0,8].includes(u(p+10)));
      const start=offset+30+u(offset+26)+u(offset+28);
      const packed=bytes.subarray(start,start+v(p+20));
      const raw=u(p+10)===8?inflateRawSync(packed):packed;
      check(raw.length===v(p+24),'length mismatch');
      return raw;
    }
    p+=46+u(p+28)+u(p+30)+u(p+32);
  }
  throw Error('member absent '+key);
}
function loadInputs(root) {
  const a=readFileSync(join(root,'task_edit_20261230_r2/results/TASK_EDIT_RESULTS.zip'));
  const r=readFileSync(join(root,'task_margin_edit_20261230_r3/results/REACHABILITY_V1.json'));
  check(hash(a)===ZIP && hash(r)===REACH,'unexpected source digest');
  const g=member(a,'results/TRAIN_EPISODES.jsonl.gz');
  check(hash(g)===TRAIN);
  const rows=gunzipSync(g).toString('utf8').trim().split('\n').map(JSON.parse);
  const fields=member(a,'results/FIELDS.npz'), priors={};
  for(const rep of ['hcsn','ewma']) {
    const b=member(fields,rep+'_prior.npy');
    const view=new DataView(b.buffer,b.byteOffset,b.byteLength);
    check(b.length===320 && view.getUint16(8,true)===118);
    priors[rep]=Array.from({length:24},(_,j)=>{
      const v=view.getFloat32(224+j*4,true);
      check(v===-view.getFloat32(128+j*4,true));
      return v*2;
    });
  }
  return [rows, priors, JSON.parse(r.toString('utf8'))];
}

const REF='262c60a466afea693a9f62fbd78ac3e319be8752';
const ZIP='7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9';
const TRAIN='4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea';
const REACH='65b5a2b39b47715dffcd5c21ce7462b79b450877a8deb2e92ef59321c06053c7';

function triples(n,k,min=0) {
  if(!k) return [[]];
  const a=[];
  for(let i=min;i<n;i++)
    for(const suffix of triples(n,k-1,i)) a.push([i,...suffix]);
  return a;
}
const add=[[4], ...triples(5,3).filter(t=>t.includes(4))];
const fifth=triples(4,5);
const name=t=>t.map(j=>j===4?'m':'u'+j).join('*');
function posterior(observations,ps=[0.6,0.75,0.9],hs=[0,0.02,0.1,0.3]) {
  // Independent hidden Markov filter in joint probability space.
  const hypotheses=ps.flatMap(p=>hs.map(h=>({p,h,a:1,b:1})));
  for (const x of observations) {
    let sum=0;
    for (const t of hypotheses) {
      const {p,h,a,b}=t;
      t.a=((1-h)*a+h*b)*(x==='+'?p:1-p);
      t.b=((1-h)*b+h*a)*(x==='-'?p:1-p);
      sum+=t.a+t.b;
    }
    for (const t of hypotheses) {t.a/=sum;t.b/=sum}
  }
  return hypotheses.reduce((s,t)=>s+(t.a-t.b),0);
}
const signal = {
  bank: r=>r.scores.unknown_bayes,
  single: r=>posterior(r.observations,[0.75],[0.02]),
  ema: r=>Array.from(r.observations).reduce((v,x)=>(31*v+(x==='+'?1:-1))/32,0)
};
// R3 adds m as a contiguous vector. Match its binary64 reduction order
// independently from the axis-0 reduction used for the original matrix.
function pairSum(x) {
  const n=x.length;
  if(n<8) return x.reduce((s,v)=>s+v,0);
  if(n<=128) {
    const r=x.slice(0,8);
    let i=8;
    for(;i+7<n;i+=8) for(let j=0;j<8;j++) r[j]+=x[i+j];
    let s=((r[0]+r[1])+(r[2]+r[3]))+((r[4]+r[5])+(r[6]+r[7]));
    for(;i<n;i++) s+=x[i];
    return s;
  }
  const k=(n>>1)&~7;
  return pairSum(x.slice(0,k))+pairSum(x.slice(k));
}
function design(rows, rep, terms, source) {
  const H=rows.map(r=>{
    const base=r.features[rep], u=[...base.slice(0,4),signal[source](r)];
    return [...base, ...terms.map(t=>t.reduce((v,i)=>v*u[i],1))];
  });
  const scale=H[0].map((_,j)=>Math.sqrt(Math.max(H.reduce((s,h)=>s+h[j]*h[j],0)/H.length,1e-12)));
  if(terms[0]?.length===1)
    scale[24]=Math.sqrt(Math.max(pairSum(H.map(h=>h[24]*h[24]))/H.length,1e-12));
  return {H,scale};
}
function problem(rows,rep,H,scale,prior,probe) {
  const w=[...prior,...Array(scale.length-prior.length).fill(0)];
  const signs=probe.constraint_signs, mu=probe.required_margins;
  const A=probe.constraint_row_indices.map((i,k)=>H[i].map(v=>v*signs[k]));
  const rhs=A.map((a,k)=>1.1*mu[k]-a[0]*w[0]);
  return {A, rhs, mu, scale, w};
}

// Solve the dual of the buffered problem. Recover the primal edit from
// slack prices. The simplex is only a candidate generator, never a proof.
function solve(A, rhs, scale) {
  const n = A.length, d = scale.length, m = 2*d, e = n+m;
  const T = Array.from({length:m+1},()=>new Float64Array(e+1));
  const base = [];
  for (let k=0;k<m;k++) {
    const j = k%d, sign = k<d ? 1 : -1;
    for (let i=0;i<n;i++) T[k][i] = sign*A[i][j]/scale[j];
    T[k][e] = T[k][n+k] = 1;
    base[k] = n+k;
  }
  const z=T[m];
  for (let i=0;i<n;i++) z[i]=-rhs[i];
  for (let it=0;it<20000;it++) {
    let q=-1, p=-1;
    for (let i=0;i<e;i++)
      if (z[i] < -1e-10 && (q<0 || z[i]<z[q])) q=i;
    if (q<0) {
      const dual = Array(n).fill(0);
      for (let k=0;k<m;k++) if(base[k]<n) dual[base[k]]=Math.max(0,T[k][e]);
      const edit=scale.map((s,j)=>(z[n+j]-z[n+d+j])/s);
      return {dual,edit,it,objective:z[e]};
    }
    let ratio=Infinity;
    for (let k=0;k<m;k++) {
      const t=T[k];
      if (t[q]<=1e-10) continue;
      const r=Math.max(t[e],0)/t[q];
      if (r<ratio || (r===ratio && (p<0 || base[k]<base[p]))) {p=k;ratio=r}
    }
    if (p<0) throw Error('no stable pivot at '+it);
    const t=T[p], c=t[q];
    for(let j=0;j<=e;j++) t[j]/=c;
    t[q]=1; base[p]=q;
    for(let k=0;k<=m;k++) if(k!==p) {
      const s=T[k], f=s[q];
      if(!f) continue;
      for(let j=0;j<=e;j++) s[j]-=f*t[j];
      s[q]=0;
    }
  }
  throw Error('simplex pivot cap');
}

// Every certificate is computed on the stored binary numbers. A common
// power of two is exact for these inputs. Abort on any unexpected exponent.
const B=1n<<384n, B2=B*B, dec=1000000000000n;
function z(x) {
  const y=x*2**384;
  if(!Number.isInteger(y)) throw Error('invalid scaled number');
  return BigInt(y);
}
const abs=x=>x<0n?-x:x;
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function check(b,msg='precondition') {if(!b) throw Error(msg)}
function down(n,d) {return Number(n*dec/d-(n<0n && n*dec%d!==0n?1n:0n))}
function lower(A,mu,w,scale,lambda) {
  const proj=w.map(()=>0n);
  let obj=0n, num=1n, den=1n;
  for(let i=0;i<lambda.length;i++) {
    const v=z(lambda[i]);
    check(v>=0n);
    if(!v) continue;
    let b=z(mu[i])*B;
    for(let j=0;j<w.length;j++) {
      const x=z(A[i][j]);
      proj[j]+=v*x;
      b-=x*z(w[j]);
    }
    obj+=v*b;
  }
  for(let j=0;j<w.length;j++) {
    const p=abs(proj[j]), q=z(scale[j])*B;
    check(q>0n);
    if(p*den>num*q) {num=p;den=q}
  }
  const n=obj*den,d=B2*B*num;
  return {lower_e12:down(n,d), excludes4:n>4n*d};
}
function witness(H,rows,probe,W,w,scale) {
  // W is the positive output row. The other row is -W.
  const weights=W.map(v=>2n*z(v));
  let cost=0n;
  for(let j=0;j<W.length;j++) cost+=abs(weights[j]-z(w[j]))*z(scale[j]);
  let excess=null, passed=0, statics=0, moved=0, k=0;
  for(let i=0;i<H.length;i++) {
    let dot=0n, magnitude=0n, value=0;
    for(let j=0;j<W.length;j++) {
      const v=z(H[i][j])*weights[j];
      dot+=v;magnitude+=abs(v);
      value+=H[i][j]*W[j];
    }
    // d<=80: gamma_(2d+3)<2^-42 and (4d+4)*2^-1074 < 1/B^2
    const error=(magnitude>>42n)+2n;
    check(abs(z(value*2)*B-dot)<=error,'dot enclosure');
    const pred=value>0?1:-1;
    if(rows[i].kind==='static') statics+=Number(pred===rows[i].label);
    else moved+=Number(pred!==(H[i][0]*w[0]>0?1:-1));
    if(i===probe.constraint_row_indices[k]) {
      const gap=BigInt(probe.constraint_signs[k])*dot-error-z(probe.required_margins[k])*B;
      if(excess===null || gap<excess) excess=gap;
      if(gap>=0n) passed++;
      k++;
    }
  }
  check(k===354);
  return {cost_upper_e12:-down(-cost,B2),gap_lower_e12:down(excess,B2),passed,statics,moved,
          in_budget:cost<=4n*B2 && passed===354};
}

function run(rows,priors,reach) {
  check(rows.length===384 && rows.every(r=>r.split==='train'));
  const error=Math.max(...rows.map(r=>Math.abs(posterior(r.observations)-signal.bank(r))));
  check(error<1e-12,'observer mismatch');
  const out={schema:'hepta.r3.train.belief.v1',main:REF,archive_sha256:ZIP,
    train_member_sha256:TRAIN,reach_sha256:REACH,posterior_max_error:error,
    budget:4,rows:384,protected_dynamic:256,protected_static:90,targets:8,belief_alone_failures:16,
    original_errors_omitted:30,unit:'e12 fields are integer multiples of 1e-12',
    terms:add.map(name),probes:{}};
  for(const rep of ['hcsn','ewma']) {
    const probe=reach.probes[rep], prior=priors[rep];
    check(prior[0]>0 && prior.slice(1).every(v=>v===0));
    check(eq(probe.selected_seeds,[12010000,12010004,12010007,12010010]));
    check(probe.constraint_row_indices.filter((i,k)=>
      probe.constraint_signs[k]*signal.bank(rows[i])<probe.required_margins[k]).length===16);
    const records=out.probes[rep]={};
    const plans=[['original',[], 'bank'],...add.map(t=>[name(t),[t],'bank']),
      ['bank40',add,'bank'],['single40',add,'single'],['ema40',add,'ema'],
      ['quintic80',fifth,'bank']];
    for(const [key,terms,source] of plans) {
      const {H,scale}=design(rows,rep,terms,source);
      check(eq(scale.slice(0,24),probe.rms));
      const {A,rhs,w,mu}=problem(rows,rep,H,scale,prior,probe);
      const {dual,edit,it}=solve(A,rhs,scale);
      const W=w.map((v,j)=>Math.fround((v+edit[j])/2));
      const bound=lower(A,mu,w,scale,dual);
      const stored=witness(H,rows,probe,W,w,scale);
      check(!(stored.in_budget && bound.excludes4),'inconsistent certificate');
      records[key]={dimension:w.length,iterations:it,...bound,...stored,
        dual:dual.flatMap((x,i)=>x>0?[[i,x]]:[]),
        positive_f32:W.flatMap((x,j)=>x!==0?[[j,x]]:[])};
      if(key==='original'||key==='m')
        records[key].archived_dual=lower(A,mu,w,scale,
          probe.exact_required_margin_dual.unscaled_nonnegative_multipliers);
    }
  }
  return out;
}

if(require.main===module) {
  const root=process.argv[2]||join(__dirname,'..');
  process.stdout.write(JSON.stringify(run(...loadInputs(root)))+'\n');
}
