'use strict';
const a=require('node:assert/strict'),r=require('./theta_age_hia.json'),t=require('./theta_tick.cjs').make(63);
const sha=b=>require('node:crypto').createHash('sha256').update(b).digest('hex');
const b=Buffer.alloc(64);
r.W.flat().forEach((v,k)=>b.writeFloatLE(v,4*k));a.equal(sha(b),r.weights);
a.equal(r.log.denied,68);
a.equal(r.log.passed,r.queries+r.transitions+6);a.equal(r.composed,r.transitions*64);
a.equal(r.states,129);a.equal(r.transitions,r.states*3*65);
let n=0,w=0,margin=Infinity;
for(let s of [-1,0,1])for(let age=0;age<(s?64:1);age++){
 const q=t.encode(s,s?age:null);
 for(let L=0;L<64;L++){
  const z=[q,L,Number(!L),1];
  const score=r.W.map(row=>row.reduce((t,x,j)=>Math.fround(t+Math.fround(x*z[j])),0));
  const order=score.slice().sort((x,y)=>y-x);
  margin=Math.min(margin,order[0]-order[1]);
  a.equal([-1,1,0,null][score.indexOf(order[0])],t.query(q,L));
  for(const [k,u] of t.scores(q,L).entries())if(score[k]!==u){a(!L&&k===2);w++}
  n++;
 }
}
a.equal(n,r.queries);a.equal(w,r.states);a.equal(margin,r.margin);
const c=require('./delta11_replay.json').short;
a(c.same);a.equal(c.ttl,3);
a.deepEqual(r.short,c.ages.map(v=>({state:t.encode(c.sign,v),answer:t.query(t.encode(c.sign,v),c.ttl)})));
console.log(JSON.stringify({n,margin,w,answers:r.short.map(x=>x.answer)}));
