'use strict';
const a=require('node:assert/strict');
const x=require('./depth_compare.json'),d=require('./depth_dual.json');
a.equal(x.fifo.wrong,0);a.equal(x.present.wrong,29267);
a.equal(x.softmax['1.0'].wrong,0);a.equal(x.softmax['4.0'].wrong,0);
a.equal(x.softmax['0.25'].wrong,11972);
a.equal(d.length,6);
a(d.every(v=>v.dyadic.length===113&&v.observed<1e-14));
a.equal(x.theta.length,12);
a(x.theta.every(v=>v.n===67872&&v.wrong>0&&!v.matched));
for(const gain of [320,340,380]){
  const s=require('./depth_reg'+gain+'.json');
  a.equal(s.gain,gain);
  a.equal(s.unique,23);a.equal(s.matches,23);a.equal(s.recovered,23);
  a.equal(s.nonzero,4424);a(s.restored);
  for(const q of [s.checks,s.identical,s.sheet]){
    a.equal(q.length,12);
    q.forEach((z,i)=>{
      a.equal(z.lag,i+1);a(z.min>.94&&z.max<1.01);
      a.equal(z.wrong,0);a.equal(z.padding_wrong,0);
    });
  }
  a.equal(s.checks.at(-1).available,67872);
  a.equal(s.knockout.length,24);
  for(const [i,kind,n] of s.knockout){
    if(gain===380&&i%2===0){
      a.equal(kind,'domain');a.match(n,/overflow/);
    }else {a.equal(kind,1);a.equal(n,0)}
  }
}
console.log(JSON.stringify({perModel:67872,distinctSheets:23,dual:d.length,theta:x.theta.length}));
