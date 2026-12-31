'use strict';
const {check}=require('./sv_form.cjs');
const {project}=require('./ip_input.cjs');
const {domain,replay}=require('./ip_verify.cjs');
const {plan,selector,motor,planner,methods}=require('./ip_model.cjs');
function fixture(t,name='example'){
  const atom=p=>'('+p.join(' ')+')';
  return '(define (problem '+name+') (:domain '+t.domain+') (:objects '+t.objects.join(' ')+') '+
     '(:init '+t.init.map(atom).join(' ')+') (:goal (and '+t.goal.map(atom).join(' ')+')))';
}
function stacks(){
  const objects=['a','b','c','d'],out=[];
  for(let v=0;v<625;v++){
    const down=objects.map((_,i)=>Math.floor(v/5**i)%5-1);
    const base=down.filter(i=>i>=0);
    if(new Set(base).size!==base.length)continue;
    let bad=false;
    for(let i=0;i<4;i++){
      let a=i;
      for(let k=0;k<4&&a>=0;k++)a=down[a];
      if(a!==-1)bad=true;
    }
    if(bad)continue;
    const goal=down.map((b,j)=>b===-1?['ontable',objects[j]]:['on',objects[j],objects[b]]);
    const clear=objects.flatMap((o,i)=>base.includes(i)?[]:[['clear',o]]);
    out.push({objects,goal,full:[['handempty'],...goal,...clear]});
  }
  return out;
}
function balls(n,mask=0){
  const locations=['a','b'],arms=['l','r'],balls=Array.from({length:n},(_,i)=>'b'+i);
  const init=locations.map(r=>['room',r]).concat([['at-robby','a']],arms.flatMap(g=>[['gripper',g],['free',g]]));
  const goal=[];
  for(const [i,b] of balls.entries()){
    const j=(mask>>i)&1;
    init.push(['ball',b],['at',b,locations[j]]);goal.push(['at',b,locations[1-j]]);
  }
  return {domain:'gripper-strips',objects:locations.concat(arms,balls),init,goal};
}
function verify(a,b){
  const B=domain(a),G=domain(b),s=stacks();
  const verbed={};
  function run(t,d){
    const p=plan(t),q=plan(t,selector,motor,planner,'direct'),r=replay(t,d,p);
    check(JSON.stringify(p)===JSON.stringify(q),'policy');
    check(r.success&&!r.zero&&!r.repeated,'plan');
    for(const k of Object.keys(r.tokens))verbed[k]=(verbed[k]||0)+1;
    return r.steps;
  }
  const blocks={states:s.length,pairs:0,steps:0,max:0,empty:0};
  check(s.length===73,'enumeration');
  for(const x of s)for(const y of s){
    const t=project(fixture({domain:'blocks',objects:x.objects,init:x.full,goal:y.goal}));
    const k=run(t,B);
    check(k<=16,'bound');
    blocks.pairs++;blocks.steps+=k;blocks.max=Math.max(blocks.max,k);blocks.empty+=!k;
  }
  const grip={n:0,uniform:0,steps:0};
  for(let n=1;n<=12;n++)for(let i=0;i<(n<=6?(1<<n):1);i++){
    const t=project(fixture(balls(n,i))),k=run(t,G);
    if(i===0){check(k===2*n+2*Math.ceil(n/2)-1,'capacity');grip.uniform++}
    grip.n++;grip.steps+=k;
  }
  const t=project(fixture(balls(3))),p=plan(t);
  const bad=[
    {...p,actions:p.actions.slice(1)},
    {...p,actions:p.actions.slice(0,-1)},
    {...p,actions:[['move','a','unknown']]},
    {...p,actions:[['drop','b0','b','l']]},
    {...p,actions:[p.actions[0],...p.actions]}
  ];
  check(bad.every(v=>!replay(t,G,v).success),'fault detection');
  const probe=require('./ip_score.cjs').score;
  const bench=require('./ip_model.cjs').predict;
  const stress=[s.map((v,i)=>project(fixture({domain:'blocks',objects:v.objects,init:v.full,goal:s[(i+8)%s.length].goal}))),
    Array.from({length:10},(_,j)=>project(fixture(balls(j+1))))];
  const trials=stress.map((q,j)=>{
    const stats=probe(q,bench(q).items,j?G:B);
    return {passed:stats.passed,recovery:stats.recovery,steps:stats.table.transfer.steps,simple:stats.table.simple.steps};
  });
  check(trials.every(x=>x.passed&&x.recovery.offered===x.recovery.new),'stress');
  return {blocks,grip,verbed,rejected:bad.length,trials};
}
module.exports={verify,fixture,balls,stacks};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(verify(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
