'use strict';
const {weights:head}=require('./qg_focus.json');
const {compile,verify,weights,measure,atom,calc}=require('./qg_graph.cjs');
const {check,pack,good}=require('./ap_form.cjs');
const {clause}=require('./qg_lex.cjs');
const {norm}=require('./gsm_edit.cjs');
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function request(t,e){
  const q=clause(norm(t)),a=e.terms;
  const start=/\b(?:initially|originally|at first|in the beginning|start with|before)\b/.test(q);
  const gain=/\b(?:buy|bought|receive|received|earn|earned|gain|gained|pick|collect|collected|obtain|get)\b/.test(q);
  const loss=/\b(?:sell|sold|give|gave|donate|donated|spend|spent|use|used|lose|lost|eat|ate)\b/.test(q);
  const risk=/\b(?:would|could|if|must|need|needs|still have to|at least|maximum|minimum|short of)\b/.test(q);
  const total=/\b(?:together|total|in all|altogether|combined|both)\b/.test(q);
  const many=new Set(a.map(x=>x.owner).filter(Boolean)).size>1;
  let mode=0,keys=[],bad=risk;
  if(start){
    mode=1;keys=[0];bad||=many||!!e.intent;
  }else if(gain||loss){
    mode=3;bad||=gain===loss||many;
    for(const [j,t] of a.entries())if(t.role===(gain?1:2))keys.push(j);
  }else if(many&&!total&&e.intent!==1){
    mode=2;
    bad||=new Set(a.map(t=>t.owner)).size!==a.length||a.some(t=>!t.owner||t.role>1);
    for(const [j,t] of a.entries())if(e.requested.includes(t.owner))keys.push(j);
  }
  const count=bad?3:Math.min(2,keys.length);
  return {mode,count,slot:count===1?keys[0]:-1};
}
function focus(t){
  const g=compile(t,weights,true);if(g.error)return g;
  const a=request(t,g.e),r=4+g.e.intent,c=head[a.count][head[a.mode][0]],k=head[r][c];
  if(!k)return {error:'scope'};
  let out=g.out;
  if(k!==1){
    const v=atom(g.e.terms[a.slot]),target=measure(...g.e.goal);
    if(!eq(v.dim,target.dim))return {error:'answer-unit'};
    out=pack(calc(4,v.v,target.v));
    if(!out)return {error:'answer-value'};
  }
  return {g,query:{...a,r,c,k},out};
}
function validate(t,z){
  check(good(head)&&!z.error,'scope');
  verify(t,z.g,weights,true);
  const e=z.g.e,v=request(t,e),q=z.query;
  const r=4+e.intent,c=4*v.mode+v.count,k=head[r][c];
  check(k&&eq({...v,r,c,k},q)&&k===v.mode+1,'readout');
  if(k===1)check(z.out===z.g.out,'fold');
  else{
    const a=atom(e.terms[v.slot]),b=measure(...e.goal);
    check(eq(a.dim,b.dim)&&!!z.out&&pack(calc(4,a.v,b.v))===z.out,'port');
  }
  return true;
}
module.exports={focus,validate,head};
