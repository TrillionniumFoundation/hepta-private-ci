function verify(weights,graph,observed){
  const check=(b,n)=>{if(!b)throw Error(n)};
  const rows=[...weights.matchAll(/^    \[([0-9, ]+)\],$/gm)].map(m=>m[1].split(", ").map(BigInt));
  const net=JSON.parse(graph.split("NET=(")[1].split("\nN=14")[0].replaceAll("(","[").replaceAll(")","]").replace(/^/,"["));
  const S=1n<<30n,H=1n<<20n;
  const abs=x=>x<0n?-x:x;
  const max=(a,b)=>a>b?a:b;
  const total=v=>v.reduce((a,b)=>a+b,0n);
  function equal(r,a,b){
    let [n,d=1n]=r.split("/").map(BigInt);
    check(b>0n && d>0n && n*b===a*d,"rational mismatch");
  }
  check(rows.length===514 && net.length===2,"layout");
  let links=net.flatMap(group=>group.map((r,i)=>{
    check(group.length===7&&r.length===7&&r[i]===0,"shape");
    return total(r.map(x=>abs(BigInt(x))));
  }));
  check(max(...[...links].sort((a,b)=>Number(b-a)).slice(0,2))===20n,"coupling");
  let deriv=[];
  for(let off of [0,257]){
    let a=0n,l=0n;
    for(let j=0;j<257;j++){
      const r=rows[off+j];
      check(r.length===5&&r.every(x=>x>=0n)&&total(r.slice(0,3))<=S-3n&&total(r.slice(3))<=S-3n,"simplex");
      a=max(a,max(r[0]+r[1]+1n,r[3]));
      if(j===0)continue;
      const z=r.map((v,i)=>v-rows[off+j-1][i]);
      // Extremize each affine form over the full box by grouping like signs.
      for(const [bias,terms] of [[z[2],z.slice(0,2)],[z[4],[z[3]]]]){
        let upper=bias+total(terms.filter(x=>x>0n));
        let lower=bias+total(terms.filter(x=>x<0n));
        l=max(l,max(abs(lower),abs(upper)));
      }
    }
    deriv.push([a,l]);
  }
  let covered=0;
  for(let [name,tab] of Object.entries(observed.cases)){
    const raised=name==="edge"?48n:0n;
    let q=0n,noise=0n;
    for(let [c,[a,l]] of deriv.entries()){
      const fact=tab.certificate.slope[c];
      equal(fact.old,a,S);equal(fact.drive,l,H);
      equal(fact.row_limit,(S-a)*32n*H,3n*S*l);
      for(let g of links){
        q=max(q,a+6n*g*l);
        noise=max(noise,4n*H*8n+l*(g+16n+8n*raised));
      }
    }
    check(q<S,"contraction");
    equal(tab.certificate.q,q,S);
    equal(tab.certificate.noise,noise,8n*H);
    equal(tab.certificate.radius,noise*S,8n*H*(S-q));
    check(tab.streams.length===30 && tab.rejections.length===6,"streams");
    for(let t of tab.streams){
      check(t.peak_observed_to_bound_ratio<=1 && t.transitions===1440 && t.coordinate_updates===2880,"trace count");
      covered+=t.transitions;
    }
  }
  check(covered===86400&&observed.graph.parent===observed.graph.restored&&observed.graph.parent!==observed.graph.child,"coverage");
  return {coefficients:2570,rows:514,intervals:512,link_rows:links.length,reported_transitions:covered,
    independently_derived:deriv.map(v=>v.map(Number)),rational_checks:"passed",raw_trajectories_replayed:false};
}
import {readFileSync} from 'node:fs';
const read=p=>readFileSync(p,"utf8");
const r=verify(read('tools/hcsn/typed_renewal_20261229/hcsn_weights.rs'),read('tools/hcsn/renewal_gain_20261229/graph.py'),JSON.parse(read('research/hcsn_renewal_gain_20261229/RESULT.json')));
console.log(JSON.stringify(r,null,2));
