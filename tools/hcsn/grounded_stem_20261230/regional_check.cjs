'use strict';
const a=require('node:assert/strict'),sha=x=>require('node:crypto').createHash('sha256').update(x).digest('hex');
const {data,lex,out}=require('./meta_routes.cjs'),K=require('./knowledge_bank.cjs');
const h=require('./regional_hosts.json'),r=require('./regional_delay.json'),m=require('./meta_routes.json');
const lines=data.ids.map((i,j)=>[data.cities[j],...[[1],[1,2],[1,3]].map(q=>lex[K.traverse(lex,out,i,q)].code)]);
const countries=[...new Set(lines.map(x=>x[1]))].sort(),regions='AF AS EU NA OC SA'.split(' ');
const format=arr=>arr.map(x=>x.join(',')+'\n').join('');
a.deepEqual(countries,r.countries);a.equal(sha(format(lines)),r.body);a.equal(r.body,m.new_digest);
a.equal(r.source,m.full);a.equal(r.register,require('./depth_reg340.json').pin);
const raw=lines.flatMap(([,code,reg,cur],i)=>{
  let v=(32*i+countries.indexOf(code))*8+regions.indexOf(reg);
  for(const c of cur)v=32*v+c.charCodeAt(0)-65;
  return Array.from({length:28},(_,k)=>v>>k&1);
});
a.equal(sha(Buffer.from(raw)),r.wire);
a.equal(r.lag,12);a.equal(r.valid,728);a.deepEqual(r.unique,[24,26]);a(r.margin>.98);
a.deepEqual(r.controls,{bits:728,copies:650,early:12,missing:26,pairs:325,plain_undetected:3});
a.equal(r.effects,0);
const rows=regions.map(k=>[k,100,100+10*lines.filter(v=>v[2]===k).length]);
a.deepEqual(rows,r.request);
for(const p of Object.values(h)){
    a.equal(p.exit,0);a(p.reply.removed);
    const body=JSON.stringify(p.reply).replaceAll('":','": ').replaceAll(',',', ')+'\r\n';
    a.equal(sha(body),p.chunk);
    a.equal(p.reply.plan,sha(JSON.stringify(rows)));
    a.deepEqual(p.reply.sums,[600,860,600]);
}
const e=h.desktop.reply,f=h.android.reply;
for(const k of ['register','wire','source','request'])a.deepEqual(e[k],r[k]);
a.equal(e.formulas,18);a.equal(e.reopened,3);a.equal(e.opposite_controls,30);
const sums=[0,1,0].map(v=>sha(JSON.stringify(rows.map(([k,x,y])=>[k,x,v?y:x,v?y-x:0]))));
a.deepEqual([e.before,e.saved,e.inverse],sums);
a.deepEqual(f.digests,sums);a(f.inverse_bytes);a.equal(f.stale_refused,2);a.equal(f.app_launches,0);
console.log(JSON.stringify({rows:lines.length,tests:Object.values(r.controls).slice(0,5).reduce((a,b)=>a+b),totals:e.sums,restored:true}));
