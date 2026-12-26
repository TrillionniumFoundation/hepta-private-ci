function independentJointAudit() {
  "use strict";
  const checks = [];
  function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;}
  function Q(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return {n:n/g,d:d/g};}
  const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d);
  const neg=a=>Q(-a.n,a.d);
  const sub=(a,b)=>add(a,neg(b));
  const mul=(a,b)=>Q(a.n*b.n,a.d*b.d);
  const div=(a,b)=>Q(a.n*b.d,a.d*b.n);
  const sum=xs=>xs.reduce(add,Q(0));
  const cmp=(a,b)=>a.n*b.d<b.n*a.d?-1:a.n*b.d>b.n*a.d?1:0;
  const min=xs=>xs.reduce((a,b)=>cmp(a,b)<0?a:b);
  const str=a=>a.n.toString()+"/"+a.d.toString();
  const wire=a=>({numerator:a.n.toString(),denominator:a.d.toString()});
  function equal(id,a,b){const ok=cmp(a,b)===0;checks.push({id,actual:wire(a),expected:wire(b),passed:ok});if(!ok)throw Error(id);}
  function truth(id,value){checks.push({id,passed:!!value});if(!value)throw Error(id);}
  const dot=(p,v)=>sum(p.map((x,i)=>mul(x,v[i])));
  const zero=Q(0),one=Q(1),half=Q(1,2);
  const states=[[0,0],[0,1],[1,0],[1,1]];
  const a=half, a2=mul(a,a), atoms=[a2,a,a,one];
  const C=[half,zero,zero,half], A=[zero,half,half,zero];
  for(const [label,p] of [["C",C],["A",A]]) {
    equal("J1.norm."+label,sum(p),one);
    for(let k=0;k<2;k++)equal("J1.marginal."+label+"."+k,dot(p,states.map(s=>Q(s[k]))),half);
  }
  const MC=dot(C,atoms),MA=dot(A,atoms),gap1=sub(MC,MA);
  equal("J1.MC",MC,Q(5,8));equal("J1.MA",MA,half);equal("J1.gap",gap1,Q(1,8));
  equal("J1.general_polynomial_at_a_half",gap1,div(mul(sub(one,a),sub(one,a)),Q(2)));
  for(const [label,p,M] of [["C",C,MC],["A",A,MA]]) {
    const ql=dot(p,states.map(s=>Q(s[0]))),qr=dot(p,states.map(s=>Q(s[1])));
    const base=add(a2,mul(mul(a,sub(one,a)),add(ql,qr)));
    const p11=div(sub(M,base),mul(sub(one,a),sub(one,a)));
    equal("J1.reconstruct_p11."+label,p11,p[3]);
  }
  const worlds={P:[{O:0,L:0,R:1},{O:1,L:1,R:0}],Q:[{O:0,L:1,R:0},{O:1,L:0,R:1}]};
  const terminalTables={};const selected={};
  for(const [name,rows] of Object.entries(worlds)){
    terminalTables[name]={};
    for(const action of ["L","R"]){
      const dist=[zero,zero,zero,zero];
      for(const row of rows){const index=row[action]===0?0:3;dist[index]=add(dist[index],half);}
      terminalTables[name][action]=dist.map(wire);
      equal("J2."+name+"."+action+".p00",dist[0],half);
      equal("J2."+name+"."+action+".p11",dist[3],half);
      equal("J2."+name+"."+action+".total",sum(dist),one);
    }
    const chosen=rows.map(row=>row.O===1?row.L:row.R);
    const reward=dot([half,half],chosen.map(value=>Q(value)));
    const moment=dot([half,half],chosen.map(b=>b===1?a2:one));
    selected[name]={reward:wire(reward),moment:wire(moment)};
    equal("J2."+name+".reward",reward,name==="P"?one:zero);
    equal("J2."+name+".moment",moment,name==="P"?a2:one);
    truth("J2."+name+".O1_optimum",name==="P"?rows[1].L>rows[1].R:rows[1].R>rows[1].L);
  }
  const phi=y=>div(add(y,mul(y,y)),Q(2));
  const mean=dot([half,half],[zero,one]);
  const early=dot([half,half],[phi(zero),phi(one)]),late=phi(mean);
  equal("J3.phi0",phi(zero),zero);equal("J3.phi1",phi(one),one);
  equal("J3.mean",mean,half);equal("J3.early",early,half);equal("J3.late",late,Q(3,8));
  equal("J3.gap",sub(early,late),Q(1,8));
  equal("J3.derivative_min",div(add(one,mul(Q(2),zero)),Q(2)),half);
  equal("J3.derivative_max",div(add(one,mul(Q(2),one)),Q(2)),Q(3,2));
  const eps=Q(1,512),uniform=Q(1,4),floor=mul(sub(one,eps),uniform);
  const vertices=Array.from({length:4},(_,k)=>Array.from({length:4},(_,i)=>add(floor,i===k?eps:zero)));
  const loss=[one,zero,one,zero];
  const losses=vertices.map(p=>dot(p,loss));
  const worst=losses.reduce((a,b)=>cmp(a,b)>0?a:b);
  const VA=vertices[0],VB=vertices[2];
  const qa=div(VA[0],add(VA[0],VA[1])),qb=div(VB[2],add(VB[2],VB[3]));
  const pasted=[mul(half,qa),mul(half,sub(one,qa)),mul(half,qb),mul(half,sub(one,qb))];
  const pastedLoss=dot(pasted,loss),gap4=sub(pastedLoss,worst);
  equal("J4.first_vertex_heavy",VA[0],Q(515,2048));
  equal("J4.minimum_coordinate",floor,Q(511,2048));
  equal("J4.pasted_norm",sum(pasted),one);
  for(let i=0;i<4;i++)equal("J4.pasted."+i,pasted[i],Q(i%2===0?515:511,2052));
  equal("J4.root_worst",worst,Q(513,1024));
  equal("J4.pasted_loss",pastedLoss,Q(515,1026));
  equal("J4.gap",gap4,Q(511,525312));
  equal("J4.symbolic_root_at_eps",worst,div(add(one,eps),Q(2)));
  equal("J4.symbolic_pasted_at_eps",pastedLoss,div(add(one,mul(Q(3),eps)),mul(Q(2),add(one,eps))));
  equal("J4.symbolic_gap_at_eps",gap4,div(mul(eps,sub(one,eps)),mul(Q(2),add(one,eps))));
  truth("J4.outside_original",cmp(min(pasted),floor)<0);
  const p=[Q(1,4),Q(3,4)],q=[half,half],capital=[Q(-1),Q(3)];
  const actualCapital=dot(p,capital),modelCapital=dot(q,capital),tv=Q(1,4),span=Q(4);
  equal("J10.signed_capital_TV_bound_tight",actualCapital,add(modelCapital,mul(span,tv)));
  const BEGIN=[0n,1n,0n,0n,0n,0n,0n,0n,0n,0n,0n,0n,0n,0n,0n];
  const POINT=[2n,0n,24n,48n,48n,24n,24n,24n,24n,0n,0n,24n,24n,1n,96n];
  const EMIT=[0n,0n,0n,0n,0n,0n,0n,0n,0n,480n,24n,0n,0n,0n,0n];
  const work=BEGIN.map((v,i)=>2n*v+12n*POINT[i]+2n*EMIT[i]);
  const expected=[24n,2n,288n,576n,576n,288n,288n,288n,288n,960n,48n,288n,288n,12n,1152n];
  work.forEach((v,i)=>equal("work.15."+i,Q(v),Q(expected[i])));
  return {
    schema:"hepta.joint-trajectory.independent-rational-audit.v1",
    method:"Independent BigInt rational identities in the orchestration JavaScript runtime; no candidate, host, model or fixture execution.",
    checks,check_count:checks.length,all_passed:checks.every(x=>x.passed),
    examples:{
      J1:{C:C.map(wire),A:A.map(wire),atoms:atoms.map(wire),MC:wire(MC),MA:wire(MA),gap:wire(gap1)},
      J2:{terminalTables,selected},
      J3:{early:wire(early),late:wire(late),gap:wire(sub(early,late)),derivative_interval:[wire(half),wire(Q(3,2))]},
      J4:{vertices:vertices.map(p=>p.map(wire)),vertex_losses:losses.map(wire),pasted:pasted.map(wire),root_worst:wire(worst),pasted_loss:wire(pastedLoss),gap:wire(gap4),coordinate_floor:wire(floor),pasted_minimum:wire(min(pasted))}
    },
    supplementary:{J10:{p:p.map(wire),q:q.map(wire),capital:capital.map(wire),true_mean:wire(actualCapital),model_mean:wire(modelCapital),TV:wire(tv),span:wire(span)},original15_upper:work.map(String)},
    source_scope:"Purely analytic constants; no PEN or UJI observations/data/labels, no exponential or logarithm calls."
  };
}
