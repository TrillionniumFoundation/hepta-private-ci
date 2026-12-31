'use strict';
// Two new predicates use the previously unreachable B=1 half of the extreme role.
const {parse,clean,quant,test}=require('./nl_parse.cjs');
const {domain,run,make}=require('./nl_model.cjs');
const {compact,battery}=require('./bp_logic.cjs');
const {pack}=require('./br_edit.cjs');
const {lex,target,report,legacyDigest}=require('./br_fit.json');
const {digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const range=n=>Array.from({length:n},(_,i)=>i);
const candidates=report[0].options.flatMap(a=>report[3].options.map(b=>pack([a,6,6,b])));
const address=w=>[w[7][12],w[7][15]];
function decode(w){
  const op=compact(w);
  const roles=range(4).map(r=>w[7][w[r][w[3][0]]]);
  check(digest(battery(op))===legacyDigest&&digest(pack(roles))===digest(w),'legacy');
  check(digest(report.map(t=>t.options))===digest([[3,4],[6],[6],[2,5,6,11]]),'prior choices');
  check(roles.every((k,j)=>report[j].options.includes(k)),'old support');
  const at=(r,a,b)=>!!op.member(roles[r]-1,a,b);
  const mode=at(0,false,true)?'lex':'prior';
  const ref=make(mode);
  for(let r=0;r<4;r++)for(const a of [false,true])for(const b of [false,true]){
    if(r===3&&b)continue;
    check(at(r,a,b)===ref(r,a,b),'historical behavior');
  }
  return {roles,mode,separate:at(3,false,true),uniform:!at(3,true,true)};
}
const cue=/\b(?:triangle|circle|square|object|item|shape|black|yellow|blue|small|medium|large|color|top|bottom|middle|left|right|touch|corner|wall|edge)\b/;
function compile(q){
  const z=parse(q.text),boxes=domain(q);
  const raw=clean(q.text),loc=[...raw.matchAll(/\b(?:tower|stack|column|box|container|bin)\b/g)];
  const base={z,boxes,kind:0};
  if(loc.length!==1)return base;
  const m=loc[0],head=raw.slice(0,m.index).trim(),tail=raw.slice(m.index+m[0].length).trim();
  const shade=head.match(/\b(blue|yellow|black)$/);
  const intro=shade?head.slice(0,shade.index):head;
  if(shade&&!cue.test(intro)){
    return {...base,kind:2,q:quant(intro),all:parse('all '+shade[1]+' objects'),
            parts:cue.test(tail)?[parse(tail)]:[]};
  }
  const count=tail.match(/^(?:(?:has|have|there|is|are|that|which|with|of|contains?|containing|formed|made|up|out|holding|includes?|including)\s+)*((?:(?:no more than|at least|at most|more than|less than|exactly|only|just)\s+)?\d+\s+(?:square|shape|object|item))\b(.*)$/);
  if(!count)return base;
  const external=cue.test(head);
  const rest=count[2].replace(/^\s*(?:(?:and|with|where|that|which|having|has|have|of|there|is|are)\s+)*/,'').trim();
  const parts=[];
  if(external)parts.push(parse(head));
  if(cue.test(rest))parts.push(parse(rest));
  if(!parts.length)return base;
  return {...base,kind:1,q:external?['ge',1]:quant(head),all:parse(count[1]),parts};
}
function answer(x,c){
  const {boxes,z,kind}=x;
  if(!kind||!(kind===1?c.separate:c.uniform))return Number(run(z,boxes,c.mode));
  const count=boxes.filter(g=>run(x.all,[g],c.mode)&&x.parts.every(t=>run(t,[g],c.mode))).length;
  return Number(test(count,x.q,boxes.length));
}
const choices=candidates.map(decode);
check(digest(candidates[0])===digest(lex)&&digest(candidates[4])===digest(target),'order');
function alternatives(q){
  const x=compile(q),v=choices.map(c=>answer(x,c));
  check(v[7]===answer(x,{mode:'direct',separate:true,uniform:true}),'hand');
  return {v,kind:x.kind};
}
module.exports={address,candidates,decode,compile,answer,choices,alternatives};
