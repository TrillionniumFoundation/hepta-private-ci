'use strict';
// Post-seal exact block-distance diagnostic for positive support goals.
// The graph construction does not call the three-table plan generator.
const {check}=require('./sv_form.cjs');
const {sha,digest}=require('./gsm_edit.cjs');
const {domain,replay}=require('./ip_verify.cjs');
function levels(objects,facts,start){
  const keys=new Set(objects),under=new Map(),over=new Map();
  const clear=new Set();
  let empty=0;
  for(const [r,x,y] of facts){
    if(start&&r==='handempty'){empty++;continue}
    if(start&&r==='clear'){clear.add(x);continue}
    if(r!=='ontable'&&r!=='on'||!keys.has(x)||under.has(x))return;
    if(r==='on'){
      if(!keys.has(y)||over.has(y))return;
      over.set(y,x);
    }
    under.set(x,r==='on'?y:null);
  }
  if(start&&(empty!==1||under.size!==objects.length||objects.some(x=>clear.has(x)===over.has(x))))return;
  for(const x of objects){
    let p=x;
    for(let i=0;p;i++){
      if(i>=objects.length)return;
      p=under.get(p);
    }
  }
  return {under,over};
}
function exact(t){
  const a=levels(t.objects,t.init,true),b=levels(t.objects,t.goal,false);
  if(!a||!b||t.domain!=='blocks')return null;
  const moved=new Set();
  for(const [x,y] of b.under){
    if(a.under.get(x)!==y)moved.add(x);
    const z=a.over.get(y);
    if(z&&z!==x)moved.add(z);
  }
  for(const y of moved)if(a.over.has(y))moved.add(a.over.get(y));
  const names=[...moved].sort(),n=names.length;
  const id=new Map(names.map((x,i)=>[x,i]));
  const eligible=names.filter(x=>a.under.get(x)&&b.under.get(x));
  const deps=[];
  for(const x of names){
    const z=a.under.get(x),y=b.under.get(x),w=a.over.get(y);
    if(moved.has(z))deps.push([id.get(x),id.get(z)]);
    if(moved.has(y))deps.push([n+id.get(y),n+id.get(x)]);
    if(w&&w!==x)deps.push([id.get(w),n+id.get(x)]);
  }
  const split=new Set();
  let tried=0;
  function schedule(){
    tried++;
    const vertices=names.map((x,i)=>i);
    for(const x of split)vertices.push(n+id.get(x));
    const norm=k=>k>=n&&!split.has(names[k-n])?k-n:k;
    const ins=Array(2*n).fill(0),edges=Array.from(ins,()=>[]);
    function edge(p,q){edges[p].push(q);ins[q]++}
    for(const [p,q] of deps)edge(norm(p),norm(q));
    for(const x of split)edge(id.get(x),n+id.get(x));
    const queue=vertices.filter(k=>!ins[k]);
    for(const k of queue)for(const q of edges[k])if(--ins[q]===0)queue.push(q);
    if(queue.length!==vertices.length)return;
    const actions=[];
    for(const k of queue){
      const x=names[k%n],from=k<n&&a.under.get(x),to=(k>=n||!split.has(x))&&b.under.get(x);
      actions.push(from?['unstack',x,from]:['pick-up',x],to?['stack',x,to]:['put-down',x]);
    }
    return {tried,moved:n,via:split.size,lower:2*(n+split.size),plan:{status:'done',actions}};
  }
  function search(i,k){
    if(!k)return schedule();
    for(let j=i;j<=eligible.length-k;j++){
      split.add(eligible[j]);
      const solution=search(j+1,k-1);
      if(solution)return solution;
      split.delete(eligible[j]);
    }
  }
  for(let k=0;k<=eligible.length;k++){
    const solution=search(0,k);
    if(solution)return solution;
  }
  throw Error('no full split schedule');
}
function relabel(t,i,kind){
  const {project}=require('./ip_input.cjs'),{fixture}=require('./ip_check.cjs');
  const labels=t.objects.map((_,j)=>'item'+String(j).padStart(4,'0'));
  if(kind==='reverse')labels.reverse();
  if(kind==='rotate')labels.push(labels.shift());
  if(kind==='scramble'){
    const ranked=labels.map(x=>[sha('ip-rename-'+i+'-'+x),x]).sort();
    labels.splice(0,labels.length,...ranked.map(v=>v[1]));
  }
  const map=new Map(t.objects.map((x,j)=>[x,labels[j]]));
  const back=new Map(t.objects.map((x,j)=>[labels[j],x]));
  const convert=facts=>facts.map(([h,...args])=>[h,...args.map(a=>map.get(a))]).reverse();
  const task=project(fixture({domain:t.domain,objects:labels.slice().reverse(),init:convert(t.init),goal:convert(t.goal)}));
  return {task,back};
}
function sensitivity(q,domains,items,records){
  const {plan}=require('./ip_model.cjs'),{capacity}=require('./ip_score.cjs');
  const dom=Object.values(domains).map(domain),out={};
  for(const d of dom){
    out[d.name]={};
    for(const kind of ['sameOrder','reverse','rotate','scramble']){
      const g={n:0,success:0,steps:0,changed:0,shorter:0,longer:0,optimal:0,lower:0,failed:[]};
      for(const [i,t] of q.entries()){
        if(t.domain!==d.name)continue;
        const {task,back}=relabel(t,i,kind),z=plan(task);
        const actions=z.actions.map(([verb,...args])=>[verb,...args.map(a=>back.get(a))]);
        const r=replay(task,d,z),s=replay(t,d,{actions,status:z.status});
        const prev=items[i][0].actions;
        const lower=d.name==='blocks'?records.find(x=>x.index===i)?.lower:capacity(t);
        g.n++;g.steps+=r.steps;g.success+=r.success&&s.success;
        if(!r.success||!s.success)g.failed.push(i);
        g.changed+=JSON.stringify(actions)!==JSON.stringify(prev);
        g.shorter+=r.success&&r.steps<prev.length;g.longer+=r.steps>prev.length;
        if(Number.isInteger(lower)){
          g.lower+=lower;g.optimal+=r.success&&r.steps===lower;
          check(!r.success||r.steps>=lower,'bound under relabeling');
        }
      }
      out[d.name][kind]=g;
    }
  }
  return out;
}
function reference(d){
  const states=require('./ip_check.cjs').stacks(),objects=states[0].objects;
  const all=new Map(),edges=[];
  let edgeCount=0;
  for(const [i,s] of states.entries()){
    edges[i]=[];
    for(const [j,x] of states.entries()){
      const delta=s.goal.map((f,k)=>f[2]!==x.goal[k][2]?k:-1).filter(k=>k>=0);
      if(delta.length!==1)continue;
      const k=delta[0],o=objects[k],before=s.goal[k][2],after=x.goal[k][2];
      if(!s.full.some(f=>f[0]==='clear'&&f[1]===o))continue;
      const actions=[before?['unstack',o,before]:['pick-up',o],after?['stack',o,after]:['put-down',o]];
      const r=replay({domain:d.name,objects,init:s.full,goal:x.full},d,{status:'done',actions});
      check(r.success,'edge');
      edges[i].push(j);edgeCount++;
    }
    for(let mask=0;mask<16;mask++){
      const goal=s.goal.filter((_,k)=>(mask>>k)&1),key=JSON.stringify(goal);
      if(!all.has(key))all.set(key,{goal,hits:[]});
      all.get(key).hits.push(i);
    }
  }
  let full=0,partial=0,max=0;
  for(const [i,s] of states.entries()){
    const q=[i],dist=[...states].fill(Infinity);
    dist[i]=0;
    for(const k of q)for(const j of edges[k])if(!Number.isFinite(dist[j])){
      dist[j]=dist[k]+2;
      q.push(j);
    }
    check(q.length===states.length,'disconnected');
    for(const {goal,hits} of all.values()){
      const t={domain:d.name,objects,init:s.full,goal};
      const v=Math.min(...hits.map(j=>dist[j])),z=exact(t);
      check(z&&z.lower===v,'BFS disagreement');
      check(replay(t,d,z.plan).success&&z.plan.actions.length===v,'constructive');
      max=Math.max(max,v);
      if(goal.length===objects.length)full++;else partial++;
    }
  }
  return {states:states.length,edgeCount,goals:all.size,full,partial,max};
}
function audit(root,p){
  const {acquire}=require('./ip_stage.cjs'),seal=require('./ip_seal.json');
  const {q,domains,meta}=acquire(root);
  check(sha(p)===seal.prediction&&digest(meta)===digest(seal.meta),'binding');
  const d=domain(domains.blocks),items=JSON.parse(p).items;
  const records=[],stats={n:0,full:0,optimal:0,lower:0,actual:0,gap:0,maxGap:0,tried:0,maxTried:0,moved:0,via:0};
  for(const [i,t] of q.entries()){
    if(t.domain!==d.name)continue;
    stats.n++;
    const z=exact(t);
    if(!z){records.push({index:i,unsupported:true});continue}
    const r=replay(t,d,z.plan),a=replay(t,d,items[i][0]);
    check(r.success&&a.success&&r.steps===z.lower&&a.steps>=r.steps,'witness');
    const gap=a.steps-r.steps;
    stats.full+=t.objects.length===t.goal.length;
    stats.lower+=z.lower;stats.actual+=a.steps;stats.gap+=gap;stats.optimal+=!gap;
    stats.tried+=z.tried;stats.moved+=z.moved;stats.via+=z.via;
    stats.maxGap=Math.max(stats.maxGap,gap);stats.maxTried=Math.max(stats.maxTried,z.tried);
    records.push({index:i,objects:t.objects.length,moved:z.moved,via:z.via,tried:z.tried,lower:z.lower,actual:a.steps,gap});
  }
  return {reference:reference(d),stats,sensitivity:sensitivity(q,domains,items,records),records};
}
module.exports={exact,levels,reference,audit};
if(require.main===module){
  const [root,p]=process.argv.slice(2);
  process.stdout.write(JSON.stringify(audit(root,require('node:fs').readFileSync(p,'utf8')))+'\n');
}
