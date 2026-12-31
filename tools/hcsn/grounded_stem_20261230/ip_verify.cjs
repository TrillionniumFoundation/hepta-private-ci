'use strict';
// Independent STRIPS interpreter. It never calls a planner or any ranking policy.
const {read,one,terms}=require('./ip_input.cjs');
const {check}=require('./sv_form.cjs');
function domain(raw){
  const doc=read(raw),[name]=one(doc,'domain');
  const arity=new Map(one(doc,':predicates').map(p=>[p[0],p.length-1]));
  const actions=new Map();
  function atom(a){
    const neg=a[0]==='not';
    const t=neg?a[1]:a;
    check(arity.get(t[0])===t.length-1,'predicate');
    return {neg,t};
  }
  for(const row of doc.filter(v=>v[0]===':action')){
    const get=key=>{const i=row.indexOf(key);check(i>=2,'schema');return row[i+1]};
    const params=get(':parameters');
    check(!actions.has(row[1])&&params.every(q=>q.startsWith('?')),'signature');
    actions.set(row[1],{params,pre:terms(get(':precondition')).map(atom),eff:terms(get(':effect')).map(atom)});
  }
  return {name,arity,actions};
}
function replay(t,d,plan,capture=false){
  const facts=new Set(),objects=new Set(t.objects);
  const good=p=>d.arity.get(p[0])===p.length-1&&p.slice(1).every(o=>objects.has(o));
  const key=p=>p.join(' ');
  let steps=0,repeated=0,zero=0,invalid=null;
  const seen=new Set(),tokens={};
  const complete=()=>t.goal.every(p=>facts.has(key(p)));
  if(d.name!==t.domain||![...t.init,...t.goal].every(good))invalid='input';
  for(const p of t.init)facts.add(key(p));
  const before=complete();
  for(const [name,...args] of plan.actions){
    if(invalid)break;
    const op=d.actions.get(name);
    if(!op||op.params.length!==args.length||!args.every(a=>objects.has(a))){invalid='signature';break}
    const env=new Map(op.params.map((v,i)=>[v,args[i]]));
    const ground=p=>key(p.map(v=>env.get(v)??v));
    if(op.pre.some(p=>facts.has(ground(p.t))===p.neg)){invalid='precondition';break}
    const code=JSON.stringify([...facts].sort());
    if(seen.has(code))repeated++;
    seen.add(code);
    for(const p of op.eff)if(p.neg)facts.delete(ground(p.t));
    for(const p of op.eff)if(!p.neg)facts.add(ground(p.t));
    zero+=JSON.stringify([...facts].sort())===code;
    tokens[name]=(tokens[name]||0)+1;
    steps++;
  }
  const reached=!invalid&&complete();
  return {success:reached&&plan.status==='done',reached,before,invalid,steps,repeated,zero,tokens,...(capture?{snapshot:[...facts].sort().map(v=>v.split(' '))}:{})};
}
module.exports={domain,replay};
