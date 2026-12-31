'use strict';
// Same valid sign words, complete output, no early stopping. Warmups and memory outside timing.
function benchmark(A,e,runner){
  const now=runner.now,cpu=runner.cpu;
  const {N,W,D}=A;
  const rows=new Set(e.delta.map(d=>d[0]-1)),buckets=[[],[],[]];
  for(let j=0;j<N;j++){
    const i=(317*j+59)%N,kind=rows.has(i)?0:e.lex[i+1]?1:2;
    if(buckets[kind].length<20)buckets[kind].push(e.keys.slice(i*D,(i+1)*D));
  }
  const q=[];
  for(let j=0;j<20;j++)for(const b of buckets){if(!b[j])throw Error('stratum');q.push(b[j])}
  const names=['table','nearest','hcsn','scaled','sharp','u8sharp','f32'];
  const methods=Object.fromEntries(names.map(k=>[k,A.build(k,e.keys)]));
  function run(m,reps,limit){
    let budget=0;
    for(let t=0;t<reps;t++)for(let j=0;j<limit;j++){
      const y=m.read(q[j],e.out);
      for(let b=0;b<W;b++)budget+=(b+1)*Math.round(y[b]);
    }
    return budget;
  }
  const checks={},series={};
  for(const n of names){series[n]={wall:[],cpu:[]};run(methods[n],2,10)}
  for(let turn=0;turn<7;turn++){
    for(let k=0;k<names.length;k++){
      const name=names[(k+turn)%names.length],reps=name==='table'?256:1;
      const model=methods[name],c0=cpu?cpu():null,t0=now(),v=run(model,reps,q.length),elapsed=now()-t0,used=cpu?cpu()-c0:null;
      const x=series[name];x.repeats=reps;x.wall.push(elapsed);
      if(cpu)x.cpu.push(used);
      if(turn&&checks[name]!==v/reps)throw Error('checksum changed');
      checks[name]=v/reps;
    }
  }
  const stats=(samples,unit)=>{
    if(!samples.length)return null;
    const z=samples.slice().sort((a,b)=>a-b);
    return [z[0],z[3],z[6]].map(t=>Number((t/unit*1000).toFixed(3)));
  };
  for(const n of names){
    const x=series[n],unit=x.repeats*q.length;
    x.wallMicros=stats(x.wall,unit);x.cpuMicros=stats(x.cpu,unit);
    if(n!=='scaled'&&checks[n]!==checks.table)throw Error('read checksum mismatch');
  }
  return {runner:runner.label,batch:q.length,rounds:7,strata:buckets.map(b=>b.length),checks,series};
}
if(typeof module!=='undefined')module.exports=benchmark;

function verify(A,e){
  const r={};
  for(const key of Object.keys(A.modes))r[key]=A.scenario(e,key);
  const outside=A.outOfDomain(e);
  if(!r.table.childGate||!r.hcsn.childGate||!r.sharp.childGate||!r.u8sharp.childGate||
     r.scaled.childGate||r.roundOnly.childGate||r.roundOnly.childRoundingErrors||
     !r.edge.protectedChanges||r.u8sharp.maxL1!==0||r.sharp.maxProtectedDrift===0)
    throw Error('expected diagnostic split');
  return {modes:A.modes,measurements:r,outside};
}
if(typeof module!=='undefined'&&require.main===module){
  const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
  const get=k=>fs.readFileSync(__dirname+'/'+k,'utf8');
  const hash=x=>crypto.createHash('sha256').update(x).digest('hex');
  const old=get('knowledge_frozen.sha256'),typed=get('knowledge_typed.sha256');
  assert.equal(hash(old),'573b90aa4b34ffbf69be4c489d7c81ad95e9b45d91e769f5fa0f60c879ab847b');
  assert.equal(hash(typed),'f69db7aa9798a65a2bff1b57f84a56fa4c2aae4d572caa345c8d200f1eb7a041');
  for(const manifest of [old,typed,get('knowledge_attention.sha256')]){
    for(const line of manifest.trim().split('\n')){
      const [sha,n]=line.split('  ');assert.equal(hash(get(n)),sha,n);
    }
  }
  const K=require('./knowledge_bank.cjs'),P=require('./knowledge_typed.cjs'),A=require('./knowledge_attention.cjs');
  const env=A.context(K,P,get('knowledge_facts.txt'),get('knowledge_typed.txt'));
  assert.equal(hash(env.table),'74a9a62c06412bcfee09c499f9fa50520508d59beb9e466513e2e185ab760c11');
  assert.equal(hash(env.out),'e092512482e367e93e789d0ddfe8c863694fc28306e50d33d4d863012b2c0430');
  const kind=process.argv[2]||'verify';
  if(kind==='verify'){
    const v=verify(A,env);
    assert.deepEqual(v,require('./knowledge_attention_accuracy.json'));
    console.log(JSON.stringify(v));
  }else if(kind==='time'){
    const now=()=>Number(process.hrtime.bigint())/1e6;
    function cpu(){const v=process.cpuUsage();return (v.user+v.system)/1000}
    const label=['node',process.version,process.platform,process.arch,process.versions.v8].join('/');
    console.log(JSON.stringify(benchmark(A,env,{now,cpu,label})));
  }else throw Error('verify | time');
}
