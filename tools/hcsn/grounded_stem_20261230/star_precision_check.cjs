'use strict';
const a=require('node:assert/strict'), r=require('./star_precision.json');
a.equal(r.base.pin,require('./star_isolated.json').manifest.pin);
a.equal(new Set(Object.values(r).map(x=>x.pin)).size,5);
const expected={base:[0,0,0,0],f16:[129,0,81,0],i8:[129,115,67,54],guard:[0,0,0,0],keys:[0,0,0,0]};
for (const [k,v] of Object.entries(r)) {
  const s=v.act;
  a.equal(s.n,129);a.deepEqual([s.changed,s.wrong,s.refused,s.wrong_and_accepted],expected[k]);
  a(s.wrong_and_accepted<=s.wrong && s.wrong-s.wrong_and_accepted<=s.refused && s.wrong_and_accepted<=129-s.refused);
  for (const [kind,n,w] of [['front',72,18],['front_null',33,18],['old',1017,1017],['old_null',1031,1017]]){
    const x=v.panes[kind];
    a.deepEqual([x.rows,x.width,x.wrong,x.failed_rows,x.changed_rows],[n,w,0,0,0]);
    a(x.max_error>=0&&x.max_error<.25);
  }
  for(const [kind,n] of [['continuous',130],['exhaustive_pairs',1024]]){
    const x=v.history[kind];
    a.equal(x.symbols,n);a(x.margin>=10486);
    for(const key of ['cold_leaks','nonpositive','outside','weak_symbols','wrong_bits'])a.equal(x[key],0);
  }
  a.equal(v.pass_all,!s.wrong&&!s.refused);
}
a.equal(r.base.storage,100824092*4);a.equal(r.f16.storage,r.base.storage/2);
a.equal(r.guard.storage-r.i8.storage,3*(32768+7*1024+7+1024+7*1024)-4*(1024+1024+1));
console.log(JSON.stringify({tested:Object.keys(r).length,pass:Object.keys(r).filter(k=>r[k].pass_all),unsafe:r.i8.act.wrong_and_accepted}));
