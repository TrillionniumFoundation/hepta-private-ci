'use strict';
// Post hoc candidate reachability. No optimal programs or answers leave the scorer.
const {rebuild}=require('./gsm_ceiling.cjs');
const {check}=require('./gsm_front.cjs');
const {flat}=require('./gsm_strip.cjs');
const C=2147483647;
function combine([a,b],[c,d],op){
  if(op<=1){
    if(a*d>C||b*c>C)return null;
    return [a*d+(op===0?1:-1)*b*c,b*d];
  }
  if(op===2)return [a*c,b*d];
  return [a*d,b*c];
}
function keep(t){return t&&t[0]>=0&&t[0]<=C&&t[1]>0&&t[1]<=C}
function catalog(operands){
  const n=operands.length,full=(1<<n)-1;
  check(n>=2&&n<=5,'arity');
  const dp=Array.from({length:1<<n},()=>new Map());
  const stats={attempts:0,values:0,peak:0};
  function insert(mask,x,flags){
    const key=x[0]+'/'+x[1],prev=dp[mask].get(key);
    if(prev)prev[1]|=flags;
    else{dp[mask].set(key,[x,flags]);stats.values++}
  }
  for(let i=0;i<n;i++)insert(1<<i,operands[i],7);
  for(let m=1;m<=full;m++){
    for(let u=(m-1)&m;u;u=(u-1)&m){
      const v=m^u;
      // Flag 1 = left fold in original order. 2 = any bracketing in order.
      // Flag 4 = arbitrary operand permutation. No insertion, reuse or dropping.
      const mask=u<(v&-v)?(v===(v&-v)?7:6):4;
      for(const [x,a] of dp[u].values())for(const [y,b] of dp[v].values()){
        stats.attempts+=4;
        for(let op=0;op<4;op++){
          const t=combine(x,y,op);
          if(keep(t))insert(m,t,a&b&mask);
        }
      }
    }
    stats.peak=Math.max(stats.peak,dp[m].size);
  }
  const sets=[new Set(),new Set(),new Set()];
  for(const [[p,q],f] of dp[full].values())if(p>0&&p%q===0){
    for(let i=0;i<3;i++)if(f&(1<<i))sets[i].add(p/q);
  }
  return {sets,stats};
}
function exhaustive(xs){
  const sets=[new Set(),new Set(),new Set()];
  function* seq(arr){
    if(!arr.length){yield [];return}
    for(const i of arr)for(const p of seq(arr.filter(j=>j!==i)))yield [i,...p];
  }
  function* tree(order){
    if(order.length===1){yield [xs[order[0]],true];return}
    for(let cut=1;cut<order.length;cut++){
      for(const [l,fold] of tree(order.slice(0,cut)))for(const [r] of tree(order.slice(cut))){
        for(let op=0;op<4;op++){
          const t=combine(l,r,op);
          if(keep(t))yield [t,fold&&cut===order.length-1];
        }
      }
    }
  }
  for(const order of seq(xs.map((_,i)=>i))){
    const natural=order.every((k,i)=>k===i);
    for(const [[p,q],fold] of tree(order))if(p&&p%q===0){
      sets[2].add(p/q);
      if(natural)sets[1].add(p/q);
      if(natural&&fold)sets[0].add(p/q);
    }
  }
  return sets;
}
function test(){
  const probes=[[[2,1],[6,1]],[[3,1],[4,1],[0,1]],[[1,2],[3,1],[4,1],[5,1]],
    [[100000000,3],[0,1],[4001,1],[5,12]],[[1,1],[2,1],[3,1],[4,1],[5,1]]];
  for(const xs of probes){
    const {sets}=catalog(xs);
    exhaustive(xs).forEach((z,i)=>check(z.size===sets[i].size&&[...z].every(v=>sets[i].has(v)),'subset recurrence'));
  }
  return probes.length;
}
function analyze(rows){
  const work={attempts:0,values:0,peak:0};
  const panels=['old','fold','span','permute','oldFold','oldSpan','oldPermute'];
  const blank=()=>({reachable:0,singleton:0,singletonRight:0,nonempty:0,distinct:0,max:0,atMost16:0});
  const out=Object.fromEntries(panels.map(k=>[k,{en:blank(),zh:blank(),both:0,bothSingletonRight:0}]));
  for(const pair of rows){
    // Enumerate without targets. Keep exact unreduced pairs until the root.
    const sets=pair.map(({x})=>{
      if(!x)return panels.map(()=>new Set());
      const {sets:more,stats}=catalog(x.ops);
      work.attempts+=stats.attempts;work.values+=stats.values;work.peak=Math.max(work.peak,stats.peak);
      const old=new Set(x.values.filter(v=>v!==null));
      return [old,...more,...more.map(set=>new Set([...old,...set]))];
    });
    for(const [i,k] of panels.entries()){
      let yes=true,one=true;
      for(const [j,l] of ['en','zh'].entries()){
        const s=sets[j][i],hits=s.has(pair[j].y),x=out[k][l];
        x.reachable+=hits;x.singleton+=s.size===1;x.singletonRight+=hits&&s.size===1;
        x.nonempty+=s.size>0;x.distinct+=s.size;x.max=Math.max(x.max,s.size);
        x.atMost16+=s.size>0&&s.size<=16;
        yes&&=hits;one&&=s.size===1;
      }
      out[k].both+=yes;out[k].bothSingletonRight+=yes&&one;
    }
  }
  for(const group of [['fold','span','permute'],['old','oldFold','oldSpan','oldPermute']]){
    for(let j=1;j<group.length;j++){
      const u=out[group[j-1]],v=out[group[j]];
      check(v.both>=u.both&&v.en.reachable>=u.en.reachable&&v.zh.reachable>=u.zh.reachable,'monotonicity');
    }
  }
  check(out.old.both===30&&out.old.en.reachable===53&&out.old.zh.reachable===33,'baseline');
  return {N:rows.length,exhaustiveProbes:test(),out,work};
}
module.exports={analyze,catalog,test};
if(require.main===module){
  const [en,zh]=process.argv.slice(2).map(f=>require('node:fs').readFileSync(f,'utf8'));
  process.stdout.write(flat(analyze(rebuild({en,zh}))));
}
