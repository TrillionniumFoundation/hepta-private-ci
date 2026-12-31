'use strict';
const {digest}=require('./gsm_edit.cjs');
const {check,good}=require('./sv_form.cjs');
const old=require('./ip_model.cjs');
const {connect,verbs}=require('./ip_weights.cjs');
const {selector,motor}=old;
const methods=['frozen','project','weight','skipFixed','edited','ordinary','reverse','rollback','saturate','zero'];
function edit(w,from,to){
  check(good(w)&&w[6][11]===from&&Number.isInteger(to)&&to>=0&&to<=3,'edit');
  const z=w.map(row=>row.slice());z[6][11]=to;return z;
}
const planner=edit(old.planner,1,2);
function shared(x,under,want,fixed,inclusive){
  const base=new Set();
  for(let y=under.get(x);y;y=under.get(y)){
    if(base.has(y))return false;
    base.add(y);
  }
  const seen=new Set();
  for(let z=want.get(x);z;z=want.get(z)){
    if(seen.has(z))return false;
    if(fixed.has(z))return inclusive&&base.has(z);
    if(base.has(z))return true;
    seen.add(z);
  }
  return false;
}
function blocks(t,api,mode){
  const under=new Map(),want=new Map(t.objects.map(o=>[o,null]));
  let held=null;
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
    const state=[held,t.objects.map(x=>under.get(x))];
    const target=x=>want.get(x);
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
      const place=ready(x),stacked=!!under.get(x);
      let hint=false;
      if(ok&&!place&&stacked&&mode!=='weight'){
        hint=shared(x,under,want,fixed,mode!=='skipFixed');
        if(mode==='reverse')hint=!hint;
      }
      const score=api.policy(6,ok,place,stacked,!target(x)||hint);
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
function plan(t,s=selector,m=motor,w=planner,mode='edited'){
  check(methods.includes(mode),'mode');
  if(mode==='frozen')return old.plan(t,s,m,old.planner);
  if(mode==='project')w=old.planner;
  if(mode==='rollback')w=edit(w,2,1);
  if(mode==='saturate')w=edit(w,2,3);
  if(mode==='zero')w=edit(w,2,0);
  if(t.domain!=='blocks')return old.plan(t,s,m,w,mode==='ordinary'?'direct':'transfer');
  const api=connect(s,m,w,mode==='ordinary');
  if(mode==='ordinary'){
    const base=api.policy;
    api.policy=(r,a,b,c,d)=>{
      const v=base(r,a,b,c,d);
      return r===6&&a&&!b&&c&&d?2:v;
    };
  }
  const actions=[],seen=new Set(),next=blocks(t,api,mode);
  const end=status=>({status,actions,calls:api.calls});
  for(let step=0;step<=8*t.objects.length+8;step++){
    const z=next(),code=JSON.stringify(z.state);
    if(z.action===0)return end(z.done?'done':'stuck');
    if(z.action===8)return end('denied');
    if(seen.has(code))return end('loop');
    seen.add(code);
    if(!z.take())return end('stuck');
    actions.push([verbs[z.action],...z.args]);
  }
  return end('limit');
}
function predict(q){
  const items=q.map(t=>methods.map(mode=>plan(t,selector,motor,planner,mode)));
  return {input:digest(q),methods,items};
}
module.exports={plan,methods,predict,selector,motor,planner,edit,shared};
if(require.main===module){
  const fs=require('node:fs');
  if(process.argv[2]==='payload')process.stdout.write(JSON.stringify({planner})+'\n');
  else process.stdout.write(JSON.stringify(predict(JSON.parse(fs.readFileSync(process.argv[2],'utf8'))))+'\n');
}
