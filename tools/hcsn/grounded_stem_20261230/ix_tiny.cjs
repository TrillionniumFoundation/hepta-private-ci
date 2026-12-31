'use strict';
const {check}=require('./sv_form.cjs');
const {canonical}=require('./ix_stage.cjs');
const {stacks}=require('./ip_check.cjs');
const {plan}=require('./ix_model.cjs');
const old=require('./ip_model.cjs');
const {domain,replay}=require('./ip_verify.cjs');
const {exact}=require('./ip_bounds.cjs');
function permutations(xs){
  return xs.length?xs.flatMap((x,i)=>permutations(xs.filter((_,j)=>j!==i)).map(p=>[x,...p])):[[]];
}
function validate(d){
  const states=stacks(),objects=states[0].objects,perms=permutations(objects);
  const goals=new Map(),forward=new Map(),reverse=new Map();
  for(const s of states)for(let k=0;k<16;k++){
    const subset=s.goal.filter((_,i)=>(k>>i)&1);
    goals.set(JSON.stringify(subset),subset);
  }
  const counts=()=>({n:0,solved:0,base:0,edited:0,lower:0,shorter:0,longer:0,optimal:0});
  const groups={full:counts(),partial:counts()};
  for(const a of states)for(const goal of goals.values()){
    const t={domain:'blocks',objects,init:a.full,goal};
    const c=canonical(t);
    function word(p){
      const key=f=>f.map(([r,x,y])=>[r,p[objects.indexOf(x)],p[objects.indexOf(y)]].join('.')).sort();
      return JSON.stringify([key(a.goal),key(goal)]);
    }
    const brute=perms.map(word).sort()[0];
    check(c&&(!forward.has(c)||forward.get(c)===brute)&&(!reverse.has(brute)||reverse.get(brute)===c),'isomorphism');
    forward.set(c,brute);reverse.set(brute,c);
    const x=replay(t,d,old.plan(t)),y=replay(t,d,plan(t)),z=exact(t);
    const g=goal.length===4?groups.full:groups.partial;
    g.n++;g.solved+=x.success&&y.success;
    g.base+=x.steps;g.edited+=y.steps;g.lower+=z.lower;
    g.shorter+=y.steps<x.steps;g.longer+=y.steps>x.steps;g.optimal+=y.success&&y.steps===z.lower;
  }
  return {classes:forward.size,permutations:perms.length,goals:goals.size,groups};
}
module.exports={validate};
if(require.main===module){
  const raw=require('node:fs').readFileSync(process.argv[2],'utf8');
  process.stdout.write(JSON.stringify(validate(domain(raw)))+'\n');
}
