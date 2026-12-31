'use strict';
// Lexical evidence is interpreted by the host. Spans refer to the normalized string.
const {units}=require('./qg_weights.json');
const {norm}=require('./gsm_edit.cjs');
const known=k=>Object.hasOwn(units,k);
const gain=/\b(?:add(?:ed|s)?|plus|gains?|gained|gets?|got|receiv(?:e|es|ed)|buy|buys|bought|earn(?:ed|s)?|finds?|found|won|obtains?|acquir(?:e|ed|es)|collect(?:s|ed)?|purchased?|increased? by|deposited?|gather(?:ed|s)?|another|picked|combined?|joins?|joined|grew by|more|and)\b/g;
const loss=/\b(?:subtract(?:s|ed)?|minus|loses?|lost|removed?|removes?|gave|gives?|donates?|donated|sells?|sold|uses?|used|spent|spends?|ate|eats?|lent|wasted?|consume[sd]?|discarded?|dropped?|paid|decreased? by|took|threw|returned|hands? out|handed|reduces? by|reduced by)\b/g;
const partition=/\b(?:split|splits|shared?|divid(?:e|es|ed)|distributed?|equally|evenly|among|between|partitioned?)\b/g;
const stop=/\b(?:twice|half|double[ds]?|triple[ds]?|dozens?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|percent)\b/;
const skip=/^(?:more|extra|new|additional|other|large|small|red|blue|green|yellow|white|black|fresh|remaining|total|full|empty|of|the|his|her|their)$/;
function clause(s){
  const end=s.lastIndexOf('?');
  const parts=(end<0?s:s.slice(0,end)).split(/(?<=[.!?])\s+/);
  return parts.at(-1);
}
function role(before,contrast){
  const candidates=[];
  for(const [r,re] of [[1,gain],[2,loss],[3,partition]])
    for(const o of before.matchAll(re))candidates.push([o.index,r,o[0]]);
  if(!candidates.length)return 0;
  const z=candidates.sort((a,b)=>b[0]-a[0]);
  // Conjunction cannot override a stronger cue in the same clause.
  return z.find(x=>x[2]!=='and')?.[1]??(contrast?0:1);
}
function firstUnit(s){
  const words=[...s.matchAll(/[a-z]+/g)];
  for(let j=0;j<Math.min(words.length,4);j++){
    const w=words[j];
    if(skip.test(w[0]))continue;
    if(known(w[0]))return [w[0],w.index+w[0].length];
    break;
  }
  return null;
}
function denom(s){
  const m=s.match(/^\s*(?:per\b|\/|for each\b|for every\b|an?\b)\s*([a-z]+)\b/);
  return m&&known(m[1])?m[1]:null;
}
function target(q){
  const directed=[...q.matchAll(/\b(?:in|to)\s+([a-z]+)\b/g)].filter(m=>known(m[1])).at(-1);
  if(directed)return [directed[1],denom(q.slice(directed.index+directed[0].length))];
  const start=q.match(/\b(?:how (?:many|much)|what (?:number|amount) of)\b\s*(?:more |fewer |less )?/);
  if(start){
    const tail=q.slice(start.index+start[0].length),u=firstUnit(tail);
    if(u)return [u[0],denom(tail.slice(u[1]))];
  }
  if(/\b(?:total cost|cost in dollars|how much money|total price|total amount paid)\b/.test(q))return ['dollars',null];
  return null;
}
function parse(t,resolved=false){
  const s=norm(t),q=clause(s);
  const hits=[...s.matchAll(/\$?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?/g)];
  const marks=[],obs=[];
  for(const m of hits){
    const end=m.index+m[0].length;
    if(/^\s*decimal\s+places?\b/.test(s.slice(end))){marks.push([m.index,end]);continue}
    obs.push({v:m[0],i:m.index,j:end});
  }
  if(obs.length<2||obs.length>12)return {error:'arity'};
  if(stop.test(s)||/[%]|\d\s*\/\s*\d|[−-]\s*\d|(?:^|\s)\.\d/.test(s))return {error:'numeric-form'};
  const contrast=/\b(?:more|fewer|less) .{0,35}?\bthan\b|\bdifference\b/.test(q);
  const terms=[],owners=new Map();
  let actor=0;
  for(const [i,o] of obs.entries()){
    const before=s.slice(obs[i-1]?.j||0,o.i).split(/[.?!;]/).at(-1);
    const after=s.slice(o.j,obs[i+1]?.i).split(/[.?!;,]/)[0];
    const money=o.v.startsWith('$');
    const u=money?['dollars',0]:firstUnit(after);
    if(!u)return {error:'unit'};
    let d=denom(after.slice(u[1]));
    const each=before.match(/\b(?:each|every)\s+([a-z]+)\b/);
    if(each&&known(each[1])&&!d)d=each[1];
    if(d&&units[d][0]===units[u[0]][0])return {error:'degenerate-rate'};
    const [a,b='']=o.v.replace(/[$,]/g,'').split('.');
    if(a.length+b.length>20)return {error:'numeric-form'};
    const name=before.match(/\b([a-z]+)\s+(?:has|had|owns|owned|holds|possesses)\b/)?.[1];
    if(name&&!/^(?:he|she|it|you|they|we|i|each|every)$/.test(name)){
      if(!owners.has(name))owners.set(name,owners.size+1);
      actor=owners.get(name);
    }
    terms.push({owner:actor,span:[o.i,o.j],v:[BigInt(a+b).toString(),(10n**BigInt(b.length)).toString()],
      unit:u[0],per:d,role:i?role(before,contrast):0});
  }
  if(!resolved&&owners.size>1&&!contrast&&!/\b(?:together|total|in all|altogether|combined|both)\b/.test(q))return {error:'ownership'};
  if(owners.size>1&&!contrast){
    for(let i=1;i<terms.length;i++)if(!terms[i].role&&terms[i].owner!==terms[i-1].owner)terms[i].role=1;
  }
  const goal=target(q);
  if(!goal)return {error:'goal'};
  const intent=goal[1]?2:contrast?1:
    /\b(?:left|remaining|remain|now|rest)\b/.test(q)?3:0;
  const evidence={terms,goal,intent,marks};
  if(resolved){
    const words=q.match(/[a-z]+/g)||[];
    evidence.requested=[...owners].filter(([name])=>words.includes(name)).map(x=>x[1]);
  }
  return evidence;
}
module.exports={parse,clause};
