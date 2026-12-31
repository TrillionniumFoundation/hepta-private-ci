'use strict';
// Small stop-and-wait model. An authentic, current response must be causally linked to a request.
const need=x=>{if(!x)throw Error('mismatch')};
const eq=(x,y)=>need(JSON.stringify(x)===JSON.stringify(y));
function model(){
  const queue=[[0,0,0]],seen=new Set();
  let edges=0;
  while(queue.length){
    const [a,w,p]=queue.pop(),id=[a,w,p].join();
    if(seen.has(id))continue;
    seen.add(id);
    need(w===a||w===a+1&&p);
    need(a<=4&&w<=4&&(!p||a<4));
    const next=[[a,w,p]]; // rejection, loss, pre-commit exit or repeat of latest
    if(a<4)next.push([a,w,1]); // send or replace challenge
    if(p&&w===a)next.push([a,w+1,p]); // witness commit
    if(p&&w===a+1)next.push([a+1,w,0]); // matching receipt and client commit
    queue.push(...next);edges+=next.length;
  }
  need(seen.size===13);
  return {states:seen.size,edges,max_gap:1};
}
function check(steps){
  const events=require('./kroute_sources.json').events;
  const x=[1,...events[0].after.slice(0,6)],y=[1,...events[1].after.slice(0,6)];
  const state=[[1,0,0,'0','0','0','0'],x,y,y,[2,...y.slice(1)]];
  const ops=[0,['event',events[0].input],['event',events[1].input],['read',13],['revoke',y]];
  const status=['','advance','advance','read','revoked'],votes=[null,[0,0],[1,0],[0,0],null];
  const writes=[0,1,2,2,3];
  const fresh=new Set();
  function unique(x){need(typeof x==='string'&&/^[0-9a-f]{32}$/.test(x)&&!fresh.has(x));fresh.add(x)}
  need(Array.isArray(steps)&&steps.length===4);
  const sid=steps[0][0][1];unique(sid);
  let previous='';
  for(let i=1;i<=4;i++){
    const s=steps[i-1];need(Array.isArray(s)&&s.length===5);
    const [req,rep,ok,left,right]=s,nonce=req[4],tag=rep[6];
    unique(nonce);unique(tag);
    eq(req,['kpair1',sid,'ask',i,nonce,previous,ops[i],state[i-1]]);
    eq(rep,['kpair1',sid,'done',i,nonce,previous,tag,status[i],state[i],votes[i]]);
    eq(ok,['accepted',sid,i,tag,status[i],votes[i]]);
    for(const [role,obj] of [['data',left],['witness',right]]){
      const row={role,sid,cursor:i,writes:writes[i],pending:false,tag,generation:state[i][0]};
      eq(Object.keys(obj).sort(),Object.keys(row).sort());
      for(const key in row)eq(obj[key],row[key]);
    }
    previous=tag;
  }
  return {steps:4,writes:3,votes:votes.slice(1),generation:2};
}
module.exports={model,check};
if(require.main===module){
  need(process.argv.length===2||process.argv.length===3&&process.argv[2]==='-');
  const out={model:model()};
  if(process.argv.length===3)out.matched=check(JSON.parse(require('node:fs').readFileSync(0,'utf8')));
  console.log(JSON.stringify(out));
}
