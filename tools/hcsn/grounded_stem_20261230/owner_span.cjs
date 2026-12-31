#!/usr/bin/env node
'use strict';
// Fixed inputs in a clean checkout at the pinned results commit.
// Only Node standard library, no SQL engine, no model imports or device writes.
const fs=require('node:fs'),path=require('node:path'),ok=require('node:assert/strict').ok;
ok(process.argv.length===3,'usage: node owner_span.cjs CHECKOUT_ROOT');
const read=n=>fs.readFileSync(path.join(process.argv[2],n));
const get=n=>read('tools/hcsn/clock_organ_owner_20261230/results/'+n);
const str=b=>Buffer.from(b).toString('utf8');
const digest=b=>require('node:crypto').createHash('sha256').update(b).digest('hex');
const inflate=(b,n)=>require('node:zlib').inflateRawSync(b,{maxOutputLength:n});
const gunzip=b=>require('node:zlib').gunzipSync(b);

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

const PROTOCOL='221562eb2de129fc513cae91e96b9c840f1ee4aa';
const pin={
  "tools/hcsn/clock_organ_20261230/model.py": "8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6",
  "tools/hcsn/clock_organ_owner_20261230/codec.py": "65515a971bd563464dc7f8d6d67802c736d56cc4c0ba58b38bb87dfe4e3502d4",
  "tools/hcsn/clock_organ_owner_20261230/owner.py": "f061127118793cd254640d148f9043218a48f548630502dfcdf6f24c0caaa79f",
  "tools/hcsn/clock_organ_owner_20261230/qualify.py": "9bf418fbd1b6ca8856815c4b4dfd03a979923551bf7530df384476ba317d1f8c",
  "tools/hcsn/clock_organ_owner_20261230/worker.py": "532131394688c00873ec32e0136fce91129cf41f0f9dc57eabf2adb31ac5bc2c",
  "tools/hcsn/direct_stem_20261227/program.py": "5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081",
  "tools/hcsn/direct_stem_20261227/source_profiles.py": "5b43bbe8785e649ae18f1d6cd159436fcb3c3e4af18d574c8d439d58055c53ff",
  "tools/hcsn/direct_stem_20261227/upstream/config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
  "tools/hcsn/evidence_cell_20261230/results/evidence_fast.npz": "2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187",
  "tools/hcsn/evidence_cell_20261230/results/evidence_slow.npz": "7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316",
  "tools/hcsn/foundation_20261227/artifacts.py": "9cbe03abfb79acf7a00991c7f9b1f867bd08253b2aa647bd81bb50b2fd44b57f",
  "tools/hcsn/leased_stem_20261230/affine_step.hepta": "f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f",
  "tools/hcsn/leased_stem_20261230/hia_kernel.py": "1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad",
  "tools/hcsn/leased_stem_20261230/model.py": "9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b",
  "tools/hcsn/theta_memory_20261229/memory.py": "e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b"
};
function runtimeWitness(all){
  // Python digest_arrays sorted metadata, then index, str((shape,dtype.str)) and raw bytes.
  const files=['leased_stem_20261230/model.py','theta_memory_20261229/memory.py',
    'direct_stem_20261227/upstream/config.py','leased_stem_20261230/hia_kernel.py',
    'leased_stem_20261230/affine_step.hepta'];
  const parts=[ascii('{"arithmetic": "float64", "byteorder": "little", "machine": "x86_64", "numpy": "2.3.5"}')];
  for(const [i,path] of files.entries()){
    const b=all['tools/hcsn/'+path];
    parts.push(ascii(i+"(("+b.length+",), '|u1')"),b);
  }
  const out=new Uint8Array(parts.reduce((n,b)=>n+b.length,0));
  let p=0;for(const z of parts){out.set(z,p);p+=z.length}
  return digest(out);
}

function weights(){
  const all=Object.fromEntries(Object.entries(pin).map(([path,h])=>{
    const raw=read(path);ok(digest(raw)===h,path);return [path,raw];
  }));
  const family=['PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN'];
  ok(str(all['tools/hcsn/direct_stem_20261227/program.py']).includes('FAMILIES = ("'+family.join('", "')+'")'));
  const profile={},runtime=runtimeWitness(all);
  for(const n of ['fast','slow']){
    const npz=unpack(all['tools/hcsn/evidence_cell_20261230/results/evidence_'+n+'.npz']);
    const meta=JSON.parse(str(npz['metadata.npy'].raw));
    const cfg=JSON.parse(meta.config);
    ok(cfg.width===4&&cfg.input_dim===32&&cfg.layers===1&&!meta.exact_receipt);
    for(const f of family)ok(cfg.heads[f].dim===4);
    function array(key,shape){
      const t=npz[key+'.npy'];
      ok(t.dtype==='<f4'&&t.shape.join()===shape.join());
      const d=new DataView(t.raw.buffer,t.raw.byteOffset,t.raw.byteLength);
      return Array.from({length:shape[0]},(_,i)=>Array.from({length:shape[1]},(_,j)=>d.getFloat32(4*(i*shape[1]+j),true)));
    }
    const P=array('input_projection.weight',[4,32]),R=array('readout',[28,11]);
    for(const [i,row] of P.entries())row.forEach((x,j)=>ok(x===Number(i===0&&j===0)));
    // A nonzero row times a vector of exact signs equals the entire matrix.
    const scale=R.map((r,i)=>[8,12,20].includes(i)?1:[9,13,21].includes(i)?-1:0);
    const v=[0,0,-1,1,0,0,0,0,0,0,0];
    for(const [i,row] of R.entries())row.forEach((x,j)=>ok(x===scale[i]*v[j]));
    ok(meta.runtime===runtime,'runtime');
    profile[n]={runtime,core:meta.core_id,model:meta.identity,input_support:[0],readout_support:[2,3],readout_rank:1,
      active_rows:Object.fromEntries(family.map((f,i)=>[f,scale.slice(4*i,4*i+4).filter(x=>x!==0).length]))};
  }
  return profile;
}
const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
const hash=s=>digest(ascii(s));
const tag=(...fields)=>hash(JSON.stringify(fields));
function request(kind,n,bytes){
  // Field order and separators agree with codec.canonical for this ASCII shape.
  const h=ascii(JSON.stringify({dtype:bytes.length?'<f8':null,kind,sequence:n,shape:bytes.length?[32]:null}));
  const d=new Uint8Array(h.length+1+bytes.length);d.set(h);d.set(bytes,h.length+1);
  return digest(d);
}
const start=(id,session)=>tag('clock-owner-span/1',id,hash(session));
const step=(root,n,kind,req,state,receipt)=>tag('append/1',root,n,kind,req,state,receipt);
function input(i,s,alternate){
  const bytes=new Uint8Array(256),v=new DataView(bytes.buffer);
  v.setFloat64(0,s,true);
  for(let j=1;j<32;j++)v.setFloat64(8*j,((i+1)*(j+3)%17-8)/8,true);
  if(alternate)v.setFloat64(8,v.getFloat64(8,true)===0 ? .125 : 0,true);
  return bytes;
}
// Pure finite model, no SQLite or Stem execution. The sign word is a sufficient
// dynamic-state descriptor, not a claim that all distinct words give distinct floats.
function graph(){
  const id=tag('abstract-owner',PROTOCOL),name='fixed-mechanical-sequence',z=start(id,name);
  const all=[],empty=new Uint8Array(0);
  function node(path,word,phase,roots,req='',last=''){
    const obj={path,word,phase,n:path.length,roots,req,last};
    all.push(obj);return obj;
  }
  function make(parent,kind,tok,s=0,alt=false){
    const n=parent.n,bytes=s?input(parent.word.length,s,alt):empty;
    const req=request(kind,n,bytes),word=parent.word+(s>0?'+':s<0?'-':'');
    const phase={forecast:'PENDING',terminal:'CLOSED',observe:'READY'}[kind];
    const state=tag('abstract-state',id,word,phase);
    const last=tag('abstract-receipt',name,n,kind,req,state);
    const r=step(parent.roots[n],n,kind,req,state,last);
    return node(parent.path+tok,word,phase,[...parent.roots,r],req,last);
  }
  function visit(r){
    const p=make(r,'forecast','F');make(r,'terminal','T');
    if(r.word.length===4)return;
    for(let i=0;i<4;i++)visit(make(p,'observe',String(i),i&1?1:-1,i>=2));
  }
  visit(node('','','READY',[z]));
  return all;
}
function inspect(anchor,candidate,expected){
  if(anchor.roots[0]!==candidate.roots[0])return 'scope';
  if(candidate.n<anchor.n)return 'stale';
  if(candidate.roots[anchor.n]!==anchor.roots[anchor.n])return 'fork';
  if(candidate.n===anchor.n)return 'confirmed';
  if(candidate.n!==anchor.n+1||!expected)return 'ahead';
  return expected===candidate.req?'needs_ack':'wrong_request';
}
function enumerate(){
  const all=graph(),counts={};let aliases=0,alsoLast=0,phaseCollision=0,postCommit=0,wrong=0;
  for(const a of all)for(const b of all){
    const oracle=b.n<a.n?'stale':!b.path.startsWith(a.path)?'fork':b.n===a.n?'confirmed':'ahead';
    const result=inspect(a,b);
    ok(result===oracle);
    counts[oracle]=(counts[oracle]||0)+1;
    if(a.n===b.n&&a.word===b.word&&a!==b){
      if(a.phase===b.phase){aliases++;if(a.last===b.last)alsoLast++}
      else phaseCollision++;
    }
    if(oracle==='ahead'&&b.n===a.n+1){
      ok(inspect(a,b,b.req)==='needs_ack');postCommit++;
      ok(inspect(a,b,request('forecast',b.n,new Uint8Array(0)))==='wrong_request');wrong++;
    }
  }
  ok(inspect(all[0],{roots:[tag('other')],n:0})==='scope');
  ok(all.length===1023&&aliases===13020&&alsoLast===10680&&postCommit===1022);
  return {observations_at_most:4,alphabet:4,states:all.length,ordered_pairs:all.length**2,counts,
    aliases,alsoLast,phaseCollision,postCommit,wrong,scope_mismatch:1};
}
function vectors(){
  const id=hash('conformance/1'),name='fixed-mechanical-sequence',a=start(id,name);
  const req0=request('forecast',0,new Uint8Array(0)),req1=request('observe',1,input(0,1,false));
  const r=step(a,0,'forecast',req0,hash('S0'),hash('P0'));
  return {req0,req1,digest:step(r,1,'observe',req1,hash('S1'),hash('P1'))};
}
function audit(){return {protocol:PROTOCOL,profiles:weights(),synthetic:enumerate(),vectors:vectors()}}


function unpackTar(raw){
  const out={};let pos=0;
  while(pos+512<=raw.length){
    const h=raw.subarray(pos,pos+512);
    if(h.every(x=>x===0))break;
    const text=(k,n)=>str(h.subarray(k,k+n)).split('\0')[0];
    const name=text(0,100),n=parseInt(text(124,12),8);
    ok(text(257,5)==='ustar'&&text(345,155)===''&&!Object.hasOwn(out,name));
    ok(h[156]===48||h[156]===0);
    ok(h.reduce((s,c,i)=>s+(i>=148&&i<156?32:c),0)===parseInt(text(148,8),8));
    out[name]=raw.subarray(pos+512,pos+512+n);pos+=512*(1+Math.ceil(n/512));
  }
  ok(raw.subarray(pos).every(b=>!b));
  return out;
}

// Fixed SQLite format 3 archive: integer table b-trees, UTF-8, small signed counters.
// No SQL execution, no path extraction, no general database support.
function tables(db){
  const size=db[16]*256+db[17],u32=(b,i)=>new DataView(b.buffer,b.byteOffset,b.length).getUint32(i);
  ok(str(db.subarray(0,16))==='SQLite format 3\x00'&&size===4096&&db[20]===0&&u32(db,56)===1);
  const page=n=>{ok(n>=1&&n<=db.length/size);return db.subarray((n-1)*size,n*size)};
  function scan(pageNo){
    const b=page(pageNo),h=pageNo===1?100:0,kind=b[h],n=b[h+3]*256+b[h+4],rows=[];
    ok(kind===5||kind===13);
    for(let j=0;j<n;j++){
      const a=h+(kind===5?12:8)+2*j;
      let p=b[a]*256+b[a+1];
      if(kind===5){rows.push(...scan(u32(b,p)));continue}
      const varint=t=>{let x=0;for(let k=0;k<8;k++){
        const v=t[p++];x=x*128+(v&127);if(v<128)return x;
      }throw Error('varint')};
      const len=varint(b),rowid=varint(b),payload=new Uint8Array(len);
      ok(rowid>0&&len<=db.length);
      const min=Math.floor((size-12)*32/255)-23,local=min+(len-min)%(size-4);
      let done=len<=size-35?len:local<=size-35?local:min;
      payload.set(b.subarray(p,p+done));
      let next=done<len?u32(b,p+done):0;
      while(done<len){
        const x=page(next),take=Math.min(size-4,len-done);
        payload.set(x.subarray(4,4+take),done);done+=take;next=u32(x,0);
      }
      ok(next===0);p=0;
      const end=varint(payload),types=[];
      while(p<end)types.push(varint(payload));
      ok(p===end);
      const record=types.map(t=>{
        if(t===0)return null;
        if(t===8||t===9)return t-8;
        if(t>=1&&t<=4){let x=0;for(let k=0;k<t;k++)x=x*256+payload[p++];return x}
        ok(t>=12);
        const q=payload.subarray(p,p+Math.floor((t-12)/2));p+=q.length;
        return t%2?str(q):q;
      });
      ok(p===len);rows.push(record);
    }
    if(kind===5)rows.push(...scan(u32(b,h+8)));
    return rows;
  }
  const result={};
  for(const [kind,name,,root] of scan(1))if(kind==='table'&&['sessions','events','metadata'].includes(name))result[name]=scan(root);
  ok(result.sessions.length===1&&result.metadata.length===1);
  return result;
}

const RESULTS='30b15bf8799f198027663477703f2a422c3f2a03';
const archiveDigests={
  'INDEX.json':'f523b2d66220036caecbe3bcccd76f55401ba658c1fea277142731df30c03078',
  'RAW_EVIDENCE.tar.gz':'4ab01ee8ff6df51205bfd40d1cf501c8e7efd091b9e4e9e1fe36fb7cdc179594',
  'QUALIFICATION.json':'bf70e86ae044723e1ee80fb3903d8c49cc6734bd9abb882b534eefe42ad189ea',
  'EXECUTION.jsonl':'d9c04bc1a0e47aed53cc212b32a3427acc38cdbc085cd97c209c4175f3389896'
};
const symbols=[1,-1,-1,1,1,1,-1,1,-1,-1,1,1];
// Preserve signed zeros, "1.0" and Python exponent spelling on the pinned ASCII JSON.
function tokens(text){
  ok(!text.includes('@N@')&&!text.includes('\\u'));
  return JSON.parse(text.replace(/"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g,
      t=>t[0]==='"'?t:'"@N@'+t+'"'));
}
function canonical(x){
  if(typeof x==='string'&&x.startsWith('@N@'))return x.slice(3);
  if(Array.isArray(x))return '['+x.map(canonical).join(',')+']';
  if(x!==null&&typeof x==='object')return '{'+Object.keys(x).sort().map(
    k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')+'}';
  return JSON.stringify(x);
}
function verify(profile){
  const same=(a,b,what)=>ok(canonical(a)===canonical(b),what);
  const f=Object.fromEntries(Object.entries(archiveDigests).map(([n,h])=>{
    const raw=get(n);ok(digest(raw)===h,n);return [n,raw];
  }));
  const all=unpackTar(gunzip(f['RAW_EVIDENCE.tar.gz']));
  const idx=JSON.parse(str(f['INDEX.json'])),seen=new Set();
  for(const e of idx.files){
    const bytes=all[e.path];ok(bytes&&bytes.length===e.bytes&&digest(bytes)===e.sha256,e.path);
    if(f[e.path])ok(digest(f[e.path])===e.sha256,'loose copy');
    seen.add(e.path);
  }
  ok(seen.size===53&&Object.keys(all).length===seen.size&&idx.files.length===seen.size);
  const raw=n=>str(all[n]),parse=n=>JSON.parse(raw(n)),lines=n=>raw(n).trim().split('\n').map(x=>JSON.parse(x));
  const q=parse('QUALIFICATION.json'),d=tokens(raw('DIRECT_REFERENCE.json')),ref=parse('DIRECT_REFERENCE.json');
  ok(q.passed&&q.error===null&&Object.keys(q.checks).length===152&&Object.values(q.checks).every(x=>x===true));
  same(q.source_sha256_before,q.source_sha256_after,'source after');
  same(q.source_sha256_before,parse('SOURCES_BEFORE.json'),'source before');
  same(q.processes,parse('PROCESS_RUNS.json'),'record of processes');
  const ident=hash(canonical(d.identity)),session='fixed-mechanical-sequence';
  ok(q.owner_protocol_commit===PROTOCOL&&d.identity.owner_protocol_commit===PROTOCOL);
  same(q.owner_identity,d.identity,'owner identity');
  ok(d.identity.clock_source_sha256===pin['tools/hcsn/clock_organ_20261230/model.py']);
  for(const file of ['owner.py','codec.py','worker.py','qualify.py']){
    ok(q.source_sha256_before[file]===pin['tools/hcsn/clock_organ_owner_20261230/'+file]);
    if(['owner.py','codec.py'].includes(file))ok(d.identity.owner_source_sha256[file]===q.source_sha256_before[file]);
  }
  for(const k of ['fast','slow']){
    ok(d.identity.artifacts[k]===pin['tools/hcsn/evidence_cell_20261230/results/evidence_'+k+'.npz']);
    ok(q.runtime.numpy==='2.3.5'&&q.runtime.machine==='x86_64'&&d.identity.models[k].runtime_id===profile[k].runtime);
    ok(d.identity.models[k].core_id===profile[k].core&&d.identity.models[k].model_id===profile[k].model);
  }
  const ledgers={},roots={};
  let events=0,matched=0,corrupt=0;
  ok(d.payloads.length===25&&d.checkpoints.length===25);
  const expected={continuous:25,segmented:25,crash:25,alias:3,races:4,corrupt:0};
  for(const [base,length] of Object.entries(expected)){
    const t=tables(all[base+'.sqlite']);
    const [[,identity,owner]]=t.metadata,[[sid,revision,state,seal]]=t.sessions;
    ok(ident===owner&&identity===canonical(d.identity)&&sid===session&&revision===length);
    ok(t.events.length===length);
    if(base==='corrupt'){
      ok(hash(state)!==seal);corrupt++;continue;
    }
    ok(hash(state)===seal);
    const rows=ledgers[base]=t.events.sort((a,b)=>a[1]-b[1]),chain=roots[base]=[start(ident,sid)];
    for(const [n,[s,seq,kind,req,bytes,receipt,receiptSha,stateSha]] of rows.entries()){
      const i=n>>1,sign=base==='races'&&i===1?1:symbols[i];
      const target=n===24?'terminal':(n%2?'observe':'forecast');
      ok(s===sid&&seq===n&&kind===target);
      const x=kind==='observe'?input(i,sign,false):new Uint8Array();
      ok(bytes.length===x.length&&bytes.every((v,j)=>v===x[j]),'input');
      ok(req===request(kind,n,bytes)&&hash(receipt)===receiptSha,'request and receipt');
      const a=JSON.parse(receipt);
      ok(a.kind===kind&&a.session===s&&a.revision===n+1&&a.sequence===n);
      ok(a.request_sha256===req&&a.owner_identity_sha256===ident&&a.state_sha256===stateSha);
      if(base!=='races'||n<3){
        const cp=d.checkpoints[n];
        ok(hash(canonical(cp))===stateSha,'direct checkpoint');
        const reconstructed=canonical({kind,sequence:n,revision:n+1,session:s,request_sha256:req,
          owner_identity_sha256:ident,state_sha256:stateSha,cumulative_losses:cp.cumulative_losses,result:d.payloads[n]});
        ok(receipt===reconstructed,'full direct receipt '+n);
        matched++;
      }
      chain.push(step(chain[n],n,kind,req,stateSha,receiptSha));
      events++;
    }
    ok(rows.at(-1)[7]===seal);
    if(base!=='races')ok(canonical(d.checkpoints[length-1])===state);
  }
  ok(events===82&&matched===81&&corrupt===1);
  same(roots.continuous,roots.segmented,'segments');
  same(roots.continuous,roots.crash,'crash');
  same(roots.continuous.slice(0,4),roots.races.slice(0,4),'shared race prefix');
  ok(roots.continuous[4]!==roots.races[4]);
  const summary={results:RESULTS,indexed_files:seen.size,reported_checks:Object.keys(q.checks).length,
    valid_ledgers:Object.keys(ledgers).length,corrupt_caught:corrupt,events,direct_reference_matches:matched,
    race_variant_only:events-matched,identity:ident,roots:Object.fromEntries(Object.entries(roots).map(([n,a])=>[n,a.at(-1)]))};
  return {...summary,prefix:prefixTests(ledgers.continuous,roots.continuous,roots.races),windows:windows(q,raw,lines,ledgers,d,profile),numeric:numeric(ref,ledgers,JSON.parse(tables(all['races.sqlite']).sessions[0][2]))};
}



function windows(q,raw,lines,ledgers,d,profile){
  const [startLog,endLog]=lines('EXECUTION.jsonl');
  ok(startLog.event==='started'&&startLog.protocol_commit===PROTOCOL);
  ok(endLog.event==='finished'&&!endLog.timed_out&&endLog.exit_code===0);
  for(const kind of ['stdout','stderr'])ok(hash(raw(kind.toUpperCase()+'.log'))===endLog[kind+'_sha256']);
  ok(canonical(q.checks)===canonical(JSON.parse(raw('PARTIAL_CHECKS.json'))));
  ok(canonical(tokens(raw('QUALIFICATION.json')).final_reference_checkpoint)===canonical(d.checkpoints.at(-1)));
  const plan=[
    ['continuous',1,13],['segment_a',1,4],['segment_b',5,9],['segment_c',10,13],
    ['crash_prefix',1,3],['forecast_committed_kill'],['observe_before_commit_kill',4,4],
    ['observe_retry',4,4],['next_forecast'],['observe_after_commit_kill',5,5],['lost_receipt_retry'],
    ['crash_recovered_tail',6,13],['closed_query_retry'],['race_forecast_0'],['same_input_race_0'],
    ['same_input_race_1',1,1],['race_forecast_2'],['different_input_race_0'],['different_input_race_1',2,2]
  ];
  function count(steps,pid,ranges){
    const cursors=[];
    for(const [a,b] of ranges)for(let n=a;n<=b;n++)cursors.push(n,n);
    ok(steps.length===cursors.length);
    steps.forEach((ev,i)=>{
      ok(ev.event==='actual_core_step_returned'&&ev.pid===pid&&ev.ordinal===i+1);
      ok(ev.cursor===cursors[i]&&ev.core_id===profile[i%2?'slow':'fast'].core);
    });
    return steps.length;
  }
  const driverFile='DRIVER_CORE_WORK.jsonl';
  ok(hash(raw(driverFile))===q.driver_work_sha256);
  const driver=count(lines(driverFile),startLog.pid,[[1,13],[1,2],[1,1]]);
  let emitted=0,replies=0,sub=0,discarded=0,snapshots=0;
  const windows=[],pids=new Set(),observed={};
  ok(q.processes.length===plan.length);
  for(const [i,p] of q.processes.entries()){
    const [label,a,b]=plan[i],exit=label.endsWith('_kill')?-9:0;
    ok(p.label===label&&p.exit_code===exit&&p.expected_exit_code===exit&&!p.incomplete_stdout_lines.length);
    ok(!pids.has(p.pid));pids.add(p.pid);
    for(const kind of ['stdout','stderr'])ok(hash(raw(p[kind+'_file']))===p[kind+'_sha256']);
    const log=lines(p.stdout_file),last=log.pop();
    if([14,15,17,18].includes(i)){
      const ready=log.shift();
      ok(ready.event==='ready_for_concurrent_request'&&ready.pid===p.pid);
    }
    const work=count(log,p.pid,a?[[a,b]]:[]);
    ok(work===p.actual_forward_calls);
    sub+=work;
    const t=tokens(raw(p.stdout_file).trim().split('\n').at(-1));
    const ledger=i<1?ledgers.continuous:i<4?ledgers.segmented:i<13?ledgers.crash:ledgers.races;
    function reply(n,x){
      ok(canonical(x)===ledger[n][5],'worker receipt '+n);replies++;
    }
    if(exit===0){
      ok(last.event==='worker_result'&&last.actual_forward_calls===work&&canonical(last)===canonical(p.result));
      ok(last.accepted===(label!=='different_input_race_0'));
      if(!last.accepted)ok(last.error==='event sequence already used with another kind or input'&&!last.receipts.length);
      const rev=last.snapshot.revision,h=last.snapshot.state_sha256;
      ok(ledger[rev-1][7]===h&&hash(canonical(t.snapshot.checkpoint))===h,'process snapshot');
      snapshots++;
      last.receipts.forEach((r,j)=>{reply(r.sequence,t.receipts[j]);emitted++});
      observed[label]=last;
    }else{
      ok(p.result===null&&last.pid===p.pid);
      if(i===5){
        ok(last.event==='forecast_committed_before_crash');reply(6,t.receipt);
      }else if(i===6){
        ok(last.event==='fault_before_commit'&&last.kind==='observe'&&last.sequence===7);
        discarded=work;
      }else{
        ok(i===9&&last.event==='observe_committed_before_receipt_loss'&&last.sequence===9);
        ok(last.state_sha256===ledger[9][7]);
      }
      windows.push([last.event,last.sequence??last.receipt.sequence,work]);
    }
  }
  for(const [label,n] of [['observe_retry',7],['lost_receipt_retry',9],['closed_query_retry',24],
    ['same_input_race_0',1],['same_input_race_1',1],['different_input_race_1',3]]){
    const r=observed[label].receipts;ok(r.length===1&&r[0].sequence===n);
  }
  ok(observed.different_input_race_1.variant===1);
  ok(q.actual_driver_forward_calls===driver&&q.actual_subprocess_forward_calls===sub);
  ok(q.actual_total_forward_calls===driver+sub&&driver+sub===116&&q.discarded_precommit_forwards===discarded);
  return {driver,sub,total:driver+sub,discarded,worker_processes:pids.size,windows,worker_snapshots:snapshots,
    full_output_receipts:replies,normal_output_receipts:emitted,retry_work:[observed.observe_retry.actual_forward_calls,
    observed.lost_receipt_retry.actual_forward_calls,observed.closed_query_retry.actual_forward_calls]};
}

// Synthetic counterfactuals on archived inputs. No altered record is written.
// Only change one nuisance coordinate, whose entire projection column is zero.
function prefixTests(rows,roots,raceRoots){
  const at=(n,r=roots,req=n?rows[n-1][3]:null)=>({n,roots:r,req});
  const n=rows.length,counts={},alternates=new Set();let outstanding=0,interventions=0;
  for(let i=0;i<=n;i++)for(let j=0;j<=n;j++){
    const expected=i===j?'confirmed':i>j?'stale':'ahead';
    const answer=inspect(at(i),at(j));ok(answer===expected);
    counts[answer]=(counts[answer]||0)+1;
    if(j===i+1){ok(inspect(at(i),at(j),rows[i][3])==='needs_ack');outstanding++}
  }
  ok(inspect(at(4),at(4,raceRoots))==='fork');
  for(let i=1;i<n-1;i+=2)for(let j=1;j<32;j++){
    const row=rows[i],v=new Uint8Array(row[4]),view=new DataView(v.buffer);
    view.setFloat64(8*j,view.getFloat64(8*j,true)===0 ? .125 : 0,true);
    const req=request('observe',i,v);
    ok(req!==row[3]);
    const r=tokens(row[5]);r.request_sha256=req;
    const changed=roots.slice(0,i+1);
    changed.push(step(changed[i],i,row[2],req,row[7],hash(canonical(r))));
    for(let k=i+1;k<n;k++){
      const x=rows[k];
      changed.push(step(changed[k],k,x[2],x[3],x[7],x[6]));
    }
    ok(inspect(at(i),at(i+1,changed,req),row[3])==='wrong_request');
    ok(inspect(at(i+1),at(i+1,changed,req))==='fork');
    ok(inspect(at(n),at(n,changed))==='fork');
    alternates.add(changed[n]);interventions++;
  }
  ok(alternates.size===372&&interventions===372);
  return {prefix_pairs:(n+1)**2,counts,outstanding,real_race_fork:true,
    synthetic_nuisance_substitutions:interventions,distinct_alternate_roots:alternates.size};
}



// Analytic fast/slow cells and exact integer HMM weights on these short histories.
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
function probabilities(){
  const states=coeff.map(()=>Array.from({length:4},()=>[.5,.5,.5]));
  const ew=[0,0],scores=[0,0];
  const priors={hcsn:[1,1,1],ewma:[1,1,1]};
  const bank=[12n,15n,18n].flatMap(p=>[0n,1n,5n,15n].map(h=>({p,h,P:1n,N:1n})));
  const prob=x=>.01+.98/(1+Math.exp(-4*x));
  let last=0,count=0,total=0;
  const gate=k=>{const w=priors[k],s=w[0]+w[1]+w[2];return w.map(v=>v/s)};
  function query(){
    const obs={uniform:.5,last:prob(last),majority:prob(count?total/count:0)};
    for(const [k,m] of [['hcsn',scores],['ewma',ew]]){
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
    for(const [k,m] of [['hcsn',scores],['ewma',ew]]){
      const w=gate(k);
      out[k+'_fast']=m[0];out[k+'_slow']=m[1];
      out[k+'_mix']=w[0]*m[0]+w[1]*m[1];out[k+'_equal']=(m[0]+m[1])/3;
    }
    let A=0n,D=0n;
    for(const z of bank){A+=z.P-z.N;D+=z.P+z.N}
    out.unknown_bayes=Number(A)/Number(D);
    return {out,weights:bank.map(z=>Number(z.P+z.N)/Number(D)),hmmClass:A>0n?1:-1,hmmTie:A===0n};
  }
  return {query,ingest,gate,close,scores,ew,states,bank};
}
function numeric(ref,ledgers,race){
  const stats={};
  const near=(type,x,y)=>{
    const e=Math.abs(x-y);
    ok(Number.isFinite(x)&&Number.isFinite(y)&&e<=1e-12,type+' '+x+' vs '+y);
    const a=stats[type]??={count:0,max:0};a.count++;a.max=Math.max(a.max,e);
  };
  const vec=(k,a,b)=>{ok(a.length===b.length);a.forEach((x,i)=>near(k,x,b[i]))};
  const methods=Object.keys(ref.payloads[0].probabilities);ok(methods.length===12);
  function replay(symbols,payloads,cps){
    const m=probabilities(),totals=Object.fromEntries(methods.map(k=>[k,0]));
    const fraction=(a,b)=>Number(a)/Number(b);
    let sum=0,n=0,p=null;
    for(const [seq,cp] of cps.entries()){
      const o=cp.organ,payload=payloads[seq],closed=seq===24;
      if(closed){
        const t=m.close();
        methods.forEach(k=>near('terminal_scores',t.out[k],payload.scores[k]));
        vec('terminal_weights',t.weights,payload.bayes_weights);
      }else if(seq%2===0){
        p=m.query().obs;
        for(const k of methods){
          near('probabilities',p[k],payload.probabilities[k]);
          near('pending',p[k],o.pending.probabilities[k]);
        }
        for(const [j,b] of m.bank.entries()){
          const a=fraction(b.p*b.u+(20n-b.p)*b.v,20n*(b.u+b.v));
          near('pending',Math.log(a),o.pending.bayes.log_plus[j]);
          near('pending',Math.log1p(-a),o.pending.bayes.log_minus[j]);
          near('pending',Math.log(fraction(b.u,b.v)),o.pending.bayes.prior_log_odds[j]);
        }
      }else{
        const x=symbols[n++];sum+=x;
        for(const k of methods){
          const loss=x===1?-Math.log(p[k]):-Math.log1p(-p[k]);
          near('loss',loss,payload.losses[k]);totals[k]+=loss;
        }
        m.ingest(x,p);
      }
      const cursor=n+Number(closed);
      ok(o.closed===closed&&o.observations===n&&o.forward_calls===2*cursor&&o.total===sum);
      ok(o.last===(n===0?0:symbols[n-1]));
      for(const [i,key] of names.entries()){
        const s=o.states[key];
        ok(s.cursor===cursor&&s.physical_time===cursor&&s.receipt===0&&s.receipt_cursor===-1);
        for(let j=0;j<4;j++)vec('core',m.states[i][j],[s.ready[0][j],s.boundary[0][j],s.memory[j][0]]);
      }
      vec('core_readout',m.scores,o.margins);vec('ewma',m.ew,o.ewma);
      for(const k of ['hcsn','ewma']){
        const gate=o[k+'_gate'];
        vec('gate',m.gate(k).map(Math.log),gate.log_weights);
        vec('gate',[totals[k+'_fast'],totals[k+'_slow'],totals.uniform],gate.expert_loss);
        near('gate',totals[k+'_mix'],gate.mixture_loss);
      }
      const D=m.bank.reduce((s,v)=>s+v.P+v.N,0n);
      for(const [j,v] of m.bank.entries()){
        near('bayes',Math.log(fraction(v.P,v.N)),o.bayes.log_odds[j]);
        near('bayes',Math.log(fraction(v.P+v.N,D)),o.bayes.log_weights[j]);
        near('bayes',-Math.log(fraction(v.P+v.N,2n*1000n**BigInt(n))),o.bayes.component_loss[j]);
      }
      near('bayes',totals.unknown_bayes,o.bayes.mixture_loss);
      for(const k of methods)near('cumulative',totals[k],cp.cumulative_losses[k]);
    }
  }
  replay(symbols,ref.payloads,ref.checkpoints);
  // First three states/receipts were exactly shared. The fourth state is the
  // archived race winner, not part of the uninterrupted direct reference.
  replay([1,1],ledgers.races.map(r=>JSON.parse(r[5]).result),[...ref.checkpoints.slice(0,3),race]);
  return {cases:[25,4],abs_tolerance:1e-12,comparisons:Object.fromEntries(
    Object.entries(stats).map(([k,x])=>[k,x.count])),total:Object.values(stats).reduce((s,x)=>s+x.count,0),
    under_tolerance:Object.values(stats).every(x=>x.max<=1e-12)};
}


const audited=audit();
console.log(JSON.stringify({...audited,archive:verify(audited.profiles)},null,2));
