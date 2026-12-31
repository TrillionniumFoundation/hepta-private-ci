'use strict';
const fs=require('node:fs'),ok=require('node:assert/strict').ok;
const plan=JSON.parse(fs.readFileSync(require('node:path').join(__dirname,'owner_witness_plan.json'),'utf8'));
const hash=t=>require('node:crypto').createHash('sha256').update(t,'ascii').digest('hex');

const LIMIT=2**53-3;
const base=['identity','session','op'],key=['attempt','seq','kind','request'],all=key.concat('state','receipt');
const tag=(...a)=>hash(JSON.stringify(a));
const seed=(identity,session)=>tag('clock-owner-span/1',identity,hash(session));
const extend=(r,x)=>tag('append/1',r,x.seq,x.kind,x.request,x.state,x.receipt);
const pick=(x,names)=>Object.fromEntries(names.map(k=>[k,x[k]]));
const equal=(x,y,names)=>names.every(k=>x[k]===y[k]);
const fail=code=>({ok:false,code});
const digest=x=>typeof x==='string'&&x.length===64&&/^[a-f0-9]+$/.test(x);
function msg(op,i=0,patch={}){
  const {identity,session}=plan,o={op,identity,session};
  if(op==='begin'||op==='commit'){
    const [kind,request,state,receipt]=plan.events[i]||plan.events[0];
    Object.assign(o,{attempt:i+1,seq:i,kind,request});
    if(op==='commit')Object.assign(o,{state,receipt});
  }
  return Object.assign(o,patch);
}
// State is the persisted sequence of complete rows, followed by at most one reservation.
// The interruption model is a logical commit boundary, not a process or SQL simulator.
function reference(){
  let rows=null,who;
  return m=>{
    if(!m||typeof m!=='object'||!digest(m.identity)||typeof m.session!=='string'||
        !m.session.length||m.session.length>128||/[^\x01-\x7f]/.test(m.session))return fail('malformed');
    const {op,seq:i,kind}=m,mut=op==='begin'||op==='commit';
    if(!mut&&op!=='init'&&op!=='status')return fail('malformed');
    const shape=base.concat(op==='begin'?key:op==='commit'?all:[]);
    if(mut&&'fault' in m){
      if(!['before','after'].includes(m.fault))return fail('malformed');
      shape.push('fault');
    }
    if(shape.length!==Object.keys(m).length||shape.some(k=>!Object.hasOwn(m,k)))return fail('malformed');
    if(mut){
      if(!Number.isInteger(m.attempt)||!Number.isInteger(i))return fail('malformed');
      if(m.attempt!==i+1||i<0||i>=LIMIT)return fail('attempt');
      if(!['forecast','observe','terminal'].includes(kind)||!digest(m.request)||
          (op==='commit'&&(!digest(m.state)||!digest(m.receipt))))return fail('malformed');
    }
    const fresh=rows===null;
    if(fresh){
      if(op!=='init')return fail('missing');
      who=pick(m,['identity','session']);rows=[];
    }
    if(!equal(m,who,['identity','session']))return fail('scope');
    let code=op==='init'?(fresh?'created':'exists'):'status';
    if(mut){
      const prev=rows[i];
      if(prev){
        if(!equal(m,prev,key))return fail('conflict');
        if(prev.state){
          if(op==='commit'&&!equal(m,prev,all))return fail('conflict');
          code='committed_repeat';
        }else code=op==='commit'?'committed':'pending_repeat';
      }else{
        const tail=rows.at(-1);
        if(i!==rows.length||(tail&&!tail.state))return fail('attempt');
        if(tail?.kind==='terminal')return fail('closed');
        if(op==='commit')return fail('unpaired');
        const next=tail?.kind==='forecast'?['observe']:i===LIMIT-1?['terminal']:['forecast','terminal'];
        if(!next.includes(kind))return fail('phase');
        code='begun';
      }
      if(code==='begun'||code==='committed'){
        if(m.fault==='before')return 71;
        rows[i]=pick(m,op==='begin'?key:all);
        if(m.fault==='after')return 72;
      }
    }
    const pending=rows.length&&!rows.at(-1).state?rows.at(-1):null;
    const n=rows.length-Number(pending!==null);
    const root=rows.slice(0,n).reduce(extend,seed(m.identity,m.session));
    return {ok:true,code,n,root,pending};
  };
}
function check(out,n,pending){
  ok(out.ok&&out.n===n&&out.root===plan.roots[n]);
  if(pending)ok(out.pending&&equal(out.pending,msg('begin',n),key));else ok(out.pending===null);
}
function test(){
  ok(plan.roots[0]===seed(plan.identity,plan.session));
  ok(plan.roots.length===26&&plan.events.length===25);
  ok(plan.roots.at(-1)==='5a1d7967b4dcd353597e594b98b5cc453b484f6fe7f0de76af7e02611f560c4c');
  const run=reference(),stats={};
  for(const [op,i,patch,expect,n,pending] of plan.tests){
    const out=run(msg(op,i,patch));
    ok((out.code??out)===expect);
    if(out.ok)check(out,n,pending);
    const s=run(msg('status'));
    if(expect==='missing')ok(s.code==='missing');else check(s,n,pending);
    stats[expect]=(stats[expect]||0)+1;
  }
  // All three fault choices at each of the first six durable changes.
  const choices=['none','before','after'];
  let cuts=0,exits=0;
  for(let v=0;v<3**6;v++){
    let z=v;
    const r=reference();check(r(msg('init')),0,false);
    for(let j=0;j<6;j++){
      const i=j>>1,commit=Boolean(j%2),op=commit?'commit':'begin',fault=choices[z%3];
      z=Math.floor(z/3);
      const out=r(msg(op,i,fault==='none'?{}:{fault}));
      if(fault==='none')ok(out.code===(commit?'committed':'begun'));
      else {ok(out===(fault==='before'?71:72));exits++}
      const durable=j+(fault==='before'?0:1);
      check(r(msg('status')),durable>>1,Boolean(durable%2));
      const retry=r(msg(op,i));
      const stable=commit?'committed_repeat':'pending_repeat';
      ok(retry.code===(fault==='before'?(commit?'committed':'begun'):stable));
      check(retry,(j+1)>>1,!commit);
      ok(r(msg(op,i,{fault:'after'})).code===stable);
      ok(r(msg(op,i,{request:'f'.repeat(64)})).code==='conflict');
      check(r(msg('status')),(j+1)>>1,!commit);
    }
    cuts++;
  }
  const a=reference();check(a(msg('init')),0,false);
  let repeats=0,conflicts=0;
  for(let i=0;i<25;i++){
    check(a(msg('begin',i)),i,true);
    check(a(msg('commit',i)),i+1,false);
    for(let j=0;j<=i;j++){
      for(const op of ['begin','commit']){
        const res=a(msg(op,j));ok(res.code==='committed_repeat');check(res,i+1,false);repeats++;
      }
      for(const k of ['request','state','receipt']){
        ok(a(msg('commit',j,{[k]:'a'.repeat(64)})).code==='conflict');conflicts++;
      }
    }
  }
  ok(a(msg('begin',25)).code==='closed');
  check(a(msg('status')),25,false);
  return {protocol:'clock-external-witness/1',cases:plan.tests.length,stats,first_six_change_schedules:cuts,
    simulated_interruptions:exits,archived_digest_rows:plan.events.length,historical_repeats:repeats,
    historical_conflicts:conflicts,final_root:plan.roots.at(-1),physical_processes:false};
}

console.log(JSON.stringify(test(),null,2));
