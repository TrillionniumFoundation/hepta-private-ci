'use strict';
const {taxonomy,order}=require('./bc_weights.json');
const {weights:sets}=require('./qs_membership.json');
const {check,good}=require('./sv_form.cjs');
const {meaning}=require('./qs_verify.cjs');
const {parse,noun,number,words,shade,colors}=require('./bc_parse.cjs');
const {digest}=require('./gsm_edit.cjs');
check([taxonomy,order,sets].every(good),'banks');
const methods=['naive','typed','strict','direct','noClass','noColor','noOrder','noQuery'];
const indices=n=>Array.from({length:n},(_,i)=>i);
function engine(direct=false){
  const trace=[];
  const read=(w,r,s)=>{
    const j=w[s%4][w[s>>2][0]];
    check(j===s,'column');return w[r][j];
  };
  return {
    trace,
    category(c,k){
      const t=Number(k===0||k===c||(k===1&&(c===2||c===15))||(k===10&&(c===3||c===4)));
      if(direct)return t;
      const z=(read(taxonomy,4+(k>>2),c)>>(k%4))&1;
      trace.push([0,c,k,z]);return z;
    },
    step(i,d){
      check(i>=0&&i<=15&&[-2,-1,1,2].includes(d),'step');
      if(direct)return i===15||i+d<0||i+d>=15?15:i+d;
      const r=4+[-1,1,-2,2].indexOf(d),z=read(order,r,i);
      trace.push([1,i,r,z]);return z;
    },
    member(k,a,b){
      const j=Number(a)*2+Number(b);
      if(direct)return meaning(k)[j];
      const z=read(sets,4+(k>>2),4*(k%4)+j);
      trace.push([2,k,j,z]);return z;
    }
  };
}
function count(o,e,mode){
  const fallback=o.items.reduce((s,x)=>s+x.qty,0);
  if(mode==='noQuery'||mode==='naive')return String(fallback);
  let n=0,hit=false,miss=false;
  for(const x of o.items){
    const same=x.name===o.query||x.name.endsWith(' '+o.query);
    let yes=same;
    if(mode!=='noClass'&&o.target>=0){
      yes=!!e.category(x.cls,o.target);
      miss||=x.cls===0&&o.target!==0;
    }
    const z=e.member(1,yes,false);
    hit||=!!z;n+=z*x.qty;
  }
  if(mode==='strict'&&(miss||!hit&&o.target<0))return null;
  return String(!hit&&o.target<0?fallback:n);
}
function option(o,v){
  const z=o.options.filter(a=>typeof v==='number'?a.num===v:a.value===v||noun(a.value)===v);
  return z.length===1?z[0].key:null;
}
const colorWords=s=>words(s).filter(t=>colors.includes(t)).map(shade);
function refs(items,s,mode,group=false){
  const names=' '+noun(s)+' ';
  const set=indices(items.length),named=set.filter(i=>names.includes(' '+items[i].name+' '));
  const shades=mode==='noColor'?[]:colorWords(s);
  const candidates=named.length?named:set;
  if(!named.length&&!shades.length)return group?set:[];
  return candidates.filter(i=>!shades.length||shades.includes(items[i].color));
}
function label(o,i){
  if(i<0||i>=o.items.length)return null;
  const a=o.items[i];return option(o,a.color)??option(o,a.name);
}
const ranks='first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth'.split(' ');
function rank(s){
  for(const t of words(s)){
    const i=ranks.indexOf(t);if(i>=0)return i+1;
  }
  const z=s.match(/\b(\d+)(?:st|nd|rd|th)\b/);return z?Number(z[1]):null;
}
function scene(o,e,mode){
  const {q,items}=o,n=items.length;
  const strict=mode==='strict';
  const numeric=/\bhow many\b/.test(q)||o.options.every(a=>a.num!==null);
  const candidates=refs(items,q,mode);
  const guess=numeric?option(o,n):label(o,candidates[0]??0);
  if(mode==='naive')return guess;
  if(mode==='noQuery')return o.options.every(a=>a.num!==null)?option(o,n):label(o,0);
  const notFound=()=>strict?null:guess;
  const moved=(i,d,m=1)=>{
    if(mode==='noOrder')return i;
    if(!Number.isInteger(m)||m<0||m>=15)return 15;
    while(m){
      const step=Math.min(2,m);
      i=e.step(i,d*step);m-=step;
      if(i>=n)return 15;
    }
    return i;
  };
  const between=q.match(/\bbetween\s+(.+?)\s+and\s+(.+?)(?:[?.]|$)/);
  if(between&&numeric){
    const a=refs(items,between[1],mode),b=refs(items,between[2],mode);
    if(a.length===1&&b.length===1&&a[0]!==b[0]){
      let at=Math.min(a[0],b[0]),k=0;
      if(mode==='noOrder')return guess;
      while(at<Math.max(a[0],b[0])){at=moved(at,1);k++}
      return option(o,k-1)??notFound();
    }
    return notFound();
  }
  const rel=q.match(/\b(left|right)\s+of\s+(.+?)(?:[?.]|$)/);
  if(rel){
    const ref=refs(items,rel[2],mode);
    if(ref.length!==1)return notFound();
    const d=rel[1]==='left'?-1:1;
    if(numeric){
      if(mode==='noOrder')return guess;
      let a=moved(ref[0],d),k=0;
      while(a!==15){k++;a=moved(a,d)}
      return option(o,k)??notFound();
    }
    return label(o,moved(ref[0],d,rank(q)??1))??notFound();
  }
  const remove=q.match(/\b(?:remove|take away|discard|removing)\s+(?:all\s+)?(.+?)(?:\s+from\b|,|\.|\bhow many\b)/);
  if(numeric){
    const excluded=remove?refs(items,remove[1],mode):[];
    const tail=q.split('how many').at(-1).split(/\b(?:are|remain|will|would|do|were)\b/)[0];
    const negative=/\b(?:non|not)\b/.test(tail);
    const selected=refs(items,tail,mode,true);
    if(mode==='noColor'&&colorWords(tail).length)return guess;
    if(remove&&!excluded.length&&strict)return null;
    let k=0;
    for(const j of indices(n))k+=e.member(negative?6:5,selected.includes(j),excluded.includes(j));
    return option(o,k)??notFound();
  }
  const far=q.match(/\b(farthest|furthest|closest|nearest)\b.*?\b(?:from|to)\s+(.+?)(?:[?.]|$)/);
  if(far){
    if(mode==='noOrder')return guess;
    const ref=refs(items,far[2],mode);
    if(ref.length!==1)return notFound();
    const pool=refs(items,q.slice(0,far.index),mode,true);
    const shells=[];
    for(let d=1;d<n;d++){
      const band=[moved(ref[0],-1,d),moved(ref[0],1,d)].filter(i=>pool.includes(i));
      if(band.length)shells.push(band);
    }
    const pick=/^(?:farthest|furthest)$/.test(far[1])?shells.at(-1):shells[0];
    if(!pick?.length||pick.length>1&&items[pick[0]].color!==items[pick[1]].color)return notFound();
    return label(o,pick[0])??notFound();
  }
  const r=rank(q);
  if(r||/\b(?:leftmost|rightmost|last|middle|left end|right end)\b/.test(q)){
    if(mode==='noOrder')return guess;
    const right=/\b(?:from the right|from right|rightmost|right end|last)\b/.test(q);
    const steps=/\bmiddle\b/.test(q)?(n-1)/2:(r??1)-1;
    const pos=moved(right?n-1:0,right?-1:1,steps);
    return label(o,pos)??notFound();
  }
  return candidates.length===1?label(o,candidates[0])??notFound():notFound();
}
function one(s){
  const o=parse(s);
  if(!o)return {kind:null,out:methods.map(()=>null),trace:[]};
  let trace=[];
  const out=methods.map(m=>{
    const e=engine(m==='direct');
    const a=o.kind==='count'?count(o,e,m):scene(o,e,m);
    if(m==='typed')trace=e.trace;
    return a;
  });
  check(out[1]===out[3],'direct equality');
  return {kind:o.kind,out,trace};
}
function predict(q){
  check(Array.isArray(q)&&q.length===500&&q.every(s=>typeof s==='string'&&s.trim()),'questions');
  return {input:digest(q),methods,items:q.map(one)};
}
module.exports={predict,one,methods,engine};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(predict(JSON.parse(fs.readFileSync(process.argv[2],'utf8'))))+'\n');
}
