'use strict';
const a=require('node:assert/strict'),t=require('./star_bank.json'),d=require('./star_full.json');
const {play}=require('./star_score.cjs'),ref=play(d,true),m=require('./meta_routes.json');
a.equal(m.full,t.anchor);a.equal(m.new_digest,t.body);a.equal(t.history.repairs,26);
a.equal(t.states.length,16);a.equal(t.restored,16);a.equal(t.forecasts.length,8);
a.equal(t.states.at(-1).pin,t.final);
a.equal(t.protected,1017**2-1216);a.equal(t.split_vm.good,16+2*64*8);
a.equal(t.split_vm.denied,12);a.equal(t.selection_vm.success,120);
let previous=Array(1216).fill(0),writes=0,s=0;
function replace(index,bytes,name){
  const v=t.states[s++];
  a.equal(v.tag,name);
  const delta=bytes.filter((x,i)=>x!==previous[index+i]).length;
  a.equal(delta,v.writes);writes+=delta;
  previous.splice(index,bytes.length,...bytes);
  a.equal(v.outside_columns,0);a.equal(v.drift,818);a(v.unit_drift>0&&v.unit_drift<.00039);
}
const b7=(x,n)=>Array.from({length:n},(_,i)=>Math.floor(x/7**i)%7);
const counts=v=>v.flatMap(x=>x.flatMap(y=>b7(y,6)));
const digits=v=>v.flat().flatMap(x=>b7(x+24,2));
replace(0,counts(d.initial).concat(digits(ref[0].prior)),'initial');
for(const [j,v] of ref.entries()){
  const out=t.forecasts[j];
  for(const k of ['prior','picks'])a.deepEqual(out[k],v[k]);
  a.deepEqual(out.q,v.pred);
  replace(0,counts(v.running),'counts'+j);
  if(j<7){
    a.deepEqual(out.next,v.next);
    replace(1152,digits(v.next),'preference'+j);
  }else a(!Object.hasOwn(out,'next')&&!Object.hasOwn(out,'votes'));
}
a.equal(writes,2388);a.equal(s,16);
if(require.main===module)console.log(JSON.stringify({writes,states:s,probabilities:128*ref.length,actions:t.actions}));
module.exports=previous;
