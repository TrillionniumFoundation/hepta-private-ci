'use strict';
// Independent retrospective replay of the fixed snapshot. Standard Node.js only.
const ok=require('node:assert/strict').ok;
const fs=require('node:fs'),path=require('node:path');
const digest=b=>require('node:crypto').createHash('sha256').update(b).digest('hex');
const gunzip=b=>require('node:zlib').gunzipSync(b);
const str=b=>b.toString('utf8');
ok(process.argv.length===3,'node clock_audit.cjs <snapshot-root>');
const read=n=>fs.readFileSync(path.join(process.argv[2],n));
function pcg64(seed){
  // NumPy SeedSequence specialized to a single unsigned 32-bit seed.
  const mix=(a,b)=>{const u=Math.imul(0xca01f9dd,a)-Math.imul(0x4973f715,b);return u^(u>>>16)};
  let h=0x43b0d7e5;
  const stir=(n,m)=>{n^=h;h=Math.imul(h,m);n=Math.imul(n,h);return n^(n>>>16)};
  const pool=[seed,0,0,0].map(n=>stir(n,0x931e8875));
  for(let i=0;i<4;i++)for(let j=0;j<4;j++)if(i!==j)pool[j]=mix(pool[j],stir(pool[i],0x931e8875));
  h=0x8b51f9dd;
  const u32=Array.from({length:8},(_,i)=>BigInt(stir(pool[i%4],0x58f38ded)>>>0));
  const word=i=>u32[i]+(u32[i+1]<<32n);
  const u128=i=>(word(i)<<64n)+word(i+2);
  const mask=(1n<<128n)-1n,lo=(1n<<64n)-1n,inc=(u128(4)<<1n)|1n;
  let state=0n;
  const advance=()=>{state=(state*0x2360ed051fc65da44385df649fccf645n+inc)&mask};
  advance();state+=u128(0);advance();
  return ()=>{
    advance();
    const r=state>>122n,w=((state>>64n)^state)&lo;
    return Number((((w>>r)|(w<<(64n-r)))&lo)>>11n)/2**53;
  };
}
function panel(i){
  const n=i%2?96:32,f=i<18?'stationary':['forced_switch','hazard_shift','reliability_shift'][Math.floor((i-18)/2)];
  const p=i<18?[.65,.8,.95][Math.floor(i/6)]:i>=22?.95:.8;
  const h=i<18?[0,.03125,.125][Math.floor(i/2)%3]:i>=22?.03125:0;
  return {n,f,p,h};
}
function sig(r,c,b){
  const text='{"dtype": "<f8", "shape": ['+r+', '+c+']}';
  const data=new Uint8Array(text.length+b.length);
  for(let i=0;i<text.length;i++)data[i]=text.charCodeAt(i);
  data.set(b,text.length);
  return digest(data);
}
function generate(i,j){
  const {n,f,p,h}=panel(i),seed=881000+1000*i+j,r=pcg64(seed);
  const flips=Array.from({length:n},r),noise=Array.from({length:n},r);
  const bytes=new Uint8Array(n*31*8),v=new DataView(bytes.buffer);
  for(let pos=0;pos<bytes.length;pos+=8)v.setFloat64(pos,2*r()-1,true);
  const nuisance=sig(n,31,bytes);
  return [1,-1].map(mirror=>{
    const a=new Uint8Array((n+1)*32*8),q=new DataView(a.buffer),obs=[],truth=[];
    let y=mirror;
    for(let t=0;t<n;t++){
      const hazard=f==='hazard_shift'&&t>=n/2?.25:h,rate=f==='reliability_shift'&&t>=n/2?.6:p;
      if(t&&(f==='forced_switch'?t===3*n/4:flips[t]<hazard))y=-y;
      const x=noise[t]<rate?y:-y;
      truth.push(y);obs.push(x);q.setFloat64(256*t,x,true);
      a.set(bytes.subarray(248*t,248*(t+1)),256*t+8);
    }
    return {seed,mirror,truth,obs,nuisance,input:sig(n+1,32,a),bytes:a};
  });
}

  const C={};
  for (const [name,d] of [['fast',.5],['slow',.05]]) {
    const p=(d-.02)/.98;
    const dt=.02+.98/(1+Math.exp(-Math.fround(Math.log(p/(1-p)))));
    C[name]=[-1,0,1].map(x=>{
      const y=.825-x/(4*Math.sqrt((x*x+1)/4+.000001));
      const z=Math.exp(-y),g0=-Math.expm1(-y);
      const c=g0*g0*(469/2474*(2+z)+2944/11133*(3+2*z+z*z))+640/3711*(y*z**4-g0);
      const p=(1+3*y)*Math.exp(-3*y),h=(.625+.5*y)*z*z;
      const lam=.5+h,eq=.5/lam,B=Math.exp(-.75*dt),A=Math.exp(-lam*dt);
      const g=.1875*h*(B-A)/(lam-.75);
      return {B,A,g,r:(1-B)*(3*c+9*p+4*eq*h)/16-g*eq,s:(1-A)*eq};
    });
  }

const names=['fast','slow'],coeff=names.map(n=>C[n]);
const scale=coeff.map(([a,b,c])=>6*Math.fround(1/3)*(.5*(c.g-a.g)+c.r-a.r)/(1-b.B));
function probabilities(){
  const states=coeff.map(()=>Array.from({length:4},()=>[.5,.5,.5]));
  const ew=[0,0],scores=[0,0];
  const priors={hcsn:[1,1,1],ewma:[1,1,1],fixed:[1,1,1]};
  const bank=[12n,15n,18n].flatMap(p=>[0n,1n,5n,15n].map(h=>({p,h,P:1n,N:1n})));
  const prob=x=>.01+.98/(1+Math.exp(-4*x));
  let last=0,count=0,total=0;
  const gate=k=>{const w=priors[k],s=w[0]+w[1]+w[2];return w.map(v=>v/s)};
  function query(){
    const obs={uniform:.5,last:prob(last),majority:prob(count?total/count:0)};
    for(const [k,m] of [['hcsn',scores],['ewma',ew],['fixed',ew.map((v,i)=>v*scale[i])]]){
      const w=gate(k),f=prob(m[0]),s=prob(m[1]);
      obs[k+'_fast']=f;obs[k+'_slow']=s;
      obs[k+'_mix']=w[0]*f+w[1]*s+w[2]*.5;obs[k+'_equal']=(f+s+.5)/3;
    }
    let A=0n,D=0n;
    for(const z of bank){
      z.u=(50n-z.h)*z.P+z.h*z.N;
      z.v=(50n-z.h)*z.N+z.h*z.P;
      A+=z.p*z.u+(20n-z.p)*z.v;D+=20n*(z.u+z.v);
    }
    obs.unknown_bayes=Number(A)/Number(D);
    return {obs,hmmClass:2n*A>D?1:-1,hmmTie:2n*A===D};
  }
  function ingest(x,p){
    for(const k of Object.keys(priors)){
      const w=priors[k];
      const a=p[k+'_fast'],b=p[k+'_slow'];
      w[0]*=x>0?a:1-a;w[1]*=x>0?b:1-b;w[2]*=.5;
    }
    for(const z of bank){
      const a=x>0?z.p:20n-z.p;
      z.P=z.u*a;z.N=z.v*(20n-a);
    }
    total+=x;last=x;count++;advance(x);
  }
  function advance(x){
    for(let i=0;i<2;i++){
      const set=states[i],c=coeff[i],B=c[1].B;
      ew[i]=B*ew[i]+(1-B)*x;
      for(let j=0;j<4;j++){
        const t=c[j===0?1+x:j===1?1-x:1],a=set[j];
        a[1]=t.B*a[1]+t.g*a[0]+t.r;
        a[0]=t.A*a[0]+t.s;
        a[2]=Math.exp(-1)*a[2]+(1-Math.exp(-1))*a[1];
      }
      scores[i]=6*Math.fround(1/3)*(set[0][1]-set[1][1]);
    }
  }
  function close(){
    advance(0);
    const out={uniform:0,last,majority:total};
    for(const [k,m] of [['hcsn',scores],['ewma',ew],['fixed',ew.map((v,i)=>v*scale[i])]]){
      const w=gate(k);
      out[k+'_fast']=m[0];out[k+'_slow']=m[1];
      out[k+'_mix']=w[0]*m[0]+w[1]*m[1];out[k+'_equal']=(m[0]+m[1])/3;
    }
    let A=0n,D=0n;
    for(const z of bank){A+=z.P-z.N;D+=z.P+z.N}
    out.unknown_bayes=Number(A)/Number(D);
    return {out,weights:bank.map(z=>Number(z.P+z.N)/Number(D)),hmmClass:A>0n?1:-1,hmmTie:A===0n};
  }
  return {query,ingest,gate,close,scores,ew,states};
}

function scan(loadRows) {
  const pieces=new Uint8Array(13000000),fixedDifferences=[];let offset=0;
  const cohorts={},paired={},hmm={ties:0,tiePositive:0,otherFlips:0,terminalTies:0},err={};
  const archived={},disagreements={},rescored={};
  let rows=0,N=0,calls=0,terminalFlips=0;
  const sign=x=>x>0?1:-1,hit=(score,y)=>Number(sign(score)===y);
  function near(k,a,b){
    const diff=Math.abs(a-b);
    if(!(diff<1e-10))throw Error(k+' '+a+' vs '+b);
    err[k]=Math.max(err[k]||0,diff);
  }
  function vectors(k,u,v){
    ok(u.length===v.length);for(let i=0;i<u.length;i++)near(k,u[i],v[i]);
  }
  function tick(r,i,j){
    const spec=panel(i),n=spec.n,s=r.scenario;
    ok(s.index===i&&s.kind===spec.f&&s.p===spec.p&&s.hazard===spec.h&&s.n===n);
    ok(r.pair===j.pair&&r.seed===j.seed&&r.mirror===j.mirror);
    ok(r.truth_for_evaluation.join()===j.truth.join()&&r.observations.join()===j.obs.join());
    const header=s.name+':'+r.pair+':'+r.mirror+':';
    for(let h=0;h<header.length;h++)pieces[offset++]=header.charCodeAt(h);
    pieces.set(j.bytes,offset);offset+=j.bytes.length;
    const y=j.truth[n-1],t=r.result,o=t.terminal,p=probabilities();
    ok(t.input_hash===j.input&&r.nuisance_hash===j.nuisance&&r.target_for_evaluation===y);
    ok(t.transcript.length===n&&o.gate_weights_unchanged_by_query&&o.actual_forward_calls===2*(n+1));
    rows++;N+=n;calls+=o.actual_forward_calls;
    const logits={},brier={},accuracy={},official={};
    for(let k=0;k<n;k++){
      const {forecast:f,observed:z}=t.transcript[k],{obs,hmmClass,hmmTie}=p.query();
      const x=j.obs[k];ok(k===f.index&&x===z.observation);
      for(const name of names){
        ok(f.core_cursors_before[name]===k&&z.core_cursors_after[name]===k+1);
        ok(f.core_ids_before[name]===o.core_ids[name]&&o.core_ids[name]===t.models[name].core_id);
      }
      if(hmmTie){hmm.ties++;ok(k===0)}
      for(const family of ['hcsn','ewma'])vectors('prior',p.gate(family),f[family+'_weights_before']);
      vectors('margin',p.scores,f.hcsn_margins_before);vectors('scalar',p.ew,f.ewma_scalars_before);
      for(const [name,a] of Object.entries(obs)){
        const loss=-Math.log(x===1?a:1-a);
        const cast=name==='unknown_bayes'?hmmClass:sign(a-.5);
        logits[name]=(logits[name]||0)+loss;
        brier[name]=(brier[name]||0)+(a-Number(x===1))**2;
        accuracy[name]=(accuracy[name]||0)+Number(cast===x);
        if(name.startsWith('fixed_'))continue;
        const b=f.probabilities[name],orig=sign(b-.5);
        near('forecast',a,b);near('loss',loss,z.losses[name]);
        archived[name]=(archived[name]||0)+Number(orig===x);
        official[name]=(official[name]||0)+Number(orig===x);
        if(cast!==orig)disagreements[name]=(disagreements[name]||0)+1;
        if(name==='unknown_bayes'&&cast!==orig)hmm[hmmTie?'tiePositive':'otherFlips']++;
      }
      p.ingest(x,obs);
      for(const family of ['hcsn','ewma'])vectors('posterior',p.gate(family),z[family+'_weights_after']);
    }
    const v=o.online_state,observed=j.obs.reduce((a,b)=>a+b,0);
    ok(v.closed&&!v.pending&&v.observations===n&&v.bayes_observations===n&&
       v.observation_sum===observed&&v.last===j.obs[n-1]&&Math.abs(observed-v.last)<=n-1);
    for(const key of ['hcsn','ewma','bayes']){
      const L=o[key+(key==='bayes'?'_component_losses':'_expert_losses')];
      const M=o[key+'_internal_mixture_loss'],w=v[key+'_log_weights'];
      for(let i=0;i<L.length;i++)near('loss_weight_identity',w[i],M-L[i]-Math.log(L.length));
    }
    for(const i of [0,4,8]){
      const rate=v.bayes_hypothesis_p[i];
      ok(v.bayes_hypothesis_h[i]===0);
      near('zero_hazard_identity',v.bayes_log_odds[i],observed*Math.log(rate/(1-rate)));
    }
    const {out,weights,hmmTie}=p.close();
    if(hmmTie)hmm.terminalTies++;
    vectors('HMMweights',weights,o.bayes_weights);
    for(const [u,name] of names.entries()){
      const q=o.complete_core_states[name],st=p.states[u];
      ok(q.cursor===n+1&&q.physical_time===n+1&&q.receipt===0&&q.receipt_cursor===-1);
      vectors('boundary',st.map(v=>v[1]),q.boundary[0]);
      vectors('ready',st.map(v=>v[0]),q.ready[0]);
      vectors('theta',st.map(v=>v[2]),q.memory.flat());
    }
    for(const [k,value] of Object.entries(out)){
      if(!k.startsWith('fixed_')){
        near('terminal',value,o.scores[k]);near('pathLoss',logits[k],t.losses[k]);near('pathBrier',brier[k],t.brier_sum[k]);
        ok(official[k]===t.next_observation_correct[k]);
        if(sign(value)!==sign(o.scores[k]))terminalFlips++;
      }
      for(const group of ['all',s.kind,'n'+n]){
        const table=cohorts[group]??={};
        const v=table[k]??={logloss:0,brier:0,next:0,last:0};
        v.logloss+=logits[k];v.brier+=brier[k];v.next+=accuracy[k];v.last+=hit(value,y);
      }
    }
    if(sign(out.hcsn_mix)!==sign(out.fixed_mix))fixedDifferences.push([s.name,r.pair,r.mirror,y,out.hcsn_mix,out.fixed_mix]);
    for(const [key,a,b] of [['fast_mix','hcsn_fast','hcsn_mix'],['scaled_mix','fixed_mix','hcsn_mix'],['old_scaled','ewma_mix','fixed_mix']]){
      const v=paired[key]??={loss:0,repair:0,both:0,neither:0};
      v[hit(out[a],y)?hit(out[b],y)?'both':'loss':hit(out[b],y)?'repair':'neither']++;
    }
    for(const key of ['fixed_mix','hcsn_mix','unknown_bayes']){
      const item=rescored[key]??={sessionExcess:0,wins:0};
      item.sessionExcess+=logits[key]-logits.hcsn_fast;item.wins+=Number(logits[key]<logits.hcsn_fast);
    }
  }
  for(let i=0;i<24;i++){
    const data=loadRows(i);ok(data.length===32);
    for(let pair=0;pair<16;pair++)for(const [h,g] of generate(i,pair).entries()){
      tick(data[2*pair+h],i,{...g,pair});
    }
  }
  for(const m of Object.values(cohorts.all)){
    m.logloss/=N;m.brier/=N;
  }
  return {rows,events:N,calls,dataset:digest(pieces.subarray(0,offset)),fixedDifferences,scale,hmm,err,archived,disagreements,terminalFlips,
      all:cohorts.all,breakdown:Object.fromEntries(Object.entries(cohorts).filter(([k])=>k!=='all').map(([k,v])=>[k,
        Object.fromEntries(['hcsn_fast','hcsn_mix','fixed_mix','ewma_mix','unknown_bayes'].map(m=>[m,v[m].last]))])),
      paired,rescored};
}

function metadata(){
  const [M,A]=['ROW_MATCHES','ALIGNMENT_RECORDS'].map(n=>json('b/author/results/'+n+'_V1.json').rows);
  const cent=s=>{const p=s.split('.');ok(/^\d+(\.\d+)?$/.test(s));const f=(p[1]||'').padEnd(2,'0');ok(!/[1-9]/.test(f.slice(2)));return 100*Number(p[0])+Number(f.slice(0,2))};
  const map=new Map(),split={},status={};let segments=0,joins=0,hits=0;
  for(const r of A){
    ok(!map.has(r.member)&&!r.media_sync_verified&&r.explicit_time_units==null&&r.explicit_time_origin==null);
    map.set(r.member,r.sha256);ok(r.segment_count===r.segments.length);
    let end=null;
    for(const s of r.segments){
      const start=cent(s.offset_literal),period=cent(s.duration_literal);ok(period>0);
      if(end!=null){ok(start===end);joins++}
      end=start+period;segments++;
    }
  }
  for(const [i,r] of M.entries()){
    const hit=map.has(r.expected_member);
    ok(r.row_index_zero_based===i%100);
    ok(hit===r.exact_literal_match&&(map.get(r.expected_member)??null)===r.alignment_sha256);
    ok(!r.physical_media_identity_verified);
    const a=split[r.split]??=[0,0],b=status[r.raw.STATUS]??=[0,0];
    a[0]+=Number(hit);a[1]++;b[0]+=Number(hit);b[1]++;hits+=Number(hit);
  }
  const requested=new Set(M.map(r=>r.expected_member));
  return {matches:hits,rows:M.length,alignments:map.size,extra:[...map.keys()].filter(s=>!requested.has(s)).length,
    split,status,segments,joins,real_media_evaluated:false};
}
function joint(){
  const q=json('j/actual/science/QUALIFICATION.json');
  const all=[...q.candidate_cases,...q.reference_cases];
  ok(q.passed&&q.candidate_cases.length===26&&q.reference_cases.length===8&&all.every(r=>r.passed&&r.checks.every(k=>k.passed)));
  const cases=q.candidate_cases.filter(r=>r.outcome==='RETURNED');
  ok(cases.length===8);
  const gcd=(a,b)=>b?gcd(b,a%b):a;
  function rat(n,d=1n){
    ok(d!==0n);const g=gcd(n<0n?-n:n,d);return [n/g,d/g];
  }
  const hex=x=>x[0]==='-'?-BigInt('0x'+x.slice(1)):BigInt('0x'+x);
  function read(x){
    if(x==null||typeof x!=='object')return x;
    if(x.$fraction)return rat(...x.$fraction.map(hex));
    if(x.$tuple)return x.$tuple.map(read);
    return Object.fromEntries(Object.entries(x.fields||x).map(([k,v])=>[k,read(v)]));
  }
  const Z=rat(0n),add=([a,b],[c,d])=>rat(a*d+b*c,b*d),neg=([a,b])=>[-a,b];
  const mul=([a,b],[c,d])=>rat(a*c,b*d),div=([a,b],[c,d])=>rat(a*d,b*c);
  const sum=T=>T.reduce(add,Z),sq=a=>mul(a,a);
  let exact=0,branches=0,firstOrder=0,secondOrder=0;
  function eq([a,b],[c,d]){ok(a*d===b*c);exact++}
  const quad=(u,M,v)=>sum(u.map((a,i)=>sum(v.map((b,j)=>mul(M[i][j],mul(a,b))))));
  for(const {id} of cases){
    const path='j/actual/science/cases/'+id+'/';
    const h=read(json(path+'ENTERED.json').input),w=read(json(path+'OBSERVED.json').result);
    const B=h.belief,U=h.belief_direction,means=[],directions=[],seconds=[],derivatives=[];
    ok(h.critics.length===w.branches.length);
    for(const [k,M] of h.critics.entries()){
      const z=w.branches[k];branches++;
      const vec=(b,K)=>B.map((_,j)=>sum(b.map((x,i)=>mul(x,K[i][j][k]))));
      const m=vec(B,h.kernel),d=vec(U,h.kernel),e=vec(B,h.kernel_direction),g=d.map((a,i)=>add(a,e[i]));
      const p=sum(m),t=sum(g);eq(p,z.probability);eq(t,z.probability_direction);
      m.forEach((a,i)=>{eq(a,z.mass[i]);eq(g[i],z.mass_direction[i])});
      let val=Z,dv=Z;
      if(p[0]){
        ok(z.kind==='POSITIVE_MASS');
        const x=m.map(a=>div(a,p)),dx=g.map((a,i)=>div(add(a,neg(mul(t,x[i]))),p));
        x.forEach((a,i)=>eq(a,z.posterior[i]));
        val=quad(x,M,x);dv=add(quad(dx,M,x),quad(x,M,dx));
        eq(val,z.critic_value);
      }else if(t[0]){
        firstOrder++;ok(z.kind==='FIRST_ORDER_SUPPORT_BIRTH'&&t[0]>0n);
        const x=g.map(a=>div(a,t));x.forEach((a,i)=>eq(a,z.birth_posterior[i]));
        val=quad(x,M,x);eq(val,z.birth_critic_value);
      }else{
        ok(z.kind==='ZERO_FIRST_ORDER_MASS');
        const curvature=sum(vec(U,h.kernel_direction));if(curvature[0]>0n)secondOrder++;
      }
      const a=mul(p,val),b=mul(p,sq(val)),da=add(mul(t,val),mul(p,dv)),db=add(mul(t,sq(val)),mul(mul(rat(2n),a),dv));
      eq(a,z.first);eq(b,z.second);eq(da,z.first_direction);eq(db,z.second_direction);
      means.push(a);directions.push(da);seconds.push(b);derivatives.push(db);
    }
    const M=sum(means),D=sum(directions),S=sum(seconds),T=sum(derivatives);
    eq(M,w.mean);eq(D,w.mean_direction);eq(S,w.second_moment);eq(T,w.second_moment_direction);
    eq(add(S,neg(sq(M))),w.variance);eq(add(T,neg(mul(rat(2n),mul(M,D)))),w.variance_direction);
  }
  return {positive:cases.length,rejections_as_archived:q.candidate_cases.length-cases.length,
    checks_as_archived:all.reduce((a,x)=>a+x.checks.length,0),branches,exact,firstOrder,secondOrder};
}

const prefixes={"b":"research/ndu_portfolio_continuation_20261229/natural_inputs/b04_zenodo_alignment_v1/","j":"research/ndu_portfolio_continuation_20261229/natural_inputs/joint_mass26_actual_v1/","c":"tools/hcsn/clock_organ_20261230/","o":"tools/hcsn/clock_organ_owner_20261230/"};
const get=path=>read(prefixes[path[0]]+path.slice(2)),json=path=>JSON.parse(str(get(path)));
function audit(){
  const folder='c/results/',manifest=get(folder+'INDEX.json');
  ok(digest(manifest)==='f9c1fe21944628e986f3ccb5a38fe72097ed259bf0d8c3444bf5e5d6b4ee44c2');
  const index=JSON.parse(str(manifest)),archive=json(folder+'QUALIFICATION.json');
  ok(index.protocol_commit===archive.protocol_commit&&index.artifact_commit===archive.artifact_commit);
  const sources=Object.entries(archive.source_sha256);
  for(const [name,expected] of sources)ok(digest(read(name))===expected,name);
  const shard=i=>'EPISODES_s'+String(i).padStart(2,'0')+'.jsonl.gz';
  const failed='FAILED_'+shard(20);
  const load=name=>{const f=index.files.find(a=>a.path===name),bin=get(folder+name);
    ok(digest(bin)===f.sha256&&bin.length===f.bytes,name);
    if(f.encoding!=='gzip')return bin;
    const raw=gunzip(bin),hash=digest(raw),refs=index.logical_raw_files.filter(r=>r.archive_path===name);
    ok(refs.length>0&&refs.every(a=>a.uncompressed.bytes===raw.length&&a.uncompressed.sha256===hash),name);
    return raw;
  };
  for(const f of index.files)if(f.encoding!=='gzip')load(f.path);
  const fragment=load(failed),completeRows=fragment.reduce((a,b)=>a+Number(b===10),0);
  const trailing=fragment.subarray(fragment.lastIndexOf(10)+1);
  ok(completeRows===24&&trailing.length===52030);
  ok(digest(trailing)===index.logical_raw_files.find(r=>r.archive_path===failed).jsonl.bad_lines[0].sha256);
  const study=scan(i=>{
    const raw=load(shard(i));
    if(i===20)ok(raw.length>fragment.length&&fragment.every((b,j)=>raw[j]===b));
    return str(raw).trim().split('\n').map(JSON.parse);
  });
  ok(study.dataset===archive.dataset_input_sha256);
  ok(study.rows===archive.episodes&&study.calls===archive.main_model_forward_calls&&study.events===archive.observed_events);
  ok(study.terminalFlips===0);
  for(const [name,t] of Object.entries(archive.tables.all)){
    const a=study.all[name];
    ok(t.terminal_correct===a.last&&t.next_observation_correct===study.archived[name],name);
    ok(Math.abs(t.mean_log_loss_per_observation-a.logloss)<1e-10&&Math.abs(t.mean_brier-a.brier)<1e-10,name);
  }
  return {snapshot:'221562eb2de129fc513cae91e96b9c840f1ee4aa',protocol:archive.protocol_commit,identity_checks:{archive_files:index.files.length,sources:sources.length,
    fragment_bytes:fragment.length,completeRows,trailing_bytes:trailing.length,shared_shards:index.logical_raw_files.filter(r=>r.reuses_recovery_archive).length},
    study,b04:metadata(),joint26:joint()};
}
console.log(JSON.stringify(audit(),null,2));
