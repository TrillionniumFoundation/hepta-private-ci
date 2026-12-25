export default function verifyRewardComparisons(reward) {
  const need=(v,n)=>{if(!v)throw Error(n)}, B=s=>s.startsWith("-0x")?-BigInt("0x"+s.slice(3)):BigInt(s), GRID=1n<<160n;
  function R(n,d=1n){need(d!==0n,"nonzero denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){const t=a%b;a=b;b=t;}return {n:n/a,d:d/a};}
  const add=(a,b)=>R(a.n*b.d+b.n*a.d,a.d*b.d),sub=(a,b)=>R(a.n*b.d-b.n*a.d,a.d*b.d),mul=(a,b)=>R(a.n*b.n,a.d*b.d),div=(a,b)=>R(a.n*b.d,a.d*b.n),cmp=(a,b)=>a.n*b.d<b.n*a.d?-1:a.n*b.d>b.n*a.d?1:0,from=x=>R(B(x.numerator_hex),B(x.denominator_hex)),max=a=>a.reduce((x,y)=>cmp(x,y)>=0?x:y);
  const equal=(a,b,n)=>need(cmp(a,from(b))===0,n), floor=(n,d)=>n/d-(n%d<0n?1n:0n),ceil=(n,d)=>-floor(-n,d);
  const pair=p=>reward.groups.filter(g=>g.result.policy===p).map(g=>g.result),W=[[R(513n,1024n),R(511n,1024n)],[R(511n,1024n),R(513n,1024n)]],weighted=(v,w)=>add(mul(v[0],w[0]),mul(v[1],w[1])),moment=(r,k)=>R(BigInt(r.reward_moment160[k]),GRID),base=pair("initial_baseline"),checks=[];
  need(reward.groups.length===6&&base.length===2&&reward.comparisons.length===2,"fixed six groups");
  for(const item of reward.comparisons){
    const candidate=pair(item.candidate),out=item.result;need(JSON.stringify(out.context_ids)==="[1059,205]"&&out.n===2&&candidate.length===2,"fixed contexts");
    const bL=base.map(r=>moment(r,"lo")),bU=base.map(r=>moment(r,"hi")),aL=candidate.map(r=>moment(r,"lo")),aU=candidate.map(r=>moment(r,"hi"));
    for(const metric of ["moment","negative_quality","pixel","normalized_linear_mac","raw_linear_mac"]){
      let lo,hi,truth;
      if(metric==="moment"){lo=aL.map((v,i)=>sub(v,bU[i]));hi=aU.map((v,i)=>sub(v,bL[i]));}
      else {truth=candidate.map((r,i)=>sub(from(r.expectations[metric]),from(base[i].expectations[metric])));lo=truth.map(v=>R(floor(v.n*GRID,v.d),GRID));hi=truth.map(v=>R(ceil(v.n*GRID,v.d),GRID));}
      const lower=max(W.map(w=>weighted(lo,w))),upper=max(W.map(w=>weighted(hi,w)));
      equal(lower,out.supports[metric].lower,"exact outward lower "+metric);equal(upper,out.supports[metric].upper,"exact outward upper "+metric);
      if(truth){const exact=max(W.map(w=>weighted(truth,w)));need(cmp(lower,exact)<=0&&cmp(exact,upper)<=0,"encloses exact physical support "+metric);}
    }
    const U=[R(1n,2n),R(1n,2n)],ulo=div(weighted(aL,U),weighted(bU,U)),uhi=div(weighted(aU,U),weighted(bL,U)),wlo=max(W.map(w=>div(weighted(aL,w),weighted(bU,w)))),whi=max(W.map(w=>div(weighted(aU,w),weighted(bL,w))));
    for(const [v,k]of [[ulo,"uniform_moment_ratio_lower"],[uhi,"uniform_moment_ratio_upper"],[wlo,"same_mu_ratio_max_lower"],[whi,"same_mu_ratio_max_upper"]])equal(v,out[k],k);
    for(const [lo,hi,bounds]of [[ulo,uhi,out.uniform_CE_gain_bounds],[wlo,whi,out.worst_same_mu_CE_gain_bounds]]){equal(div(sub(R(1n),hi),R(5n)),bounds.lower,"zero-log lower");equal(div(sub(div(R(1n),lo),R(1n)),R(5n)),bounds.upper,"zero-log upper");}
    const pass=["moment","negative_quality","pixel","normalized_linear_mac"].every(k=>from(out.supports[k].upper).n<=0n);need(pass===out.all_local_four_hard_upper_bounds_nonpositive,"hard decision");
    checks.push({candidate:item.candidate,exact_outward_160bit_projection:true,exact_physical_support_enclosed:true,same_mu_ratios_and_zero_log_CE_bounds_exact:true,all_four_hard_upper_bounds_nonpositive:pass});
  }
  return {schema:"hepta.Root.same-mu-reward-comparison-verification.v1",contexts:[1059,205],vertices:[[513,511,1024],[511,513,1024]],method:"Independent exact rational reconstruction of outward Q160 differences and exact physical support containment.",comparisons:checks,new_exp:0,new_log:0};
}
