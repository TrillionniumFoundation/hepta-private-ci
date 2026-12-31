'use strict';
// Independent diagnostic on frozen class counts. No raw labels in the proposed gate.
const check=(ok,m)=>{if(!ok)throw Error(m)};
const seq=n=>Array.from({length:n},(_,i)=>i);
const sum=x=>x.reduce((a,b)=>a+b,0n);
const gcd=(x,y)=>y?gcd(y,x%y):x;
const ratio=(x,y)=>Number(x)/Number(y);
const digits=seq(10),observed=seq(11);
function table(m){
  check(m.length===10&&m.every(r=>r.length===11&&r.every(v=>Number.isSafeInteger(v)&&v>=0)),'table');
  return m.map(r=>r.map(BigInt));
}
function gate(k,x,y,z,w,mode='coded'){
  check([1,3,5,7,9].includes(k)&&['old','repeat','coded','wrong'].includes(mode),'profile');
  if(![x,y,z].every(d=>Number.isInteger(d)&&d>=0&&d<=9)||x!==y||(y+z)%10!==k)return -1;
  if(mode==='old')return x;
  if(!Number.isInteger(w)||w<0||w>9)return -1;
  if(mode==='repeat')return w===x?x:-1;
  return (w+x)%10===(k+(mode==='coded'?2:4))%10?x:-1;
}
function envelope(items){
  const s=items.slice().sort((a,b)=>{
    const n=a.c*b.m-a.m*b.c;
    return n<0n?-1:n>0n?1:0;
  });
  const {c,m}=s[0],g=gcd(c,m);
  return {
    useful:s.length,no_conflict_good:String(sum(s.filter(b=>!b.c).map(b=>b.m))),
    least_conflict:String(s.reduce((a,b)=>a<b.c?a:b.c,c)),
    min_ratio:[String(c/g),String(m/g)],
    lower(target,scale=1n){
      const goal=target;let occupied=0n;
      for(const b of s){
        const cap=b.m*scale;
        if(target<=cap){
          const floor=occupied*b.m+b.c*target;
          let dual=goal*b.c;
          for(const item of items){
            const gain=b.c*item.m-b.m*item.c;
            if(gain>0n)dual-=gain*scale;
          }
          check(dual===floor,'fractional primal/dual');
          return [floor,b.m];
        }
        target-=cap;occupied+=b.c*scale;
      }
      throw Error('unattainable');
    }
  };
}
function speechOracle(v){
  // Even the full spoken truth, if the only evidence of the visual sender is x.
  const items=[];
  for(const x of observed)for(const j of digits){
    const m=v[j][x]*26n*3600n;
    const c=sum(digits.map(i=>i===j?0n:v[i][x]))*26n*3600n;
    if(m)items.push({m,c});
  }
  return envelope(items);
}
function calc(keys,v,a,w,mode,base){
  const n=w.map(sum);
  const L=mode==='old'?1n:n.reduce((b,x)=>b/gcd(b,x)*x,1n);
  let correct=0n,wrong=0n,unsafe=0n,hits=0n,clashes=0n;
  const items=[];
  for(const k of new Set(keys)){
    const weight=BigInt(keys.filter(x=>x===k).length);
    const voice=observed.flatMap(y=>observed.map(z=>[y,z,digits.map(j=>a[j][y]*a[(10+k-j)%10][z])]));
    const visual=observed.flatMap(x=>(mode==='old'?[0]:observed).map(u=>[x,u,digits.map(i=>{
      const j=mode==='repeat'?i:(12+k-i)%10;
      return mode==='old'?v[i][x]:v[i][x]*w[j][u]*(L/n[j]);
    })]));
    for(const [x,u,p] of visual){
      const all=sum(p);
      if(!all)continue;
      for(const [y,z,q] of voice){
        const total=all*sum(q);
        if(!total)continue;
        let best=0n,same=0n;
        for(const i of digits){
          const h=p[i]*q[i];
          if(h>best)best=h;
          same+=h;
        }
        const c=total-same;
        if(best)for(let i=0n;i<weight;i++)items.push({m:best,c});
        hits+=weight*same;clashes+=weight*c;
        const d=gate(k,x,y,z,u,mode);
        if(d>=0){
          const good=p[d]*q[d];
          correct+=weight*good;
          wrong+=weight*(same-good);
          unsafe+=weight*c;
        }
      }
    }
  }
  check(hits===187855200n*L&&clashes===9n*hits,'source preservation');
  const {lower,...bound}=envelope(items);
  const [num,den]=(base?.lower||lower)(correct,L);
  const out={mode,eligible_rate:ratio(correct+wrong,hits),success_rate:ratio(correct,hits),
    wrong_rate:ratio(wrong,hits),unsafe_rate:ratio(unsafe,clashes),
    old_min_unsafe_at_this_success:ratio(num,den*clashes),
    beats_old_bound:num>den*unsafe,certificate:[String(num),String(den*unsafe)],
    self:bound,ratios:[hits,clashes,correct,wrong,unsafe,L].map(String)};
  const [p,d]=speechOracle(v).lower(correct,L);
  out.oracle_audio_min_unsafe=ratio(p,d*clashes);
  out.beats_oracle_audio=p>d*unsafe;
  out.oracle_certificate=[String(p),String(d*unsafe)];
  if(base){
    out.random_unsafe=base.out.unsafe_rate*out.eligible_rate/base.out.eligible_rate;
    out.min_own_unsafe_at_this_success=(()=>{const [p,d]=lower(correct);return ratio(p,d*clashes)})();
  }
  return {out,lower};
}
function experiment(R,V,A,M,U){
  const keys=R.keys;
  check(keys.length===26&&V.seal===A.image_seal,'binding');
  const result=[];
  for(const [head,name] of [['scan_theta.full','edited'],['static.full','plain_dp_static']]){
    const mat=source=>table(source.arms[head].true_by_pred_then_reject);
    const v=mat(V),a=table(A.audio[name].true_by_pred_then_reject);
    check(a.every(row=>sum(row)===60n),'audio support');
    const old=calc(keys,v,a,mat(M),'old');
    const pin=R.results.find(x=>x.img===head&&x.mode==='coded');
    check(JSON.stringify(old.out.ratios)===JSON.stringify([pin.matched,pin.conflicts,pin.correct,pin.wrong,pin.unsafe,1].map(String)),'old counts');
    check(old.out.self.no_conflict_good==='0','old support');
    const other={};
    for(const [label,w] of [['mnist',mat(M)],['uci',mat(U)]]){
      other[label]=['repeat','coded','wrong'].map(mode=>calc(keys,v,a,w,mode,old).out);
    }
    result.push({head,name,old:old.out,other});
  }
  return result;
}
module.exports={experiment,gate};
if(require.main===module)console.log(JSON.stringify(experiment(require('./kcycle_bound.json'),
  require('./morph_usps_results.json'),require('./duet_results.json'),
  require('./morph_mnist_results.json'),require('./morph_uci_results.json')),null,2));
