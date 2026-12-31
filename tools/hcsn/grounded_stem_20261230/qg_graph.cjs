'use strict';
const {weights,units}=require('./qg_weights.json');
const {parse}=require('./qg_lex.cjs');
const {ratio,pack,check,good}=require('./ap_form.cjs');
const {digest,norm}=require('./gsm_edit.cjs');
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function combine(a,b,sign){
  const m=new Map(a);
  for(const [k,v] of b)m.set(k,(m.get(k)||0)+sign*v);
  return [...m].filter(p=>p[1]!==0).sort(([a],[b])=>a<b?-1:a>b?1:0);
}
function measure(u,d=null){
  const [a,b,c]=units[u],A=[[a,1]];
  if(!d)return {v:[BigInt(b),BigInt(c)],dim:A};
  const [k,h,j]=units[d];
  return {v:ratio(BigInt(b)*BigInt(j),BigInt(c)*BigInt(h)),dim:combine(A,[[k,1]],-1)};
}
function calc(k,[a,b],[c,d]){
  const x=a*d,y=b*c;
  if(k===1)return ratio(x+y,b*d);
  if(k===2)return ratio(x-y,b*d);
  if(k===3)return ratio(a*c,b*d);
  if(k===4)return ratio(x,y);
  if(k===5)return ratio(x>=y?x-y:y-x,b*d);
  throw Error('code');
}
const mass=a=>a.reduce((n,p)=>n+Math.abs(p[1]),0);
function relation(a,b,g){
  if(eq(a,b))return 0;
  const sum=combine(a,b,1);
  if(mass(sum)<mass(a)+mass(b)&&sum.length)return 1;
  if(eq(combine(a,b,-1),g))return 2;
  return 3;
}
function atom(t){
  const {v,dim}=measure(t.unit,t.per);
  return {v:calc(3,t.v.map(BigInt),v),dim};
}
function compile(t,w=weights,resolved=false){
  check(good(w),'weights');
  const e=parse(t,resolved);
  if(e.error)return e;
  const target=measure(...e.goal),steps=[];
  if(!target.dim.length)return {error:'goal'};
  let a=atom(e.terms[0]);
  for(let j=1;j<e.terms.length;j++){
    const term=e.terms[j],b=atom(term),r=relation(a.dim,b.dim,target.dim);
    const col=w[e.intent][w[term.role][0]],k=w[r+4][col];
    if(!k)return {error:r===3?'incompatible':'role'};
    const same=eq(a.dim,b.dim);
    if(k===5&&e.terms.length!==2)return {error:'comparison'};
    if(!((same&&[1,2,5].includes(k))||(r===1&&k===3)||(r===2&&k===4)))return {error:'operation'};
    const v=calc(k,a.v,b.v);
    if(!v||v[0]<0n)return {error:'arithmetic'};
    const dim=k===3?combine(a.dim,b.dim,1):k===4?combine(a.dim,b.dim,-1):a.dim;
    steps.push({operand:j,row:r+4,col,k,dim,value:pack(v)});
    a={v,dim};
  }
  if(!eq(a.dim,target.dim))return {error:'target'};
  const out=pack(calc(4,a.v,target.v));
  if(!out)return {error:'arithmetic'};
  return {input:digest(norm(t)),e,steps,out};
}
function verify(t,g,w=weights,resolved=false){
  check(good(w)&&g.input===digest(norm(t))&&!g.error,'input');
  const e=parse(t,resolved);
  check(!e.error&&eq(e,g.e),'lexical evidence');
  check(e.terms.length-1===g.steps.length,'coverage');
  const goal=measure(...e.goal),atoms=e.terms.map(atom);
  let a=atoms[0];
  for(let i=0;i<g.steps.length;i++){
    const p=g.steps[i],b=atoms[i+1],r=relation(a.dim,b.dim,goal.dim);
    const v=4*e.terms[i+1].role+e.intent;
    check(p.operand===i+1&&p.row===r+4&&p.col===v&&p.k===w[p.row][v],'selection');
    check((r===0&&[1,2,5].includes(p.k))||(r===1&&p.k===3)||(r===2&&p.k===4),'units');
    check(p.k!==5||atoms.length===2,'compare');
    const dim=r===0?a.dim:combine(a.dim,b.dim,r===1?1:-1);
    const z=calc(p.k,a.v,b.v);
    check(z&&z[0]>=0n&&pack(z)===p.value&&eq(dim,p.dim),'node');
    a={v:z,dim};
  }
  check(goal.dim.length&&eq(goal.dim,a.dim)&&!!g.out&&pack(calc(4,a.v,goal.v))===g.out,'output');
  return true;
}
module.exports={weights,compile,verify,measure,combine,relation,atom,calc};
