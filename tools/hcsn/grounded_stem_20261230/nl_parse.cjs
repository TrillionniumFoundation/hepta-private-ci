'use strict';
// Mapping from ordinary English to a small scene algebra. No task examples.
const {norm}=require('./gsm_edit.cjs');
const {number}=require('./bc_parse.cjs');
const color=/\b(?:black|blue|yellow)\b/g,shape=/\b(?:circle|square|triangle)\b/g;
const size=/\b(?:small|medium|large)\b/g;
const cue=/\b(?:circle|square|triangle|small|medium|large|black|blue|yellow|object|color|shape|size|empty|item)\b/;
const box=/\b(?:box|tower|stack|container|bin|column)\b/;
const relation=/\b(?:touch|above|below|under|beneath|over|top|middle|bottom|right|left|higher|lower|corner|wall|edge|side|floor|ceiling|between|next to|adjacent|against|base|highest|lowest|directly|resting|on|underneath)\b/;
function clean(raw){
  return norm(raw).replace(/[’']/g,'').replace(/[-_,.:;!?()]/g,' ')
    .replace(/\b(?:isnt|arent|dont|doesnt|hasnt|havent|cant)\b/g,'not')
    .replace(/\bcolou?red?\b/g,'').replace(/\bcolours?\b/g,'color')
    .replace(/\b(?:circular|disc|disk|ball|dot)s?\b/g,'circle')
    .replace(/\b(?:block|cube|rectangular|rectangle)s?\b/g,'square')
    .replace(/\btriangular\b/g,'triangle').replace(/\b(?:tiny|little)\b/g,'small')
    .replace(/\b(?:big|huge)\b/g,'large').replace(/\b(?:mid|middle sized|medium sized)\b/g,'medium')
    .replace(/\b(?:sky blue|light blue|cyan|aqua)\b/g,'blue')
    .replace(/\b(?:gold|golden)\b/g,'yellow').replace(/\b(?:grey|gray)\b/g,'black')
    .replace(/\bboxes\b/g,'box')
    .replace(/\b(circle|square|triangle|color|size|shape|wall|side|edge|tower|stack|container|object|item|bin|column)s\b/g,'$1')
    .replace(/\btouch(?:ing|ed|es)?\b/g,'touch').replace(/\b(?:sitting|stacked|resting) on\b/g,'on')
    .replace(/\b(?:uppermost|topmost)\b/g,'top').replace(/\b(?:bottommost|lowermost)\b/g,'bottom')
    .replace(/\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\b/g,x=>String(number(x)))
    .replace(/\b(?:a pair of|both)\b/g,'2').replace(/\b(?:at least a|at least an)\b/g,'at least 1')
    .replace(/\b(?:a total of|exactly a single|a single)\b/g,x=>x==='a total of'?'':'exactly 1')
    .replace(/\b(?:none of the|none of|does not contain|does not have|not a single|not any|not a)\b/g,'no')
    .replace(/\b(?:1 of the|1 of)\b/g,'any').replace(/\s+/g,' ').trim();
}
function quant(s,def='ge'){
  const m=s.match(/\b(no more than|no less than|not more than|not less than|more than|less than|fewer than|greater than|at least|at most|up to|exactly|only|just|over|under)?\s*\b(\d+)\b/);
  if(m){
    const op=m[1]||'',n=Number(m[2]);
    if(/^(?:at least|no less than|not less than)$/.test(op))return ['ge',n];
    if(/^(?:at most|up to|no more than|not more than)$/.test(op))return ['le',n];
    if(/^(?:more than|over|greater than)$/.test(op))return ['ge',n+1];
    if(/^(?:less than|under|fewer than)$/.test(op))return ['le',n-1];
    return ['eq',n];
  }
  if(/\b(?:no|none|neither|without|empty|zero)\b/.test(s))return ['eq',0];
  if(/\b(?:all|each|every)\b/.test(s))return ['all',0];
  if(/\b(?:single|only)\b/.test(s))return ['eq',1];
  if(/\b(?:multiple|several)\b/.test(s))return ['ge',2];
  return [def,1];
}
function test(n,q,total){
  return q[0]==='eq'?n===q[1]:q[0]==='ge'?n>=q[1]:q[0]==='le'?n<=q[1]:n===total&&total>0;
}
function attrs(s){
  const u=re=>[...new Set(s.match(re)||[])];
  const negative=/\b(?:non|not|neither|except|excluding|besides|other than|without)\s+(?:(?:a|an|the)\s+)?(?:black|blue|yellow)\b/.test(s);
  return {c:u(color),t:u(shape),z:u(size).map(k=>({small:10,medium:20,large:30})[k]),negative};
}
function scope(s){
  const h=s.match(box),all={q:null,body:s};
  if(!h)return all;
  const before=s.slice(0,h.index).trim();
  if(/\bempty$/.test(before))return {q:quant(before.replace(/empty$/,'')),body:'empty'};
  const after=s.slice(h.index+h[0].length).trim();
  if(!cue.test(before)&&!relation.test(before)){
    const q=quant(before);
    if(!after&&q[0]==='ge'&&q[1]===1)return all;
    return {q,body:after.replace(/^(?:(?:that|which|with|having|have|has|contains?|containing|there|is|are)\s+)*/,'')};
  }
  if(/\b(?:at|in|inside|within|of|per|across|throughout|for)\b/.test(before)){
    const pre=before.match(/^(.*)\b(?:in|inside|within|of|per|across|throughout|for)\s+((?:(?:a|an|the|same|any|different|only|each|every|at|all|least|most|exactly|just|\d+)\s*)*)$/);
    if(pre){
      if(/\b(?:wall|side|edge|corner|bottom|top|floor|base|ceiling)\s*$/.test(pre[1]))return all;
      if(!cue.test(pre[1])&&!after)return all;
      const q=quant(pre[2]);
      if(/\bper\b/.test(before))q[0]='all';
      return {q,body:(pre[1]+' '+after).trim()};
    }
  }
  return all;
}
function spatial(s){
  const border=/\b(?:wall|edge|side|floor|ceiling|corner|base)\b/.test(s);
  const touching=/\b(?:touch|against|resting|adjacent)\b/.test(s);
  const neg=/\b(?:not|without|never|no)\s+(?:directly )?(?:touch|next|adjacent|against|on|at|above|below|under|over)\b/.test(s);
  let m=s.match(/\b(on top of|on|directly above|above|higher than|below|lower than|underneath|under|beneath|over|left of|right of|next to|adjacent to|touch)\b\s*(.*)$/);
  if(m&&cue.test(m[2])&&!/\b(?:top|bottom|left|right|side|floor|wall|corner|edge)\s+(?:of )?(?:a |the )?(?:box|tower|stack)\b/.test(m[2])){
    return {kind:'pair',dir:m[1],ref:attrs(m[2]),neg,base:s.slice(0,m.index)};
  }
  if(touching&&!border&&!/\b(?:top|bottom|left|right|box|tower)\b/.test(s)){
    return {kind:'pair',dir:'touch',ref:attrs(''),neg,base:s};
  }
  const direction=[...new Set(s.match(/\b(?:left|right|top|bottom|upper|lower|floor|ceiling|base|corner|middle|highest|lowest)\b/g)||[])];
  if(border||touching&&/\b(?:top|bottom|left|right|box)\b/.test(s)){
    const corner=/\b2 (?:wall|edge|side)\b/.test(s);
    return {kind:'boundary',direction:corner?['corner']:direction,neg,base:corner?s.replace(/\b2 (wall|edge|side)\b/g,'$1'):s};
  }
  if(direction.length){
    const kth=s.match(/\b(first|second|third|fourth|1st|2nd|3rd|4th)\b/)?.[1];
    const rank=['first','second','third','fourth'].indexOf(kth);
    return {kind:'extreme',direction,rank:rank<0?Number(kth?.[0]||1)-1:rank,neg,base:s};
  }
  return {kind:'none',base:s};
}
function clause(s){
  const sp=spatial(s),base=sp.base;
  const only=/\b(?:only|entirely|exclusively|solely|all)\s+(?:[a-z]+\s+)?(?:blue|yellow|black|square|circle|triangle|small|large|medium)\b/.test(base);
  const universal=base.match(/\b(?:each|every|all)\s+(.+?)\s+(?:are|is|have|has)\s+(.+)/);
  const same=base.match(/\b(same|different|distinct|unique)\s+(?:type of )?(color|shape|size)/);
  const qty=quant(base.replace(/\b(?:without|no)\s+(?:touch|adjacent)\b/g,''));
  const pred=attrs(base);
  const subject=universal?attrs(universal[1]):attrs('');
  return {sp,pred,subject,qty,only:only&&!universal&&!/\b\d+\b/.test(base),
          distinct:same?[same[1],same[2]]:null,universal:!!universal};
}
function parse(text){
  const s=clean(text),{q,body}=scope(s);
  const chunks=body.split(/\s+(and|or)\s+/);
  const split=chunks.length===3&&cue.test(chunks[0])&&cue.test(chunks[2])&&
    (!relation.test(chunks[0])||relation.test(chunks[2]))&&!/\b(?:neither|nor|between)\b/.test(body)&&
    (/\b(?:\d+|a|an|another|no|at least)\b/.test(chunks[2])||
     /\b(?:square|circle|triangle)\b/.test(chunks[0])&&/\b(?:square|circle|triangle)\b/.test(chunks[2]));
  const parts=split?[clause(chunks[0]),clause(chunks[2])]:[clause(body)];
  const tag=parts.some(p=>p.sp.kind!=='none')?parts.find(p=>p.sp.kind!=='none').sp.kind:
    parts.some(p=>p.pred.negative||p.qty[0]==='eq'&&p.qty[1]===0)?'exclude':split?'compound':q?'box':'object';
  return {q,parts,join:split?chunks[1]:'',tag};
}
module.exports={parse,clean,attrs,clause,quant,test,scope,spatial};
