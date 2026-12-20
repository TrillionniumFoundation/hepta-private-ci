"use strict";

function verifySavedPromiseIdentities(raw) {
  const checks=[]; let ops=0;
  const must=(p,s)=>{if(!p)throw Error(s);};
  const abs=n=>n<0n?-n:n;
  const gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;}return a;};
  const F=(n,d=1n)=>{ops++;n=BigInt(n);d=BigInt(d);must(d!==0n,"denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);n/=g;d/=g;must(abs(n).toString(2).length<=1024&&d.toString(2).length<=1024,"bit bound");return [n,d];};
  const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
  const sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
  const mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]);
  const ge=(a,b)=>a[0]*b[1]>=b[0]*a[1];
  const same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
  const out=a=>a.map(String), pair=a=>F(a[0],a[1]);
  const sum=a=>a.reduce(add,F(0)), E=(p,x)=>sum(p.map((w,i)=>mul(w,x[i])));
  const R=(p,x)=>{const m=E(p,x);return sub(m,mul(F(1,4),sub(E(p,x.map(v=>mul(v,v))),mul(m,m))));};
  const ck=(id,p,detail={})=>checks.push({id,passed:!!p,...detail});
  const eq=(id,a,b)=>ck(id,same(a,b),{actual:out(a),expected:out(b)});
  const half=[F(1,2),F(1,2)], bern=[F(0),F(1)];
  const early=E(half,bern.map(x=>R([F(1)],[x]))), late=R(half,bern);
  eq("early",early,F(1,2));eq("late",late,F(7,16));eq("gap",sub(early,late),F(1,16));
  const fixtures=[
    [[[1,2],[1,2]],[[0,1],[1,1]],[[1,4],[1,1]]],
    [[[1,3],[2,3]],[[1,5],[2,5]],[[2,5],[4,5]]],
    [[[1,4],[1,2],[1,4]],[[0,1],[1,2],[3,4]],[[1,4],[3,4],[1,1]]],
    [[[0,1],[1,1]],[[0,1],[0,1]],[[1,1],[0,1]]],
    [[[1,2],[1,2]],[[1,2],[1,2]],[[1,2],[1,2]]],
    [[[1,7],[2,7],[4,7]],[[0,1],[0,1],[0,1]],[[1,1],[1,1],[1,1]]]
  ];
  fixtures.forEach((v,k)=>{
    const [p,x,y]=v.map(a=>a.map(pair)),ex=E(p,x),ey=E(p,y),d=y.map((z,i)=>sub(z,x[i]));
    eq("mono_"+k+"_mass",sum(p),F(1));
    ck("mono_"+k+"_domain",x.every((z,i)=>ge(z,F(0))&&ge(y[i],z)&&ge(F(1),y[i])));
    const rhs=E(p,d.map((z,i)=>mul(z,add(sub(F(1),mul(F(1,4),add(x[i],y[i]))),mul(F(1,4),add(ex,ey))))));
    const diff=sub(R(p,y),R(p,x));
    eq("mono_"+k+"_identity",diff,rhs);
    ck("mono_"+k+"_halfmean",ge(diff,mul(F(1,2),E(p,d))));
    ck("mono_"+k+"_unit_range",ge(R(p,y),F(0))&&ge(F(1),R(p,y)));
  });
  eq("coarse_floor",E(half,bern),F(1,2));
  ck("fine_zero_atom_rejects_half",!ge(F(0),F(1,2)));
  eq("hidden_conditional_mean",E(half,bern),F(1,2));
  ck("hidden_pointwise_zero_stronger",!ge(F(0),F(1,2)));
  const b=[E(half,[F(0),F(1,2)]),E(half,[F(1,2),F(1)])];
  eq("budget_left",b[0],F(1,4));eq("budget_right",b[1],F(3,4));eq("budget_root",E(half,b),F(1,2));
  ck("path_budget_can_drop",!ge(b[0],F(1,2)));
  eq("theta0",E(half,[F(1),F(0)]),F(1,2));eq("theta1",E(half,[F(0),F(1)]),F(1,2));eq("rect",E(half,[F(1),F(1)]),F(1));
  must(typeof raw==="string"&&raw.length<=65536,"input bound");
  const saved=JSON.parse(raw);must(saved.passed&&saved.roots.length===16,"saved roots");
  const seen=new Set(),negative=[],rootRows=[];
  for(const r of saved.roots){
    const tag=r.domain+"/"+r.context;
    must(["public_history","actor_feature"].includes(r.domain)&&Number.isInteger(r.context)&&r.context>=0&&r.context<8&&!seen.has(tag),"root identity");seen.add(tag);
    const ws=r.integer_weights.map(BigInt),D=BigInt(r.denominator),ms=r.member_floor_differences;
    must(r.support>=1&&r.support<=2&&ws.length===r.support&&ms.length===r.support&&r.mixture_floor_slack.length===4,"fixed shapes");
    ck(tag+"/weight_sum",ws.reduce((a,b)=>a+b,0n)===D&&D>0n&&ws.every(x=>x>0n));
    const vals=ms.map((m,j)=>{
      must(m.floor_differences.length===4,"four floors");
      const w=pair(m.weight),f=m.floor_differences.map(pair);
      eq(tag+"/weight_"+j,w,F(ws[j],D));eq(tag+"/text_"+j,f[0],F(0));
      f.forEach((q,k)=>{if(q[0]<0n)negative.push({domain:r.domain,context:r.context,member:j,modality:k,delta:out(q)});});
      return {w,f};
    });
    const mixed=[];
    for(let m=0;m<4;m++){
      const q=sum(vals.map(v=>mul(v.w,v.f[m])));
      eq(tag+"/mix_"+m,q,pair(r.mixture_floor_slack[m]));ck(tag+"/floor_"+m,ge(q,F(0)));mixed.push(out(q));
    }
    rootRows.push({domain:r.domain,context:r.context,support:r.support,denominator:String(D),slack:mixed});
  }
  ck("six_negative_entries",negative.length===6);ck("six_distinct_roots",new Set(negative.map(x=>x.domain+"/"+x.context)).size===6);
  for(const domain of ["public_history","actor_feature"]){
    const rr=rootRows.filter(r=>r.domain===domain).sort((a,b)=>a.context-b.context);
    ck(domain+"/supports",rr.length===8&&rr.every((r,i)=>r.support===[1,2,2,2,1,1,1,1][i]));
  }
  return {schema:"hepta.finite-tree-quality-promise.identities.v1",passed:checks.every(x=>x.passed),check_count:checks.length,rational_constructor_calls:ops,
    input_git_blob:"5df0dffdc0b6fe9a4901d2695ed283543043753a",input_chars:raw.length,
    scope:{general_theorem_machine_proved:false,engine:"V8 JavaScript BigInt exact rational",historical_64_attempt_fields_used:false,controller_imports:0,controller_runs:0,model_calls:0,LP_DP_calls:0,exp_log_calls:0,sampling_calls:0,target_rescoring:false,remote_processes:0,ref_writes:0},
    examples:{early:out(early),late:out(late),gap:out(sub(early,late))},negative_members:negative,roots:rootRows,checks};
}
