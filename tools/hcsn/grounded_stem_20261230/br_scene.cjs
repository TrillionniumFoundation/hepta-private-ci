'use strict';
// Post-pilot correction. Raw effects remain in the original bc_* reports.
const {parse,number,noun,words,colors,shade,clean}=require('./bc_parse.cjs');
const {weights:packed}=require('./bp_weights.json');
const {compact}=require('./bp_logic.cjs');
const {check}=require('./sv_form.cjs');
const {meaning}=require('./qs_verify.cjs');
const defaults=[4,6,6,2];
function code(s){
  return words(s).filter(t=>colors.includes(t)).map(shade);
}
function nameMatch(term,s){
  return (' '+noun(s)+' ').includes(' '+term.name+' ');
}
function qualifier(items,s){
  const c=code(s),anyName=items.some(x=>nameMatch(x,s));
  const generic=words(s).filter(t=>!colors.includes(t)).every(t=>/^(?:a|an|the|all|non|not|neither|nor|or|and|objects?|things?|items?|pieces?|remaining|other)$/.test(t));
  if(!anyName&&!generic)return items.map(()=>false);
  return items.map(x=>(c.length===0||c.includes(x.color))&&(!anyName||nameMatch(x,s)));
}
function multiplicities(raw,items){
  const stream=words(clean(raw).split('?')[0]),out=[];
  let k=0;
  for(const t of items){
    while(k<stream.length&&shade(stream[k])!==t.color)k++;
    if(k>=stream.length)return items.map(()=>1);
    out.push(number(stream[k-1]||'')??1);k++;
  }
  return out;
}
function build(raw,frozen){
  const z=parse(raw);if(!z||z.kind!=='scene')return null;
  const {q,items:o,options}=z,qty=multiplicities(raw,o);
  let r=-1,a=[],b=[];
  if(options.length===2&&options.every(x=>['yes','no'].includes(x.value))){
    const c=code(q);if(c.length!==1)return null;
    r=0;a=o.map(x=>nameMatch(x,q));b=o.map(x=>c.includes(x.color)!==/\bnot\b/.test(q));
  }else if(/\bhow many\b/.test(q)){
    const remove=q.match(/\b(?:remove|take away|discard|removing)\s+(?:all\s+)?(.+?)(?:\s+from\b|,|\.|\bhow many\b)/);
    const position=q.match(/\b(left|right)\s+of\s+(.+?)(?:[?.]|$)/);
    const nounPhrase=q.split('how many').at(-1).split(/\b(?:do|are|remain|will|would|were|can|to)\b/)[0];
    let select=qualifier(o,nounPhrase);
    if(/\b(?:non|not)\b/.test(nounPhrase))select=select.map(v=>!v);
    const neither=q.match(/\bneither\b(.+?)\bnor\b(.+?)(?:[?.]|$)/);
    if(neither){
      r=1;a=select;b=qualifier(o,neither[1]+' '+neither[2]);
    }else if(remove){
      r=1;a=select;b=qualifier(o,remove[1]);
    }else if(position){
      const h=qualifier(o,position[2]);
      if(h.filter(Boolean).length!==1)return null;
      r=2;a=o.map((_,j)=>position[1]==='right'?j>h.indexOf(true):j<h.indexOf(true));
      b=select.map(x=>!x);
    }
  }else if(/\b(?:right|left)\s*most\b/.test(q)){
    r=3;
    const last=/\bright\s*most\b/.test(q);
    a=o.map((_,i)=>i===(last?o.length-1:0));b=o.map(()=>false);
  }
  if(r<0)return null;
  const groups=[0,0,0,0];
  for(let i=0;i<o.length;i++)groups[2*Number(a[i])+Number(b[i])]+=qty[i];
  const optionsFor=t=>options.find(v=>typeof t==='number'?v.num===t:v.value===t)?.key??frozen;
  function render(mask){
    const n=groups.reduce((s,x,j)=>s+x*mask[j],0);
    let out;
    if(r===0)out=optionsFor(n>0?'yes':'no');
    else if(r===3){
      const slot=o.findIndex((_,i)=>mask[2*Number(a[i])+Number(b[i])]);
      out=slot<0?frozen:optionsFor(o[slot].color);
    }else out=optionsFor(n);
    return out;
  }
  const answers=[frozen,...Array.from({length:12},(_,k)=>render(meaning(k)))];
  return {r,groups,answers,render};
}
function deploy(x,weights=packed){
  const selector=weights[7][weights[x.r][weights[3][0]]];
  check(selector<=12,'reserved code');
  if(!selector)return x.answers[0];
  const api=compact(weights);
  const bits=[0,1,2,3].map(j=>api.member(selector-1,j>>1,j%2));
  const ans=x.render(bits);
  check(ans===x.answers[selector],'member');
  return ans;
}
module.exports={build,deploy,defaults,packed};
