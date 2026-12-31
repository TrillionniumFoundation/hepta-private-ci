'use strict';
const {infer:prior,selector,motor,parse,clean,route}=require('./sg_model.cjs');
const {compact}=require('./bp_logic.cjs');
const {read}=require('./sg_motor.cjs');
const {check}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
const methods=['rank','frozen','nearest','reversed','global','direct'];
function infer(obs,s=selector,w=motor,mode='rank'){
  const f=prior(obs,s,w);
  if(f.reason!=='size'||mode==='frozen')return f;
  const q=clean(obs.cmd);
  const attrs=q.match(/\b(?:small|big|large)\b/g);
  if(!attrs||attrs.length!==1)return f;
  const cmd=clean(q.replace(/\b(?:small|big|large)\b/,''));
  const p=parse(cmd),z=prior({...obs,cmd},s,w);
  if(p.reason||z.reason==='scene')return f;
  const emit=reason=>({target:null,actions:[],end:obs.at,reason});
  const api=compact(s);
  const matched=obs.items.filter(o=>{
    const a=p.type===o.type,b=!p.color||p.color===o.color;
    return mode==='direct'?a&&b:!!api.member(read(s,7,3,0)-1,a,b);
  });
  if(!matched.length)return emit('missing');
  let candidates;
  if(mode==='nearest'){
    const metric=o=>Math.abs(o.x-obs.at[0])+Math.abs(o.y-obs.at[1]);
    candidates=matched.sort((a,b)=>metric(a)-metric(b)||a.x-b.x||a.y-b.y).slice(0,1);
  }else{
    const pool=mode==='global'?obs.items:matched;
    const sizes=pool.map(o=>o.size);
    if(!sizes.every(x=>Number.isSafeInteger(x)&&x>0&&x<=4))return emit('encoding');
    if(new Set(sizes).size<2)return emit('no comparison');
    const lowest=(attrs[0]==='small')!==(mode==='reversed');
    if(mode==='direct'){
      const edge=lowest?Math.min(...sizes):Math.max(...sizes);
      candidates=matched.filter(o=>o.size===edge);
    }else{
      const forbidden=lowest?2:0;
      candidates=matched.filter(o=>{
        const undominated=sizes.every(size=>read(w,5,o.size-1,size-1)!==forbidden);
        return !!api.member(read(s,7,3,3)-1,undominated,false);
      });
    }
  }
  if(candidates.length!==1)return emit(candidates.length?'ambiguous':'empty rank');
  const {x,y}=candidates[0];
  return route(obs.at,[x,y],w,mode==='direct'?'direct':'transfer');
}
function predict(q){
  const items=q.map(obs=>{
    const out=methods.map(m=>infer(obs,selector,motor,m));
    check(JSON.stringify(out[0])===JSON.stringify(out[5]),'direct');
    return {size:parse(obs.cmd).size,out};
  });
  return {input:digest(q),methods,items};
}
module.exports={infer,methods,predict};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(predict(JSON.parse(fs.readFileSync(process.argv[2],'utf8'))))+'\n');
}
