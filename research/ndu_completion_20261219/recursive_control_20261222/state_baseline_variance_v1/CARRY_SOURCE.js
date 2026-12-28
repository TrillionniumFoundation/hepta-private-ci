function exactGradientCarryV1(input) {
  const rows=[],started=Date.now();let index=512,carry=0.5,branchEvaluations=0;
  const protocol={initial_index:512,grid_denominator:1024,grid_min:256,grid_max:768,steps:80,learning_rate:0.03,
    changed_rule:"Keep continuous projected parameter carry; evaluate law and gradient at current rounded grid index.",
    unchanged:"Same two-branch objective, initial index, learning rate, domain, grid and update count as frozen study.",
    repeats:1,RNG_calls:0,H_calls:0};
  function require(ok,message){if(!ok)throw Error(message);}
  function parse(s){require(typeof s==="string"&&/^-?\d{1,120}\/[1-9]\d{0,120}$/.test(s),"bounded rational input");const [n,d]=s.split("/");return [BigInt(n),BigInt(d)];}
  function subtract(a,b){const [an,ad]=parse(a),[bn,bd]=parse(b);let n=an*bd-bn*ad,d=ad*bd,x=n<0n?-n:n,y=d,steps=0;while(y){require(++steps<=1000,"gcd cap");const t=x%y;x=y;y=t;}n/=x;d/=x;return n+"/"+d;}
  const result={schema:"hepta.ndu.exact-gradient-carry.v1",protocol,parent_result:input.parent_result,complete:false,rows};
  try {
    require(input.grid.length===513&&input.optimum.index===727,"frozen reference domain");
    const values=new Map();for(let i=0;i<input.grid.length;i++){const r=input.grid[i];require(r.index===256+i&&!values.has(r.index),"canonical full grid");parse(r.value);values.set(r.index,r.value);}
    require(values.get(input.optimum.index)===input.optimum.value_exact,"reference optimum join");
    for(let step=0;step<80;step++){
      const theta=index/1024,E=11/8+theta/4,m=-3+3*theta-2*theta*theta,den=4-(E-1)*m;
      const gradient=(16*E*(3-4*theta)+m*(m+4))/(den*den);
      require(Number.isFinite(gradient),"finite complete gradient");branchEvaluations+=2;
      const nextCarry=Math.max(0.25,Math.min(0.75,carry+0.03*gradient));
      const nextIndex=Math.max(256,Math.min(768,Math.round(1024*nextCarry)));
      rows.push({step,index_before:index,carry_before:carry,gradient,index_after:nextIndex,carry_after:nextCarry,branch_evaluations:branchEvaluations});
      carry=nextCarry;index=nextIndex;
    }
    result.final_index=index;result.final_carry=carry;result.final_value_exact=values.get(index);
    result.final_gap_exact=subtract(input.optimum.value_exact,result.final_value_exact);
    result.branch_evaluations=branchEvaluations;result.complete=true;
  }catch(error){result.first_error=String(error);result.final_index=index;result.final_carry=carry;result.branch_evaluations=branchEvaluations;}
  result.raw_elapsed_ms=Date.now()-started;
  result.scope="Single deterministic stronger optimizer baseline. Original 96 stochastic/rounded runs retained; no new random trajectory or parameter tuning.";
  return result;
}
