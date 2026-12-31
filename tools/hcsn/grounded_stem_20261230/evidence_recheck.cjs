'use strict';
// Run from any directory with one argument, the read-only 7df9370e snapshot root.
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const {gunzipSync,inflateRawSync}=require('node:zlib');
const ok=require('node:assert/strict').ok;
ok(process.argv.length===3,'usage: node evidence_recheck.cjs <main-snapshot-root>');
const str=b=>Buffer.from(b).toString('utf8');
const file=path=>readFileSync(join(process.argv[2],path));
const bin=name=>file('tools/hcsn/evidence_cell_20261230/results/'+name);
const digest=b=>createHash('sha256').update(b).digest('hex');
const gunzip=b=>gunzipSync(b);
const inflate=(b,n)=>inflateRawSync(b,{maxOutputLength:n});

function npy(bin) {
  const view=new DataView(bin.buffer,bin.byteOffset,bin.length);
  ok(str(bin.subarray(1,6))==='NUMPY'&&bin[6]===1);
  const i=10+view.getUint16(8,true),meta=str(bin.subarray(10,i));
  const dtype=meta.match(/'descr': '([^']+)'/)[1];
  const shape=meta.match(/'shape': \(([^)]*)/)[1].split(',').map(x=>x.trim()).filter(Boolean).map(Number);
  ok(meta.includes("'fortran_order': False"));
  const raw=bin.subarray(i);
  return {shape,dtype,raw};
}

function unpack(bin){
  // Pinned NPZ, classic central directory and possibly ZIP64 local headers.
  const d=new DataView(bin.buffer,bin.byteOffset,bin.length);
  const w=i=>d.getUint16(i,true),u=i=>d.getUint32(i,true),end=bin.length-22;
  ok(u(end)===0x06054b50);
  let p=u(end+16); const dict={};
  for(let k=0;k<w(end+10);k++) {
    ok(u(p)===0x02014b50);
    const n=str(bin.subarray(p+46,p+46+w(p+28)));
    const off=u(p+42),start=off+30+w(off+26)+w(off+28),method=w(p+10);
    ok(u(off)===0x04034b50&&[0,8].includes(method)&&n.endsWith('.npy')&&!Object.hasOwn(dict,n));
    const bytes=bin.subarray(start,start+u(p+20)),raw=method===8?inflate(bytes,u(p+24)):bytes;
    ok(raw.length===u(p+24));
    dict[n]=npy(raw);
    p+=46+w(p+28)+w(p+30)+w(p+32);
  }
  ok(p===end);
  return dict;
}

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

function panel(rows,inputs,q) {
  const groups=['static','markov','forced_switch'];
  const all=new Uint8Array(768*(65*32*8+36));let pos=0,i=0;
  const put=b=>{all.set(b,pos);pos+=b.length};
  const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
  const sig=(x,y,a)=>{
    const header=ascii('{"dtype": "<f8", "shape": ['+x+', '+y+']}');
    const c=new Uint8Array(header.length+a.length); c.set(header);c.set(a,header.length);
    return digest(c);
  };
  ok(rows.length===768&&q.episodes===768);
  const cold=npy(inputs);
  ok(cold.dtype==='<f8'&&cold.shape.join()==='65,32');
  for(const [f,family] of groups.entries())for(let pair=0;pair<128;pair++) {
    const seed=701000+1000*f+pair,rng=pcg64(seed);
    const flips=Array.from({length:64},rng),reports=Array.from({length:64},rng);
    const noise=new Uint8Array(64*31*8),view=new DataView(noise.buffer);
    for(let j=0;j<noise.length;j+=8)view.setFloat64(j,2*rng()-1,true);
    const nuisance=sig(64,31,noise);
    for(const mirror of [1,-1]){
      const row=rows[i++];
      ok(row.family===family&&row.seed===seed&&row.pair===pair&&row.mirror===mirror);
      ok(row.input_dtype==='<f8'&&row.input_shape.join()==='65,32'&&row.nuisance_hash===nuisance);
      ok(row.truth_for_evaluation.length===64&&row.observations.length===64);
      const x=new Uint8Array(65*32*8),v=new DataView(x.buffer);
      let y=mirror;
      for(let t=0;t<64;t++){
        if((f===1&&t&&flips[t]<1/8)||(f===2&&t===48))y=-y;
        const s=reports[t]<(f===0?.65:.8)?y:-y;
        ok(row.truth_for_evaluation[t]===y&&row.observations[t]===s);
        v.setFloat64(t*256,s,true);
        x.set(noise.subarray(t*248,t*248+248),t*256+8);
      }
      ok(row.target===y&&sig(65,32,x)===row.input_hash);
      put(ascii(family+':'+pair+':'+mirror+':'));put(x);
      if(i===1)ok(cold.raw.length===x.length&&x.every((b,j)=>b===cold.raw[j]));
    }
  }
  const hash=digest(all.subarray(0,pos));
  ok(hash===q.dataset_input_sha256);
  return {seeds:384,mirror_rows:i,full_input_hashes:i,noise_hashes:i,dataset_bytes:pos,dataset_input_sha256:hash};
}

function verifyCells(q,first){
  const info={},arrays={};
  for(const [profile,nominal] of [['fast',.5],['slow',.05]]){
    const blob=bin('evidence_'+profile+'.npz'),cell=unpack(blob),report=q.cells[profile];
    const meta=JSON.parse(str(cell['metadata.npy'].raw)),cfg=JSON.parse(meta.config);
    ok(meta.identity===report.model_id&&meta.core_id===report.core_id&&meta.runtime===report.runtime_id);
    ok(meta.backend==='numpy'&&!meta.exact_receipt&&meta.contract==='authored-binary-evidence-margin-v1');
    ok(profile==='fast'?meta.parent===null:meta.parent===q.cells.fast.model_id);
    ok(cfg.width===4&&cfg.layers===1&&cfg.residual_scale===1&&cfg.rms_eps===1e-6);
    ok(cfg.initial_boundary===.5&&cfg.initial_ready===.5&&cfg.dt_min===.02&&cfg.dt_max===1);
    ok(cfg.input_dim===32&&digest(blob)===report.artifact_sha256&&Object.keys(cell).length===14);
    const p=(nominal-.02)/.98,bias=Math.fround(Math.log(p/(1-p)));
    let count=0;
    function verify(k,shape,entries={},dtype='<f4') {
      const v=cell[k+'.npy'],n=shape.reduce((x,y)=>x*y,1);
      const bytes=dtype==='<f4'?4:8;
      ok(v.dtype===dtype&&v.shape.join()===shape.join()&&v.raw.length===n*bytes,k);
      const reader=new DataView(v.raw.buffer,v.raw.byteOffset,v.raw.length);
      for(let i=0;i<n;i++){
        const a=bytes===4?reader.getFloat32(i*4,true):reader.getFloat64(i*8,true);
        ok(Object.is(a,entries[i]??0),k+'['+i+']');
      }
      count+=n;
    }
    verify('input_projection.weight',[4,32],{0:1});
    verify('input_projection.bias',[4],{1:1});
    for(const site of ['drive','gate','time','out']){
      const w=site==='drive'?{0:.25,4:-.25}:site==='out'?{8:Math.fround(1/3),13:Math.fround(1/3)}:{};
      verify('blocks.0.'+site+'.weight',[4,4],w);
      verify('blocks.0.'+site+'.bias',[4],site==='time'?[bias,bias,bias,bias]:{});
    }
    ok(count===212);
    const W={};
    for(const k of [8,12,20]) for(let i=0;i<2;i++)for(let j=0;j<2;j++)W[11*(k+i)+2+j]=i===j?-1:1;
    verify('readout',[28,11],W); verify('rates',[1],[1],'<f8'); verify('memory_weights',[1],[1],'<f8');
    ok(count===522);
    const cold=JSON.parse(str(bin('COLD_'+profile.toUpperCase()+'.json')));
    ok(cold.model_id===meta.identity&&cold.core_id===meta.core_id&&cold.runtime_id===meta.runtime);
    ok(cold.artifact_sha256===report.artifact_sha256&&cold.input_hash===first.input_hash);
    ok(cold.actual_forward_calls===65&&cold.records.length===65&&cold.records.every((r,i)=>r.cursor===i+1));
    ok(cold.final_margin===first.scores['hcsn_'+profile]);
    for(const [key,z] of Object.entries(first.cells[profile].final))ok(cold.records[64][key]===z);
    arrays[profile]=cell;
    info[profile]={spec_verified_scalars:count,core:212,readout:308,theta:2,bias,cold_final_record:true};
  }
  const changes=[];
  for(const [k,a] of Object.entries(arrays.fast)){
    if(k==='metadata.npy')continue;
    const b=arrays.slow[k].raw;
    for(let i=0;i<a.raw.length;i+=4)if(a.raw.subarray(i,i+4).some((x,j)=>x!==b[i+j]))changes.push(k+':'+i/4);
  }
  ok(changes.join()===[0,1,2,3].map(i=>'blocks.0.time.bias.npy:'+i).join());
  return {...info,changed_f32:changes};
}

function positiveGap(){
  // Exact rational comparisons for the sign of the frozen-ready update.
  // For y=n/100 use the degree-18 series and geometric bound on its tail.
  function exponential(n,lower,upper) {
    let s=1n,d=1n,r=1n;const N=BigInt(n);
    for(let k=1n;k<=18n;k++){
      r*=N;d*=100n*k;s=s*100n*k+r;
    }
    if(lower)ok(s*BigInt(lower[1])>d*BigInt(lower[0]));
    if(upper){
      const den=1900n*(2000n-N);
      ok((s*den+r*N*2000n)*BigInt(upper[1])<d*den*BigInt(upper[0]));
    }
  }
  exponential(94,[2,1]);exponential(96,null,[27,10]);exponential(234,[10,1]);
  exponential(144,null,[43,10]);exponential(351,[33,1]);
  // y+ in (.47,.48), y- in (1.17,1.18), since d^2=1/(8.000016).
  ok(35n**2n*8000016n<10000n*1000000n&&355n**2n*8000016n>1000000n**2n);
  return true;
}

function study(rows,archive) {
  const families=['static','markov','forced_switch'];
  const C={};
  for (const [name,d] of [['fast',.5],['slow',.05]]) {
    const p=(d-.02)/.98;
    const dt=.02+.98/(1+Math.exp(-Math.fround(Math.log(p/(1-p)))));
    C[name]=[-1,0,1].map(x=>{
      const y=.825-x/(4*Math.sqrt((x*x+1)/4+.000001));
      const z=Math.exp(-y),g0=-Math.expm1(-y);
      const c=g0*g0*(469/2474*(2+z)+2944/11133*(3+2*z+z*z))+640/3711*(y*z**4-g0);
      const p=(1+3*y)*Math.exp(-3*y),h=(.625+.5*y)*z*z;
      ok(y>0&&0<=c&&c<=1&&Math.abs(h-.25)>.01);
      const lam=.5+h,eq=.5/lam,B=Math.exp(-.75*dt),A=Math.exp(-lam*dt);
      const g=.1875*h*(B-A)/(lam-.75);
      return {B,A,g,r:(1-B)*(3*c+9*p+4*eq*h)/16-g*eq,s:(1-A)*eq};
    });
  }
  function evidence(x,name) {
    const k=C[name];
    let a=.5,b=.5,m=.5,n=.5,ewma=0,frozen=0;
    for(let i=0;i<=64;i++) {
      const y=i===64?0:x[i],p=k[1+y],q=k[1-y];
      b=p.B*b+p.g*a+p.r; a=p.A*a+p.s;
      n=q.B*n+q.g*m+q.r; m=q.A*m+q.s;
      ewma=p.B*ewma+(1-p.B)*y;
      frozen=p.B*frozen+.5*(p.g-q.g)+(p.r-q.r);
    }
    return {score:6*Math.fround(1/3)*(b-n),ewma,frozen};
  }
  function posterior(x) {
    const pm=[1n,1n,1n],nm=[1n,1n,1n];
    for (let t=0;t<64;t++) for(let f=0;f<3;f++) {
      const v=f===1 && t>0?1n:(f===2 && t===48?8n:0n);
      const a=pm[f],b=nm[f],p=f===0?13n:16n;
      pm[f]=((8n-v)*a+v*b)*(x[t]>0?p:20n-p);
      nm[f]=((8n-v)*b+v*a)*(x[t]<0?p:20n-p);
    }
    const m=pm.map((p,f)=>p+nm[f]),s=pm.map((p,f)=>p-nm[f]);
    return {family:s,mixture:s[0]+s[1]+s[2],slow:m[0]>=m[1]+m[2]};
  }
  const sign=x=>x>0?1:-1;
  const stats={},differences={known:[],blind:[]},countAudit={};
  let smallest=Infinity,minEW=Infinity;
   let err=0,err2=0,mis=0,duplicates=0,disagree=0;
  const seen=new Set();
  for(const row of rows) {
    const x=row.observations,a=evidence(x,'fast'),b=evidence(x,'slow'),P=posterior(x);
    const y=row.target,f=row.family,o=f==='static';
    const stat=stats[f] ||= {};
    for(const [n,z] of [['fast',a],['slow',b]]){
      ok(row.cells[n].score===row.scores['hcsn_'+n]&&row.cells[n].erased_score===0);
      const cell=row.cells[n];
      for(const r of [cell.final,cell.erased_final])ok(r.cursor===65&&r.receipt===0&&r.receipt_cursor===-1);
      smallest=Math.min(smallest,Math.abs(z.score));minEW=Math.min(minEW,Math.abs(z.ewma));
    }
    const k=f+' '+row.pair+' '+row.mirror;
    if(seen.has(k))duplicates++;
    seen.add(k);
    const h={hcsn_fast:a.score,hcsn_slow:b.score,known_process_bayes:P.family[families.indexOf(f)],known_family_router:o?b.score:a.score,ewma_fast:a.ewma,ewma_slow:b.ewma,last:x[63],majority:x.reduce((s,y)=>s+y),erased_fast:0,erased_slow:0};
    ok(Object.keys(row.predictions).length===10);
    for(const [key,value] of Object.entries(h)){
      const pred=sign(value);
      if(pred!==row.predictions[key]||row.correct[key]!==(pred===y))mis++;
      const tie=value===0||value===0n;
      ok(Number.isFinite(row.scores[key])&&tie===(row.scores[key]===0)&&sign(row.scores[key])===pred);
      for(const group of [f,'all']){
        const groupCounts=countAudit[group] ||= {};
        const r=groupCounts[key] ||= {episodes:0,correct:0,wrong:0,ties:0,positive_predictions:0,negative_predictions:0};
        r.episodes++;r[pred===y?'correct':'wrong']++;r[pred===1?'positive_predictions':'negative_predictions']++;
        if(tie)r.ties++;
      }
    }
    err=Math.max(err,Math.abs(a.score-row.scores.hcsn_fast),Math.abs(b.score-row.scores.hcsn_slow));
    err2=Math.max(err2,Math.abs(a.ewma-row.scores.ewma_fast),Math.abs(b.ewma-row.scores.ewma_slow));
    if(sign(a.frozen)!==sign(a.ewma)||sign(b.frozen)!==sign(b.ewma))disagree++;
    const preds={...h,known_ewma:o?b.ewma:a.ewma,blind_hcsn:P.slow?b.score:a.score,blind_ewma:P.slow?b.ewma:a.ewma,blind_bayes:P.mixture};
    for(const [key,value] of Object.entries(preds))stat[key]=(stat[key]||0)+Number(sign(value)===y);
    for(const [key,hc,em] of [['blind',preds.blind_hcsn,preds.blind_ewma],['known',h.known_family_router,preds.known_ewma]]) {
      if(sign(hc)!==sign(em))differences[key].push([f,row.pair,row.mirror,y,sign(hc),sign(em)]);
      stat[key+'_hc_only']=(stat[key+'_hc_only']||0)+Number(sign(hc)===y && sign(em)!==y);
      stat[key+'_ew_only']=(stat[key+'_ew_only']||0)+Number(sign(hc)!==y && sign(em)===y);
    }
    stat.blind_slow=(stat.blind_slow||0)+Number(P.slow);
    stat.blind_ties=(stat.blind_ties||0)+Number(P.mixture===0n);
  }
  for(const [group,rec] of Object.entries(countAudit))for(const [key,v] of Object.entries(rec)){
    const a=archive.counts[group][key];
    for(const [metric,z] of Object.entries(v))ok(a[metric]===z);
    ok(v.correct/v.episodes===a.accuracy);
  }
  const constants={};
  for(const [n,[minus,zero,plus]] of Object.entries(C)){
    const decay=zero.B,k=.5*(plus.g-minus.g)+plus.r-minus.r;
    ok(k>0);
    constants[n]={decay,frozen_step:k,frozen_to_ewma:k/(1-decay)};
  }
  ok(!duplicates&&!mis&&!disagree&&err<1e-12&&err2<1e-12&&smallest>1e-12&&minEW>1e-12);
  const totals={};
  for(const r of Object.values(stats))for(const [k,v] of Object.entries(r))totals[k]=(totals[k]||0)+v;
  return {rows:seen.size,duplicates,first_panel_decisions:10*seen.size,mis,max_margin_error:err,
    max_ewma_error:err2,min_abs_margin:smallest,min_abs_ewma:minEW,frozen_ready_sign_mismatch_rows:disagree,
    constants,stats,totals,differences};

}

function replay(){
  const base='734d86aa6e5b26f519125186af5f1753fa8e489f',snapshot='7df9370e0c632f2ddf4288cd02ab5cccf7231c2b',protocol='6db5d453977ac0d1445e3c9a9498f82e23d2b3bc';
  const index=bin('INDEX.json');
  ok(digest(index)==='89cbabb24483085f54884476e92881cae438817027f2fd334987d12680568942');
  const ix=JSON.parse(str(index));
  ok(ix.protocol_commit===protocol&&ix.files.length===10);
  for(const rec of ix.files){
    const b=bin(rec.stored_filename);
    ok(b.length===rec.bytes&&digest(b)===rec.sha256,rec.stored_filename);
  }
  const q=JSON.parse(str(bin('QUALIFICATION.json')));
  ok(q.protocol_commit===protocol&&Object.keys(q.source_sha256).length===8);
  for(const [path,hash] of Object.entries(q.source_sha256))ok(digest(file(path))===hash,path);
  const raw=gunzip(bin('EPISODES.jsonl.gz'));
  const ref=ix.files.find(v=>v.stored_filename==='EPISODES.jsonl.gz');
  ok(raw.length===ref.uncompressed_bytes&&digest(raw)===ref.uncompressed_sha256&&q.episode_records_sha256===digest(raw));
  const rows=str(raw).trim().split('\n').map(JSON.parse);
  ok(rows.length===ref.line_count);
  return {base,snapshot,protocol,checks:{index_sha256:digest(index),archived_files:ix.files.length,
    source_files:Object.keys(q.source_sha256).length,episode_gzip_sha256:ref.sha256,
    raw_sha256:ref.uncompressed_sha256,positive_gap_rational_bounds:positiveGap()},
    inputs:panel(rows,bin('COLD_INPUTS.npy'),q),cells:verifyCells(q,rows[0]),results:study(rows,q),
    scope:'Retrospective effective-channel replay; no rerun of HIA, NumPy, cloud, or cold process.'};
}

console.log(JSON.stringify(replay(),null,2));
