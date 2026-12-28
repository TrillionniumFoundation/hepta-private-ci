function runInformationStateStudy(){
 const protocol={depths:[1,2,3],seeds:[3,7,11],perturbations:[0,1],interval_grid:64,alias_E:["1/1","3/2","2/1"],alias_q:["0/1","1/4","1/2","3/4","1/1"],arithmetic_operation_cap:500000,gcd_step_cap:10000000,node_cap:1000,random_calls:0,H_calls:0,natural_model_calls:0};
 const counts={rational_operations:0,gcd_steps:0,nodes:0,terminals:0,rows:0};const checks=[],cases=[];
 const abs=n=>n<0n?-n:n;
 function rat(n,d=1n){counts.rational_operations++;if(counts.rational_operations>protocol.arithmetic_operation_cap||d===0n||abs(n).toString(2).length>8192||abs(d).toString(2).length>8192)throw Error("bounded rational input");if(d<0n){n=-n;d=-d;}let a=abs(n),b=d;while(b){const c=a%b;a=b;b=c;if(++counts.gcd_steps>protocol.gcd_step_cap)throw Error("gcd cap");}n/=a;d/=a;if(abs(n).toString(2).length>4096||d.toString(2).length>4096)throw Error("reduced rational cap");return[n,d];}
 const add=(a,b)=>rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>rat(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>rat(a[0]*b[0],a[1]*b[1]),div=(a,b)=>rat(a[0]*b[1],a[1]*b[0]);
 const le=(a,b)=>a[0]*b[1]<=b[0]*a[1],equal=(a,b)=>a[0]*b[1]===b[0]*a[1],max=(a,b)=>le(a,b)?b:a,min=(a,b)=>le(a,b)?a:b,absolute=a=>[abs(a[0]),a[1]],show=a=>a[0]+"/"+a[1];
 const zero=rat(0n),one=rat(1n),four=rat(4n),minusFour=rat(-4n),grid=64n;
 const mean=(p,a,b)=>add(mul(p,a),mul(sub(one,p),b));
 const phi=(e,m)=>div(mul(mul(four,e),m),sub(four,mul(sub(e,one),m)));
 function floorDiv(n,d){let q=n/d;if(n<0n&&n%d!==0n)q--;return q;}
 const floorGrid=a=>rat(floorDiv(a[0]*grid,a[1]),grid),ceilGrid=a=>rat(-floorDiv(-a[0]*grid,a[1]),grid);
 function check(name,pass,evidence){checks.push({name,passed:!!pass,...(evidence===undefined?{}:{evidence})});if(!pass)throw Error("assertion: "+name);}
 const inDomain=v=>le(minusFour,v)&&le(v,zero),argmax=vs=>vs.reduce((best,v,i)=>le(vs[best],v)&&!equal(vs[best],v)?i:best,0);
 const eOptions=[rat(9n,8n),rat(5n,4n),rat(41n,32n)];
 const traces=[];
 function solve(depth,remaining,h,seed,mode,trace){
  if(++counts.nodes>protocol.node_cap)throw Error("node cap");
  if(remaining===0){
   counts.terminals++;const gross=rat(-BigInt(8+(h*7+seed)%16),8n),cost=rat(BigInt(depth),64n),truth=sub(gross,cost);
   const delta=rat(BigInt(mode*(h%2===0?1:-1)),128n),model=add(truth,delta),eps=absolute(delta);
   check("terminal-domain:"+depth+":"+seed+":"+mode+":"+h,inDomain(truth)&&inDomain(model));
   return{trueOpt:truth,modelOpt:model,truePolicy:truth,modelPolicy:model,lower:floorGrid(model),upper:ceilGrid(model),epsilon:eps};
  }

  const rows=[];
  for(let action=0;action<2;action++){
   counts.rows++;const child=[solve(depth,remaining-1,4*h+2*action,seed,mode,trace),solve(depth,remaining-1,4*h+2*action+1,seed,mode,trace)];
   const p=rat(BigInt(1+(h+seed+action)%3),4n),q=add(p,rat(BigInt(mode*((h+action)%2===0?1:-1)),64n));
   const E=eOptions[(h+seed+action)%3],Eh=add(E,rat(BigInt(mode*(action===0?1:-1)),128n));
   const eta=absolute(sub(p,q)),delta=div(absolute(sub(E,Eh)),min(E,Eh));
   const apply=(e,w,key)=>phi(e,mean(w,child[0][key],child[1][key]));
   const row={action,p,q,E,Eh,eta,delta,trueOpt:apply(E,p,"trueOpt"),modelOpt:apply(Eh,q,"modelOpt"),truePolicy:apply(E,p,"truePolicy"),modelPolicy:apply(Eh,q,"modelPolicy"),lower:floorGrid(apply(Eh,q,"lower")),upper:ceilGrid(apply(Eh,q,"upper")),epsilon:add(mul(max(E,Eh),add(mean(p,child[0].epsilon,child[1].epsilon),mul(four,eta))),delta)};
   rows.push(row);
  }
  const trueBest=argmax(rows.map(x=>x.trueOpt)),modelBest=argmax(rows.map(x=>x.modelOpt)),selected=argmax(rows.map(x=>x.lower));
  const out={trueOpt:rows[trueBest].trueOpt,modelOpt:rows[modelBest].modelOpt,truePolicy:rows[selected].truePolicy,modelPolicy:rows[selected].modelPolicy,lower:rows[selected].lower,upper:max(rows[0].upper,rows[1].upper),epsilon:max(rows[0].epsilon,rows[1].epsilon)};
  const tag=depth+":"+seed+":"+mode+":"+remaining+":"+h;
  check("node-optimal-error:"+tag,le(absolute(sub(out.trueOpt,out.modelOpt)),out.epsilon));
  check("node-fixed-policy-error:"+tag,le(absolute(sub(out.truePolicy,out.modelPolicy)),out.epsilon));
  check("node-interval-policy:"+tag,le(out.lower,out.modelPolicy)&&le(out.modelOpt,out.upper)&&le(out.modelPolicy,out.modelOpt));
  const gap=sub(out.trueOpt,out.truePolicy),rho=sub(out.upper,out.lower),bound=add(rho,mul(rat(2n),out.epsilon));
  check("node-policy-regret:"+tag,le(zero,gap)&&le(gap,bound));
  trace.push({remaining,h,true_best:trueBest,model_best:modelBest,selected,values:Object.fromEntries(Object.entries(out).map(([k,v])=>[k,show(v)])),true_regret:show(gap),rho:show(rho),bound:show(bound),rows:rows.map(r=>Object.fromEntries(Object.entries(r).map(([k,v])=>[k,Array.isArray(v)?show(v):v])))});
  return out;
 }
 const started=Date.now();let complete=false,first_error=null;
 try{
  check("whole-profile-propagation-integer-bound",512n**16n<3n*479n**16n,{left:String(512n**16n),right:String(3n*479n**16n)});
  for(const depth of protocol.depths)for(const seed of protocol.seeds)for(const mode of protocol.perturbations){
   const trace=[],out=solve(depth,depth,0,seed,mode,trace),regret=sub(out.trueOpt,out.truePolicy),rho=sub(out.upper,out.lower),bound=add(rho,mul(rat(2n),out.epsilon));
   check("root-model-exact-if-unperturbed:"+depth+":"+seed+":"+mode,mode!==0||(equal(out.epsilon,zero)&&equal(out.trueOpt,out.modelOpt)));
   cases.push({depth,seed,perturbation:mode,values:Object.fromEntries(Object.entries(out).map(([k,v])=>[k,show(v)])),true_regret:show(regret),rho:show(rho),model_plus_numerical_bound:show(bound),regret_positive:!equal(regret,zero),trace});
  }

  for(const rawE of protocol.alias_E){const [en,ed]=rawE.split("/").map(BigInt),E=rat(en,ed),good=phi(E,rat(-1n)),bad=phi(E,rat(-3n)),delta=sub(good,bad);
   const closed=div(mul(rat(32n),E),mul(add(E,rat(3n)),add(mul(rat(3n),E),one)));
   check("alias-exact-positive-gap:"+rawE,equal(delta,closed)&&!equal(delta,zero));
   for(const rawQ of protocol.alias_q){const [qn,qd]=rawQ.split("/").map(BigInt),q=rat(qn,qd);const losses=[mul(sub(one,q),delta),mul(q,delta)],worst=max(...losses),half=div(delta,rat(2n));
    check("alias-minimax-bound:"+rawE+":"+rawQ,le(half,worst)&&(!equal(q,rat(1n,2n))||equal(worst,half)));
    cases.push({kind:"two-history-public-randomizer",E:rawE,q:rawQ,good:show(good),bad:show(bad),delta:show(delta),losses:losses.map(show),worst_loss:show(worst),unrestricted_history_regret:"0/1",retained_one_bit_regret:"0/1",information_timing:"independent action coin public before positive-duration service"});
   }
  }
  const E=rat(5n,4n),goodM=add(rat(-2n),rat(1n,128n)),badM=sub(rat(-2n),rat(1n,128n)),good=phi(E,goodM),bad=phi(E,badM);
  const epsilon=mul(E,rat(1n,64n)),gap=sub(good,bad),bound=mul(rat(2n),epsilon);
  check("miscalibration-forces-strict-wrong-choice",!equal(gap,zero)&&le(zero,gap)&&le(gap,bound));
  cases.push({kind:"exact-planner-wrong-model",E:show(E),true_action_values:[show(good),show(bad)],model_action_values:[show(bad),show(good)],selected:1,true_optimal:0,true_regret:show(gap),model_epsilon_bound:show(epsilon),true_regret_bound:show(bound),numeric_interval_width:"0/1",interpretation:"An exact numerical solver can choose the wrong real action when its terminal model is wrong."});
  complete=true;
 }catch(e){first_error={type:e?.name??"Error",message:String(e?.message??e)};}
 return {schema:"hepta.ndu.information-state-riccati-reference.v1",complete,first_error,protocol,counts,checks,passed:checks.filter(x=>x.passed).length,failed:checks.filter(x=>!x.passed).length,cases,raw_elapsed_ms:Date.now()-started,H_calls:0,model_training_calls:0,natural_model_calls:0,RNG_calls:0,interpretation:"Finite exact-rational checks and counterexamples of the stated profile-specific proof; no HIA/Rust run, no natural encoder sufficiency claim, no inference from test counts to foundation-model performance."};
}
return runInformationStateStudy();