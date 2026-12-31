'use strict';
const {check}=require('./sv_form.cjs');
function read(raw){
  const tokens=raw.replace(/^\uFEFF/,'').replace(/;[^\r\n]*/g,' ').toLowerCase().match(/\(|\)|[^\s()]+/g)||[];
  let i=0;
  function node(depth){
    check(depth<64&&i<tokens.length,'depth');
    const token=tokens[i++];
    check(token!==')','unexpected close');
    if(token!=='(')return token;
    const v=[];
    while(i<tokens.length&&tokens[i]!==')')v.push(node(depth+1));
    check(tokens[i++]===')','missing close');return v;
  }
  const z=node(0);
  check(i===tokens.length&&z[0]==='define','document');
  return z.slice(1);
}
function one(sections,name){
  const hits=sections.filter(t=>t[0]===name);
  check(hits.length===1,'section '+name);return hits[0].slice(1);
}
function terms(x){
  check(Array.isArray(x),'form');
  return x[0]==='and'?x.slice(1):[x];
}
function project(raw){
  const sections=read(raw),objects=one(sections,':objects'),init=one(sections,':init');
  const [domain]=one(sections,':domain');
  const goal=terms(one(sections,':goal')[0]);
  const start=init.length===1&&init[0]?.[0]==='and'?terms(init[0]):init;
  const valid=x=>typeof x==='string'&&/^[a-z0-9_][a-z0-9_-]*$/.test(x);
  check(valid(domain)&&objects.every(valid)&&new Set(objects).size===objects.length,'objects');
  check([...start,...goal].every(t=>Array.isArray(t)&&t.length&&t.every(valid)),'terms');
  const sort=a=>a.slice().sort((x,y)=>x.join(' ')<y.join(' ')?-1:x.join(' ')>y.join(' ')?1:0);
  return {domain,objects:objects.slice().sort(),init:sort(start),goal:sort(goal)};
}
module.exports={read,terms,one,project};
