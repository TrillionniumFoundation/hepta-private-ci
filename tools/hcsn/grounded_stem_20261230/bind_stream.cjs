'use strict';
// Fixed-query streaming forms of the two role heads. No dependency on a label.
const ok=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const sha=x=>require('node:crypto').createHash('sha256').update(x).digest('hex');
const seed='a5f32a0e74d06c8c6abd3b0824c5c6353bb320a9';
const sourceHashes={'bind_attend.cjs':'fb123bcf3b5123523b1fac1d948c44e9c862d6ee39f26cf16330f67e0f7555fc',
  'bind_holdout.cjs':'35e25c04540d86c226ba40e02c9bf024c18e58b7eb4e0d49384e37b35da7bda1',
  'evidence_bind.cjs':'fe769765d684aea4e2f289d7a372936586294ad3e74b0543c7e7227f0baf47e2'};
for(const [file,h] of Object.entries(sourceHashes))ok.equal(sha(fs.readFileSync(path.join(__dirname,file))),h);
const old=require('./bind_attend.cjs');
const weightHash=sha(JSON.stringify(old.weights));
ok.equal(weightHash,'bf2618864eb30c3afe505877d892cbbd0eeb16976309783b1acdafe8bbe20b86');
const modes=['absolute','relative','relative32','wide','masked','plain'];
const TAU=2**-24,RHO=Math.exp(-2);
const decode=f=>Math.abs(f)<=TAU?0:Math.sign(f);
const identity=x=>x;
function read(x,y,F=identity) {
  // Same surviving ReLU terms as H,O. stable is a diagnostic rearrangement.
  const score=F(Math.abs(F(x+y))-Math.abs(F(x-y)));
  const stable=F(2*Math.sign(x)*Math.sign(y)*Math.min(Math.abs(x),Math.abs(y)));
  return {x,y,score,output:decode(score),stable,stableOutput:decode(stable)};
}
function stream(mode='relative',origin=0){
  ok.ok(modes.includes(mode),'unknown mode');
  const round32=mode==='relative32',F=round32?Math.fround:identity;
  const absolute=mode==='absolute',masked=mode==='masked';
  const gain=mode==='wide'?131072:32768;
  const shift=absolute||mode==='plain'?0:2;
  // Per-head triples: running reference key (or forgotten scale), mass, weighted sum.
  const q=round32?new Float32Array(6):new Float64Array(6);
  if(!masked)q[0]=q[3]=-Infinity;
  function head(j,x,position) {
    x=F(x);
    if(masked){
      // Exact role mask. Skipped positions still count in relative time.
      const r=q[j]*RHO;
      if(x===0){q[j]=r;return}
      q[j]=1;q[j+1]=1+r*q[j+1];q[j+2]=x+r*q[j+2];
      return;
    }
    const key=F(gain*Math.min(Math.abs(x),.5)+position);
    const prev=F(q[j]-shift),m=Math.max(prev,key);
    const a=prev===m?1:F(Math.exp(F(prev-m)));
    const b=key===m?1:F(Math.exp(F(key-m)));
    q[j]=m;q[j+1]=F(F(a*q[j+1])+b);q[j+2]=F(F(a*q[j+2])+F(b*x));
  }
  function push(u,v){
    const p=absolute?2*(origin++):0;
    head(0,u,p);head(3,v,p);
  }
  function value(){
    return read(q[1]?F(q[2]/q[1]):0,q[4]?F(q[5]/q[4]):0,F);
  }
  function finish(){push(0,0);return value()}
  return {push,value,finish,bytes:q.byteLength+(absolute?8:0)};
}
function attend(input,mode='relative',origin=0){
  const z=stream(mode,origin);
  for(const [u,v] of input)z.push(u,v);
  return z.finish();
}
// Explicit expanded KV diagnostic outside the frozen 4096-input guard.
// It is not the frozen implementation. No mutation of that implementation.
function expanded(input){
  const N=input.length+1,kv=new Float64Array(4*N);
  let peak0=-Infinity,peak1=-Infinity;
  for(let i=0;i<N;i++){
    const u=i<N-1?input[i][0]:0,v=i<N-1?input[i][1]:0;
    const a=32768*Math.min(Math.abs(u),.5)+2*i,b=32768*Math.min(Math.abs(v),.5)+2*i;
    peak0=Math.max(peak0,a);peak1=Math.max(peak1,b);
    kv[4*i]=a;kv[4*i+1]=b;kv[4*i+2]=u;kv[4*i+3]=v;
  }
  let s=0,t=0,x=0,y=0;
  for(let i=0;i<N;i++){
    const a=Math.exp(kv[4*i]-peak0),b=Math.exp(kv[4*i+1]-peak1);
    s+=a;t+=b;x+=a*kv[4*i+2];y+=b*kv[4*i+3];
  }
  return read(x/s,y/t);
}

// An independent streaming syntax gate. Never tracks sign, returns only admission.
function guard(tail=64){
  let phase=0,gap=0,wait=0;
  return {
    push(u,v){
      if(phase===4)return;
      if((u&&v)||((u||v)&&Math.abs(u||v)<.5)){phase=4;return}
      const role=u?1:v?2:0;
      if(!role){
        if(phase===3){if(++wait>=tail)phase=4}
        else if(phase)gap=Math.min(513,gap+1);
      }else if(!phase||phase===role){phase=role;gap=0}
      else if(phase===3||gap>512)phase=4;
      else phase=3;
    },
    accepted(){return phase!==4}
  };
}
function target(row,tail){
  ok.ok(typeof row.group==='string'&&row.group.length&&Array.isArray(row.events));
  const e=row.events;
  let first=0,last=-1,prior=-1,once=false,bad=false,other=0;
  for(let i=0;i<e.length;i++){
    const p=e[i];
    ok.ok(Array.isArray(p)&&p.length===2&&p.every(x=>Number.isFinite(x)&&Math.abs(x)<=1));
    const [u,v]=p;if(!u&&!v)continue;
    const r=u?1:2;
    if((u&&v)||Math.abs(u||v)<.5||once)bad=true;
    if(!first)first=r;
    if(first!==r){once=true;other=i}
    prior=last;last=i;
  }
  if(bad)return {y:0,kind:'invalid'};
  if(!once)return {y:0,kind:'missing'};
  if(other-prior-1>512||e.length-other>tail)return {y:0,kind:'invalid'};
  return {y:Math.sign(e[prior][first-1])*Math.sign(e[other][2-first]),kind:'binary',age:e.length-prior};
}
function compare(rows,tail=64,trace=false,frozen=false){
  ok.ok(rows.length>0&&[64,4096,8192,16384].includes(tail));
  const counts={},checks={},records=[],byAge={},lengths={};
  let frames=0,maxEvents=0;
  const baseline=frozen?require('./evidence_bind.cjs').report(rows,true).records:null;
  function pair(name,a,b){
    const q=checks[name]??={n:0,different_score:0,different_decision:0,max_abs_score_error:0};
    q.n++;q.different_score+=Number(a.score!==b.score);
    q.different_decision+=Number(a.output!==b.output);
    q.max_abs_score_error=Math.max(q.max_abs_score_error,Math.abs(a.score-b.score));
  }
  for(const [index,row] of rows.entries()){
    const {events:e}=row,truth=target(row,tail),n=e.length+1;
    const syntax=guard(tail);
    for(const [u,v] of e)syntax.push(u,v);
    const admitted=syntax.accepted();ok.equal(admitted,truth.kind!=='invalid');
    if(baseline){
      const p=baseline[index];ok.equal(p.target,truth.y);
      ok.equal(p.reason!=='valid'?'invalid':p.target?'binary':'missing',truth.kind);
    }
    frames+=n;maxEvents=Math.max(maxEvents,n);
    const bucket=truth.kind==='binary'?(truth.age<=4609?'binary_to_4609':truth.age<=8200?'binary_4610_8200':'binary_over_8200'):truth.kind;
    byAge[bucket]=(byAge[bucket]??0)+1;
    const results={};
    for(const m of modes)results[m]=attend(e,m);
    results.expanded=expanded(e);
    if(e.length<=4096){
      results.frozen=old.attend(e);
      results.frozen_plain=old.attend(e,false);
      for(const m of ['absolute','relative','expanded','relative32'])pair(m+'_vs_frozen',results[m],results.frozen);
      pair('plain_vs_frozen_plain',results.plain,results.frozen_plain);
    }
    pair('relative_vs_expanded',results.relative,results.expanded);
    pair('absolute_vs_expanded',results.absolute,results.expanded);
    pair('relative32_vs_relative',results.relative32,results.relative);
    const report=counts[truth.kind]??={n:0,methods:{}};
    report.n++;
    for(const [mode,z] of Object.entries(results)){
      const p=report.methods[mode]??={n:0,raw:0,checked:0,zero:0};
      p.n++;p.raw+=Number(z.output===truth.y);p.zero+=Number(z.output===0);
      p.checked+=Number((admitted?z.output:0)===truth.y);
      if(truth.kind==='binary')p.min_signed=Math.min(p.min_signed??Infinity,truth.y*z.score);
      if(mode==='relative32')p.stable_raw=(p.stable_raw??0)+Number(z.stableOutput===truth.y);
    }
    if(trace)records.push({index,group:row.group,frames:n,...truth,results});
  }
  for(const m of modes)lengths[m]=stream(m).bytes;
  return {n:rows.length,frames,maxEvents,tail,peak_KV_bytes:32*maxEvents,live_numeric_bytes:lengths,
    byAge,counts,checks,...(trace?{records}:{})};
}
function bench(rows,reps) {
  ok.ok(Number.isInteger(reps)&&reps>=1&&reps<=100);
  const methods=['expanded','absolute','relative','relative32','wide','masked'];
  if(rows.every(r=>r.events.length<=4096))methods.unshift('frozen');
  const clocks=Object.fromEntries(methods.map(m=>[m,[]])),checksum={};
  const frames=rows.reduce((s,r)=>s+r.events.length+1,0);
  for(let round=0;round<=reps;round++)for(let j=0;j<methods.length;j++){
    const m=methods[(j+round)%methods.length];
    const begin=process.hrtime.bigint();
    let k=0;
    for(const r of rows)k+=(m==='expanded'?expanded(r.events):m==='frozen'?old.attend(r.events):attend(r.events,m)).score;
    const ns=Number(process.hrtime.bigint()-begin);
    ok.ok(Number.isFinite(k));
    if(round){ok.equal(checksum[m],k);clocks[m].push(ns)}
    else checksum[m]=k;
  }
  const timing={};
  for(const [m,v] of Object.entries(clocks)){
    const u=[...v].sort((a,b)=>a-b),t=(u[Math.floor(reps/2)]+u[Math.floor((reps-1)/2)])/2;
    timing[m]={ns:v,median_ns_per_frame:t/frames,checksum:checksum[m]};
  }
  return {reps,warmup:1,frames,engine:process.versions.node,arch:process.arch,platform:process.platform,timing};
}

function rational(){
  // Integer Taylor interval at exactly 2, 16, 18.
  function exp(x){
    let num=1n,den=1n,z=1n;
    for(let j=1n;j<=70n;j++){z*=x;num=num*j+z;den*=j}
    const t=71n*(72n-x);
    return {num,den,upper:num*t+z*x*72n,base:den*t};
  }
  const a=exp(2n),b=exp(16n),c=exp(18n);
  ok.ok(1354n*a.num>10000n*a.den);
  ok.ok(b.upper<8900000n*b.base&&c.num>65000000n*c.den);
  ok.ok((10000n-3n*1354n)*(1n<<24n)>8900001n*10000n);
  ok.ok(2n*10000n*(1n<<24n)<65000000n*(10000n-1354n));
  return {lower:.5938/8900001,upper:2/(.8646*65000000),threshold:TAU};
}
function boundary(){
  const safe=rational(),tests=[];
  const blank=n=>Array.from({length:n},()=>[0,0]);
  // The older role has eight adverse predecessors. V arrives 513 steps later.
  for(const tail of [1,64,4096,7679,7687,7688,8192,16384,32263,32264]){
    const age=tail+513,series={};
    for(const s of [-1,1])for(const t of [-1,1])for(const flip of [false,true]){
      const base=[...Array(8).fill([-s,0]),[s*.5,0],...blank(512),[0,t],...blank(tail-1)];
      const e=flip?base.map(([x,y])=>[y,x]):base;
      const values={expanded:expanded(e)};
      for(const m of modes)values[m]=attend(e,m);
      for(const m of ['absolute','relative','expanded','wide','masked']){
        const horizon=m==='masked'?Infinity:m==='wide'?32776:8200;
        ok.equal(values[m].output,age<=horizon?s*t:0);
      }
      for(const [m,v] of Object.entries(values)){
        const r=series[m]??={signed:v.score*s*t,correct:0,zero:0};
        r.signed=Math.min(r.signed,v.score*s*t);
        r.correct+=Number(v.output===s*t);r.zero+=Number(v.output===0);
      }
    }
    tests.push({age,tail,n:8,series});
  }
  const a=[[1,0],[-.5,0],[0,1]],origin=2**53-8192;
  const alias64={origin,ordinary:attend(a),offset:attend(a,'absolute',origin)};
  ok.equal(alias64.ordinary.output,-1);ok.equal(alias64.offset.output,1);
  const f=Math.fround,i=2**24-8192;
  const k=i=>f(16384+f(2*f(i)));
  const alias32={origin:i,key_before:k(i),key_after:k(i+1)};
  ok.equal(k(i),k(i+1));
  // With a tied key and no competing mass in F32, x=(1-.5)/2, y=1.
  alias32.offset=read(f(f(1-.5)/2),1,f);
  ok.equal(alias32.offset.output,1);
  // F32 FFN cancellation with a relatively large second head.
  const e=[[.5,0],...blank(8198),[0,1]];
  const cancellation={age:8200,f64:attend(e),f32:attend(e,'relative32')};
  ok.equal(cancellation.f64.output,1);ok.equal(cancellation.f32.output,0);
  ok.equal(cancellation.f32.stableOutput,1);
  return {safe,tests,alias64,alias32,cancellation};
}

module.exports={stream,guard,attend,expanded,compare,boundary,bench};
if(require.main===module){
  const args=process.argv.slice(2),src=args.shift();
  const file=src==='--file'?args.shift():null;
  let tail=64,trace=false,reps=0;
  while(args.length){
    const op=args.shift();
    if(op==='--trace')trace=true;
    else if(op==='--tail')tail=Number(args.shift());
    else if(op==='--bench')reps=Number(args.shift());
    else throw Error('unknown option '+op);
  }
  if(src==='--bounds')console.log(JSON.stringify(boundary(),null,2));
  else{
    const frozen=src==='--frozen';
    ok.ok(frozen||file,'use --file panel.jsonl [--tail 64|4096|8192|16384] [--trace] [--bench N] or --frozen or --bounds');
    let raw,rows;
    if(frozen){
      ok.equal(tail,64);
      rows=require('./bind_holdout.cjs').make(seed);
      raw=rows.map(r=>JSON.stringify(r)+'\n').join('');
      ok.equal(sha(raw),'8b912bcb8c49cd9008843577fa89345cd9b5673b54248e44a917afc0fba22cc0');
    }else{
      raw=fs.readFileSync(file);
      rows=raw.toString('utf8').split(/\r?\n/).filter(t=>t.trim()).map(t=>JSON.parse(t));
    }
    const report={frozen_seed:frozen?seed:null,input_sha256:sha(raw),weight_sha256:weightHash,
      ...compare(rows,tail,trace,frozen)};
    if(reps)report.benchmark=bench(rows,reps);
    console.log(JSON.stringify(report,null,2));
  }
}
