'use strict';
const {check}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
const {infer,selector,motor,lex}=require('./sg_model.cjs');
const {design,step}=require('./sg_motor.cjs');
const {replay}=require('./sg_score.cjs');
const {project}=require('./sg_strip.cjs');
const range=[0,1,2,3];
function verify(){
  check(digest(motor)===digest(design()),'assignment');
  const baseline=selector.map(t=>t.slice());baseline[7][12]=3;
  const hist=Array(10).fill(0),values=[];
  let controls=0,vertical=0,rejections=0;
  for(const x of range)for(const y of range)for(const h of range)for(const gx of range)for(const gy of range){
    const q={cmd:'walk,to,a,red,circle',grid:4,at:[x,y,h],items:[
      {type:'circle',color:'red',x:gx,y:gy,size:1},
      {type:'square',color:'red',x:(gx+1)%4,y:gy,size:2},
      {type:'circle',color:'blue',x:gx,y:(gy+1)%4,size:1}]};
    const v=infer(q),d=infer(q,selector,motor,'direct'),u=infer(q,selector,motor,'vertical');
    const end=replay(q,v.actions),alt=replay(q,u.actions);
    const distance=Math.abs(gx-x)+Math.abs(gy-y);
    check(digest(v)===digest(d)&&digest(end)===digest(v.end)&&end[0]===gx&&end[1]===gy,'route');
    check(v.actions.filter(a=>a==='walk').length===distance&&v.actions.length<=9,'path');
    check(alt[0]===gx&&alt[1]===gy,'alternate path');
    hist[v.actions.length]++;
    vertical+=digest(v.actions)!==digest(u.actions);
    controls+=digest(infer(q,baseline,motor,'lex'))!==digest(v);
    values.push(step(x,y,h,gx,gy,motor));
  }
  const q={cmd:'walk to a red circle',grid:4,at:[0,0,0],
     items:[{type:'circle',color:'red',size:1,x:1,y:0}]};
  for(const [cmd,reason] of [['push a red circle','verb'],['walk to a big circle','size'],
    ['walk to a red circle then walk to a red circle','compound'],['walk to a circle while spinning','compound'],
    ['walk to a green square','missing'],['walk to a violet circle','syntax'],['pull a square','verb']]){
    const a=infer({...q,cmd});check(a.reason===reason&&!a.actions.length&&a.target===null,'unsupported');rejections++;
  }
  check(infer({...q,items:q.items.concat({...q.items[0],x:2})}).reason==='ambiguous','multiple objects');
  check(infer({...q,grid:5}).reason==='scene','grid');
  const damaged=motor.map(t=>t.slice());damaged[4][0]=1;damaged[7][1]=0;
  check(infer(q,selector,damaged).reason==='loop','spinning');
  const bad=motor.map(t=>t.slice());bad[4][8]=0;
  check(infer({...q,at:[0,0,2]},selector,bad).reason==='bounds','world');
  const old={command:'walk,to,a,red,circle',situation:{grid_size:4,agent_position:{column:'0',row:'0'},
    agent_direction:0,placed_objects:{z:{position:{column:'1',row:'0'},object:{shape:'circle',color:'red',size:'1'}}}}};
  function denied(){throw Error('forbidden target read')}
  for(const key of ['target_commands','meaning','derivation','referred_target','verb_in_command','manner'])
    Object.defineProperty(old,key,{get:denied});
  for(const key of ['target_object','direction_to_target','distance_to_target'])
    Object.defineProperty(old.situation,key,{get:denied});
  Object.defineProperty(old.situation.placed_objects.z,'vector',{get:denied});
  check(infer(project(old)).reason==='done','metadata');
  return {states:values.length,stepDigest:digest(values),hist,controls,vertical,rejections};
}
module.exports={verify};
if(require.main===module)process.stdout.write(JSON.stringify(verify())+'\n');
