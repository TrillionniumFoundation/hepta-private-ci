'use strict';
// Restricted statement parser. Each count asserts a marginal, not a new stock movement.
const {units}=require('./qg_weights.json');
const {families}=require('./qs_membership.json');
const {norm,digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {solve}=require('./qs_solve.cjs');
const {verify}=require('./qs_verify.cjs');
const attrs=new Set(Object.values(families).flat());
const known=w=>Object.hasOwn(units,w)&&units[w][0].startsWith('count.');
const key=w=>known(w)?units[w][0]:null;
function query(q){
  const who=q.match(/\b(?:does|do) ([a-z]+) (?:have|own|hold)\b/);
  const s=q.replace(/\b(?:does|do) [a-z]+ (?:have|own|hold)\b/,'').replace(/\s+/g,' ').trim();
  const m=s.match(/^how many ((?:[a-z]+ ){0,2}?)([a-z]+)(?: (?:are|that are) (.+))?$/);
  if(!m||!known(m[2]))return null;
  const prep=m[1].trim().split(' ').filter(Boolean);
  const tail=m[3];
  if(prep.length&&tail)return null;
  let a=prep,kind=prep.length===0?'total':prep.length===1?'one':'both';
  if(tail){
    const templates=[
      [/^([a-z]+)$/,'one'],[/^not ([a-z]+)$/,'not'],
      [/^(?:both )?([a-z]+) and ([a-z]+)$/,'both'],
      [/^([a-z]+) or ([a-z]+)(?: or both)?$/,'either'],
      [/^([a-z]+) but not ([a-z]+)$/,'except'],
      [/^neither ([a-z]+) nor ([a-z]+)$/,'neither'],
      [/^either ([a-z]+) or ([a-z]+) but not both$/,'xor']
    ];
    const h=templates.find(([re])=>re.test(tail));if(!h)return null;
    kind=h[1];a=tail.match(h[0]).slice(1);
  }
  if(!a.every(t=>attrs.has(t))||new Set(a).size!==a.length)return null;
  return {who:who?.[1]||null,unit:key(m[2]),kind,a};
}
function parse(t){
  const s=norm(t).replace(/(?<=\d),(?=\d{3}\b)/g,'');
  const pieces=s.split(/\.\s+/);
  if(pieces.length<2||!s.endsWith('?'))return null;
  const q=query(pieces.pop().slice(0,-1).replace(/ in total$/,''));
  if(!q)return null;
  const all=[],people=new Map();
  for(const piece of pieces){
    const m=piece.match(/^([a-z]+) (?:has|have|owns|own|holds|hold) (.+)$/);
    if(!m)return null;
    let person=m[1];
    if(/^(?:she|he|they|it)$/.test(person)){
      if(people.size!==1)return null;
      person=people.keys().next().value;
    }
    if(!people.has(person))people.set(person,people.size+1);
    const owner=people.get(person);
    for(const fact of m[2].split(/(?:,\s*(?:and )?|\s+and )(?=\d)/)){
      const p=fact.replace(/ in total$/,'').match(/^(\d{1,12}) ((?:[a-z]+ ){0,2})([a-z]+)$/);
      if(!p||!known(p[3]))return null;
      const tags=p[2].trim().split(' ').filter(Boolean);
      if(!tags.every(x=>attrs.has(x))||new Set(tags).size!==tags.length)return null;
      all.push({owner,unit:key(p[3]),tags,n:Number(p[1])});
    }
  }
  const owner=q.who?people.get(q.who):people.size===1?1:0;
  if(!owner||all.length>32)return null;
  const facts=all.filter(t=>t.owner===owner&&t.unit===q.unit);
  if(!facts.length)return null;
  const names=[...new Set([...facts.flatMap(x=>x.tags),...q.a])];
  if(names.length>2)return null;
  const y=[null,null,null,null];
  for(const t of facts){
    const slot=t.tags.length===0?0:t.tags.length===2?3:1+names.indexOf(t.tags[0]);
    if(y[slot]!==null)return null;
    y[slot]=t.n;
  }
  const j=Number(names.indexOf(q.a[0])===1);
  const op={total:0,one:1+j,not:7+j,both:3,either:4,except:j?9:5,neither:6,xor:10}[q.kind];
  if(op===undefined)return null;
  return {input:digest(s),owner,unit:q.unit,ignored:all.length-facts.length,names,y,op};
}
function proof(t){
  const e=parse(t);
  if(!e)return {status:'unsupported'};
  const cert=solve(e.y,e.op);
  return {status:cert.status,e,cert,out:cert.status==='unique'?cert.low.v:null};
}
function validate(t,z){
  const e=parse(t);
  check(e&&digest(e)===digest(z.e),'text');
  verify(e.y,e.op,z.cert);
  check(z.status===z.cert.status&&z.out===(z.status==='unique'?z.cert.low.v:null),'decision');
  return true;
}
module.exports={parse,proof,validate};
