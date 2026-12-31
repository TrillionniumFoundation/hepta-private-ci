'use strict';
const {parse,test}=require('./nl_parse.cjs');
const {target,lex}=require('./br_fit.json');
const {weights:init}=require('./bp_weights.json');
const {compact}=require('./bp_logic.cjs');
const {check}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
const methods=['prior','lex','direct','zero','count','noColor','noGeometry','noExist','noExclude','noSide','noExtreme','true','false'];
const modes=methods.slice(7,11);
const perms=[[0,1,2],[0,2,1],[1,0,2],[1,2,0],[2,0,1],[2,1,0]];
function make(mode){
  const w=(mode==='lex'?lex:mode==='zero'?init:target).map(t=>t.slice());
  if(modes.includes(mode))w[7][12+modes.indexOf(mode)]=0;
  const api=compact(w);
  const codes=[0,1,2,3].map(r=>w[7][w[r][w[3][0]]]);
  return (r,a,b,u)=>{
    const j=2*Number(a)+Number(b),k=codes[r];
    if(mode==='direct')return r===0?a&&b:r===3?a:a&&!b;
    const out=k?!!api.member(k-1,a,b):r===3||a;
    if(u){u[j+4*r]++;u[16+r]+=Number(out)}
    return out;
  };
}
const engines=Object.fromEntries(methods.map(m=>[m,make(m)]));
function domain(q){
  check(typeof q.text==='string'&&q.text.trim()&&q.boxes.length===3,'shape');
  return q.boxes.map(g=>{
    check(Array.isArray(g)&&g.length<=8,'box');
    return g.map(([x,y,t,c,z])=>{
      check([x,y,z].every(Number.isFinite)&&x>=0&&y>=0&&z>0&&x+z<=101&&y+z<=101,'geometry');
      check(typeof c==='string'&&typeof t==='string','attributes');
      const lower=c.trim().toLowerCase();
      return {x,y,t:t.trim().toLowerCase(),c:/^#(?:0099ff|0000ff|00aaff|00f)$/.test(lower)?'blue':
        /^#(?:ffff00|ff0)$/.test(lower)?'yellow':/^#(?:000000|000)$/.test(lower)?'black':lower,z};
    });
  });
}
function touch(a,b){
  function gap(x,w,y,v){return Math.max(x-y-v,y-x-w,0)}
  if(a.t==='circle'&&b.t==='circle'){
    return Math.hypot(2*a.x+a.z-2*b.x-b.z,2*a.y+a.z-2*b.y-b.z)<=a.z+b.z+2;
  }
  if(a.t==='circle'||b.t==='circle'){
    if(b.t==='circle')[a,b]=[b,a];
    return Math.hypot(gap(a.x+a.z/2,0,b.x,b.z),gap(a.y+a.z/2,0,b.y,b.z))<=a.z/2+1;
  }
  return gap(a.x,a.z,b.x,b.z)<=1&&gap(a.y,a.z,b.y,b.z)<=1;
}
function edge(o,d){
  const l=o.x<=1,r=o.x+o.z>=99,t=o.y<=1,b=o.y+o.z>=99;
  return d.length?d.some(k=>k==='left'?l:k==='right'?r:k==='corner'?(l||r)&&(t||b):
    ['top','upper','highest','ceiling'].includes(k)?t:b):l||r||t||b;
}
function rank(o,g,d,r){
  const vertical=!d.includes('left')&&!d.includes('right');
  const sign=d.some(k=>['bottom','lowest','right','lower','floor','base'].includes(k))?-1:1;
  const pos=t=>sign*2*(vertical?t.y:t.x)+sign*t.z;
  const values=[...new Set(g.map(pos))].sort((a,b)=>a-b);
  return pos(o)===values[d.includes('middle')?(values.length-1)/2:r];
}
function relation(a,b,d){
  const higher=a.y+a.z<=b.y+1,lower=b.y+b.z<=a.y+1;
  if(['on','on top of','directly above'].includes(d))return touch(a,b)&&higher;
  if(['above','higher than','over'].includes(d))return higher;
  if(['below','under','lower than','underneath','beneath'].includes(d))return lower;
  if(d==='left of')return a.x+a.z<=b.x+1;
  if(d==='right of')return b.x+b.z<=a.x+1;
  return touch(a,b);
}
function run(z,boxes,mode,u){
  if(mode==='true'||mode==='false')return mode==='true';
  const gate=(r,a,b)=>engines[mode](r,a,b,u);
  const attr=(p,o)=>{
    const a=(!p.t.length||p.t.includes(o.t))&&(!p.z.length||p.z.includes(o.z));
    const b=mode==='noColor'||!p.c.length||p.c.includes(o.c);
    if(mode==='count')return a&&b;
    return p.negative&&mode!=='noColor'?gate(1,a,b):gate(0,a,b);
  };
  function solve(p,groups){
    const sp=p.sp,hits=[];
    let total=0;
    for(const g of groups)for(const o of g){
      if(p.universal&&!attr(p.subject,o))continue;
      total++;
      const a=attr(p.pred,o);
      let ok=a;
      if(!['noGeometry','count'].includes(mode)&&sp.kind!=='none'){
        if(sp.kind==='extreme'){
          const loc=rank(o,g,sp.direction,sp.rank)!==sp.neg;
          ok=gate(3,loc,false)&&a;
        }else{
          const loc=sp.kind==='pair'?
            g.some(t=>o!==t&&attr(sp.ref,t)&&relation(o,t,sp.dir)):edge(o,sp.direction);
          ok=gate(2,loc!==sp.neg,!a);
        }
      }
      if(ok)hits.push(o);
    }
    if(p.distinct&&mode!=='count'){
      const [style,key]=p.distinct;
      const vals=hits.map(o=>o[{color:'c',size:'z',shape:'t'}[key]]);
      const n=new Set(vals).size;
      if(style==='same')return n===1&&test(hits.length,p.qty,total);
      return p.qty[0]==='all'?n===hits.length&&hits.length>0:test(n,p.qty,total);
    }
    if(p.only&&mode!=='count')return hits.length>0&&hits.length===total;
    return test(hits.length,p.qty,total);
  }
  function evaluate(groups){
    const v=z.parts.map(p=>solve(p,groups));
    return z.join==='or'?v.some(Boolean):v.every(Boolean);
  }
  return z.q?test(boxes.filter(g=>evaluate([g])).length,z.q,boxes.length):evaluate(boxes);
}
function one(q){
  const z=parse(q.text),boxes=domain(q),u=Array(20).fill(0);
  const out=methods.map(m=>Number(run(z,boxes,m,m==='prior'?u:null)));
  check(out[0]===out[2],'direct');
  const invariant=perms.every(p=>Number(run(z,p.map(j=>boxes[j]),'prior'))===out[0]);
  return {tag:z.tag,out,u,invariant};
}
function predict(q){
  check(Array.isArray(q)&&q.length>0,'empty');
  return {input:digest(q),methods,items:q.map(one)};
}
module.exports={one,predict,domain,methods,run,make};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(predict(JSON.parse(fs.readFileSync(process.argv[2],'utf8'))))+'\n');
}
