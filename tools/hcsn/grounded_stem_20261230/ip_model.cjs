'use strict';
const {digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {connect,verbs,selector,motor}=require('./ip_weights.cjs');
const {planner}=require('./ip_weights.json');
const methods=['transfer','direct','simple','idle','noType','noOrder',...verbs.slice(1,8).map(k=>'disable_'+k)];
function blocks(t,api,simple){
  const under=new Map(),want=new Map(t.objects.map(o=>[o,null]));
  let held=null,flatten=simple;
  for(const [r,x,y] of t.init){
    if(r==='ontable')under.set(x,null);
    if(r==='on')under.set(x,y);
    if(r==='holding')held=x;
  }
  for(const [r,x,y] of t.goal)if(r==='on')want.set(x,y);
  function next(){
    const occupied=new Set(under.values()),clear=x=>under.has(x)&&!occupied.has(x);
    const done=t.goal.every(([r,x,y])=>r==='on'?under.get(x)===y:r==='ontable'?under.get(x)===null:
        r==='clear'?clear(x):r==='holding'?held===x:r==='handempty'&&held===null);
    if(!held&&![...under.values()].some(Boolean))flatten=false;
    const state=[held,flatten,t.objects.map(x=>under.get(x))];
    const target=x=>flatten?null:want.get(x);
    const fixed=new Set();
    for(let pass=0;pass<t.objects.length;pass++){
      let change=false;
      for(const o of t.objects)if(!fixed.has(o)&&under.get(o)===target(o)&&(!target(o)||fixed.has(target(o)))){
        fixed.add(o);change=true;
      }
      if(!change)break;
    }
    const ready=x=>!target(x)||api.both(clear(target(x)),fixed.has(target(x)));
    let item=null,best=0;
    if(!held&&!done)for(const x of t.objects){
      const ok=api.both(clear(x),!fixed.has(x));
      const score=api.policy(6,ok,ready(x),!!under.get(x),!target(x));
      if(api.higher(score,best)){item=x;best=score}
    }
    const support=held?target(held):under.get(item);
    const action=api.policy(4,!!held,held?ready(held):item!==null,!!support,done);
    const args=action===1?[item]:action===2?[held]:action===3?[held,support]:[item,support];
    function take(){
      if(action===1||action===4){
        if(!item||held||!clear(item))return false;
        under.delete(item);held=item;
      }else if(action===2||action===3){
        if(!held||action===3&&(!support||!clear(support)))return false;
        under.set(held,action===2?null:support);held=null;
      }else return false;
      return true;
    }
    return {state,action,args,done,take};
  }
  return next;
}
function gripper(t,api,simple){
  const where=new Map(),goal=new Map(),carry=new Map(),arms=[],balls=[];
  let room=null;
  for(const [r,x,y] of t.init){
    if(r==='at-robby')room=x;
    if(r==='at')where.set(x,y);
    if(r==='carry')carry.set(y,x);
    if(r==='ball')balls.push(x);
    if(r==='gripper')arms.push(x);
  }
  let endRoom=null;
  for(const [r,x,y] of t.goal){
    if(r==='at')goal.set(x,y);
    if(r==='at-robby')endRoom=x;
  }
  const active=simple?arms.slice(0,1):arms;
  return function next(){
    const state=[room,arms.map(a=>carry.get(a)),balls.map(o=>where.get(o))];
    const done=t.goal.every(([r,x,y])=>r==='at'?where.get(x)===y:r==='at-robby'?room===x:
      r==='free'?!carry.has(x):r==='carry'&&carry.get(y)===x);
    const loaded=arms.find(a=>carry.has(a)),free=active.find(a=>!carry.has(a));
    const release=arms.find(a=>carry.has(a)&&goal.get(carry.get(a))===room);
    const dest=loaded?goal.get(carry.get(loaded)):null;
    let best=0,item=null;
    for(const x of balls){
      if(!where.has(x))continue;
      const wanted=goal.has(x)&&where.get(x)!==goal.get(x),here=where.get(x)===room;
      const score=api.policy(7,wanted,here,api.both(!!free,here),!loaded||dest===goal.get(x));
      if(api.higher(score,best)){item=x;best=score}
    }
    const fetch=item&&where.get(item)!==room?where.get(item):endRoom&&room!==endRoom?endRoom:null;
    const action=api.policy(5,!!release,best>=2,!!loaded,!!fetch);
    const to=dest||fetch;
    const args=action===7?[carry.get(release),room,release]:action===6?[item,room,free]:[room,to];
    function take(){
      if(action===7&&release){where.set(carry.get(release),room);carry.delete(release)}
      else if(action===6&&item&&free&&where.get(item)===room){where.delete(item);carry.set(free,item)}
      else if(action===5&&to&&to!==room)room=to;
      else return false;
      return true;
    }
    return {state,action,args,done,take};
  };
}
function plan(t,s=selector,m=motor,w=planner,mode='transfer'){
  check(methods.includes(mode),'mode');
  const copy=v=>v.map(r=>r.slice());
  if(mode==='noType'){s=copy(s);s[7][12]=3}
  if(mode==='noOrder'){m=copy(m);m[5].fill(4)}
  if(mode.startsWith('disable_')){
    w=copy(w);const k=verbs.indexOf(mode.slice(8));
    for(const i of [4,5])w[i]=w[i].map(v=>v===k?8:v);
  }
  const api=connect(s,m,w,mode==='direct'),actions=[],seen=new Set();
  const done=status=>({status,actions,calls:api.calls});
  if(mode==='idle')return done('idle');
  if(!['blocks','gripper-strips'].includes(t.domain))return done('unsupported');
  const next=(t.domain==='blocks'?blocks:gripper)(t,api,mode==='simple');
  for(let step=0;step<=8*t.objects.length+8;step++){
    const z=next(),code=JSON.stringify(z.state);
    if(z.action===0)return done(z.done?'done':'stuck');
    if(z.action===8)return done('denied');
    if(seen.has(code))return done('loop');
    seen.add(code);
    if(!z.take())return done('stuck');
    actions.push([verbs[z.action],...z.args]);
  }
  return done('limit');
}
function predict(q){
  const items=q.map(t=>{
    const out=methods.map(mode=>plan(t,selector,motor,planner,mode));
    check(JSON.stringify(out[0])===JSON.stringify(out[1]),'direct');
    return out;
  });
  return {input:digest(q),methods,items};
}
module.exports={plan,methods,predict,selector,motor,planner};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(predict(JSON.parse(fs.readFileSync(process.argv[2],'utf8'))))+'\n');
}
