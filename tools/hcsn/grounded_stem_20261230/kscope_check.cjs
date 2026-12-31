'use strict';
// Direct sum over both true labels for the final gate, independent of the observation-grid optimizer.
const {gate}=require('./kscope_bound.cjs');
function verify(keys,V,A,M,U,report){
  const ok=x=>{if(!x)throw Error('kscope control')};
  let finite=0,replications=0,valid=0;
  const digits=Array.from({length:10},(_,i)=>i);
  for(const k of [1,3,5,7,9]){
    const domain=[-2,-1,...digits,10];
    for(const x of domain)for(const y of domain)for(const z of domain){
      const old=gate(k,x,y,z,null,'old');
      ok(old===gate(k,x,y,z,(k+12-x)%10,'coded'));replications++;
      for(const w of domain){
        const candidates=digits.filter(d=>x===d&&y===d&&z===(k+10-d)%10&&w===(k+12-d)%10);
        const out=gate(k,x,y,z,w);
        ok(out===(candidates[0]??-1));finite++;
        if(out>=0)valid++;
      }
    }
  }
  ok(valid===50);
  for(const x of [true,null,'2',undefined,NaN,1.5])ok(gate(1,2,2,9,x)<0);
  let panels=0;
  for(const profile of report){
    const {head,name,old}=profile;
    const v=V.arms[head].true_by_pred_then_reject,a=A.audio[name].true_by_pred_then_reject;
    ok(old.self.no_conflict_good==='0'&&Number(old.self.min_ratio[0])>0);
    for(const [src,data] of [['mnist',M],['uci',U]]){
      const b=data.arms[head].true_by_pred_then_reject,n=b.map(r=>r.reduce((x,y)=>x+y,0));
      const tgt=profile.other[src];
      for(const o of [old,...tgt]){
        const [hits,conflicts,G,W,C,L]=o.ratios.map(BigInt);
        ok(hits===187855200n*L&&conflicts===9n*hits);
        let g=0n,w=0n,c=0n;
        for(const k of keys)for(const i of digits)for(const j of digits)for(const x of digits){
          const t=o.mode==='repeat'?i:(12+k-i)%10;
          const z=o.mode==='repeat'?x:((o.mode==='wrong'?14:12)+k-x)%10;
          const h=o.mode==='old'?1n:BigInt(b[t][z])*L/BigInt(n[t]);
          const count=BigInt(v[i][x]*a[j][x]*a[(10+k-j)%10][(10+k-x)%10])*h;
          if(i!==j)c+=count;
          else if(i===x)g+=count;
          else w+=count;
        }
        ok(g===G&&c===C&&w===W);
        if(o.mode==='repeat'||o.mode==='coded'){
          for(const cert of [o.certificate,o.oracle_certificate])ok(BigInt(cert[0])>BigInt(cert[1]));
          ok(c>0n&&w>0n);
        }
        panels++;
      }
    }
  }
  return {finite,valid,replications,panels};
}
module.exports=verify;
if(require.main===module)console.log(JSON.stringify(verify(require('./kcycle_bound.json').keys,
  require('./morph_usps_results.json'),require('./duet_results.json'),
  require('./morph_mnist_results.json'),require('./morph_uci_results.json'),
  require('./kscope_bound.json'))));
