function runJ3FinitePrototype(protocolText, pinText) {
"use strict";
const PROTOCOL = "f1cbde9e77db64345419abb6092453781ad4a38d";
const protocolPin = pinText(protocolText);
if (protocolPin.git_blob !== PROTOCOL) throw Error("immutable J3 protocol identity");
const cfg = JSON.parse(protocolText);
const audit = {checks:0, transitions:0, physical_worlds:0, last_state_solves:0,
  last_action_scores:0, root_action_scores:0, exact_ties:0, inverse_calls:0};
function need(v,name) { audit.checks++; if (!v) throw Error(name); }
function gcd(a,b) { a=a<0n?-a:a; b=b<0n?-b:b; while(b) {const r=a%b;a=b;b=r;} return a; }
function R(n,d=1n) { n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g]; }
const Z=R(0),O=R(1),add=(a,b)=>R(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),
 neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>R(a[0]*b[0],a[1]*b[1]),
 div=(a,b)=>R(a[0]*b[1],a[1]*b[0]),sq=a=>mul(a,a),sum=a=>a.reduce(add,Z),
 cmp=(a,b)=>{const n=a[0]*b[1]-b[0]*a[1];return n<0n?-1:n>0n?1:0;},
 eq=(a,b)=>cmp(a,b)===0,K=a=>a[0]+"/"+a[1],P=a=>a.map(String),fromP=a=>R(a[0],a[1]);
const h=v=>add(mul(R(9,8),v),div(mul(sq(v),v),R(64)));
const SCALE=1152,DEN=9216; // exact grid for the frozen two-stage eta catalog
need(cfg.control.number_of_allocations===35 && cfg.control.cost_denominator===1024,"frozen allocation and cost grid");
const actions=[];
for(let a=0;a<=4;a++)for(let b=0;b<=4-a;b++)for(let c=0;c<=4-a-b;c++)actions.push([a,b,c,4-a-b-c]);
need(actions.length===35&&new Set(actions.map(x=>x.join(","))).size===35,"all and only 35 allocations");
const actionId=k=>k===null?"STOP":k.join(",");
const uniform=[1,1,1,1],vertex=m=>Array.from({length:4},(_,j)=>j===m?4:0);
const modes=["feedback","uniform","single0","single1","single2","single3"];
const allowed=mode=>mode==="feedback"?actions:mode==="uniform"?[uniform]:
 /^single[0-3]$/.test(mode)?[vertex(Number(mode.slice(-1)))]:(()=>{throw Error("strategy");})();
const lawRows={
 independent_bernoulli_half:Array.from({length:16},(_,i)=>Array.from({length:4},(_,j)=>(i>>j)&1)),
 common_bernoulli_half:[[0,0,0,0],[1,1,1,1]],
 balanced_two_of_four:Array.from({length:16},(_,i)=>Array.from({length:4},(_,j)=>(i>>j)&1)).filter(z=>z.reduce((a,b)=>a+b,0)===2)
};
for(const [name,rows]of Object.entries(lawRows)){
 need(new Set(rows.map(x=>x.join(""))).size===rows.length,"unique worlds "+name);
 for(let j=0;j<4;j++)need(rows.reduce((n,z)=>n+z[j],0)*2===rows.length,"same half marginal "+name+j);
}
const etaKeys=cfg.shared_generator.eta_catalog.map(x=>K(fromP(x)));
need(JSON.stringify(etaKeys)===JSON.stringify(["1/2","3/4","1/1"]),"one shared finite eta catalog");
function gains(k,eta){
 need(k.length===4&&k.every(n=>Number.isInteger(n)&&n>=0&&n<=4)&&k.reduce((a,b)=>a+b,0)===4,"legal simultaneous work allocation");
 const g=eta==="1/2"?k.map(n=>n+2):eta==="3/4"?k.map(n=>2*n+1):eta==="1/1"?k.map(n=>3*n):null;
 need(g&&g.every(n=>n>=0&&n<=12)&&g.reduce((a,b)=>a+b,0)===12,"stochastic shared mixing conserves total gain");
 return g;
}
function rootState(row){
 const x=row.x.map(v=>{const r=fromP(v),n=r[0]*BigInt(SCALE);need(n%r[1]===0n,"exact encoded input grid");return Number(n/r[1]);});
 const c=fromP(row.cost);need(c[0]===0n,"zero initial fee");return{x,b:row.budget,t:row.stages,c:0};
}
function stateKey(s){return s.x.join(",")+"|"+s.b+"|"+s.t+"|"+s.c;}
function stateData(s){return{x_grid:s.x,grid:SCALE,budget:s.b,stages:s.t,cost_units:s.c,cost_denominator:1024};}
function terminalNumerator(s){
 const n=2*s.x.reduce((a,b)=>a+b,0)-9*s.c;
 need(Number.isSafeInteger(n)&&n>=0&&n<=DEN,"terminal admitted utility domain");
 return n;
}
const terminal=s=>R(terminalNumerator(s),DEN);
function step(s,k,z,eta){
 need(s.t>0&&s.b>=4&&s.c>=0&&s.c<=32&&z.length===4&&z.every(n=>n===0||n===1),"productive public state and joint innovation");
 const g=gains(k,eta),fee=k.reduce((n,q,j)=>n+(j+1)*q,0);
 const x=s.x.map((n,j)=>{need(Number.isInteger(n)&&n>=0&&n<=SCALE,"coordinate domain");const v=(SCALE-n)*g[j];need(v%12===0,"exact joint coordinate grid");return n+(v/12)*z[j];});
 const next={x,b:s.b-4,t:s.t-1,c:s.c+fee};
 need(next.b>=0&&next.t>=0&&next.c<=32&&x.every(n=>Number.isInteger(n)&&n>=0&&n<=SCALE),"all four committed outputs and budget feasible");
 need(s.b-next.b===k.reduce((a,b)=>a+b,0)&&next.c-s.c===fee,"exact resource and fee receipt");
 terminalNumerator(next);audit.transitions++;audit.physical_worlds++;
 return next;
}
function ceR(values,weights){
 const mean=sum(values.map((v,i)=>mul(weights[i],v))),second=sum(values.map((v,i)=>mul(weights[i],sq(v))));
 return sub(mean,div(sub(second,sq(mean)),R(4)));
}
function ceTerminalNumerators(ns){
 const W=BigInt(ns.length),S=BigInt(ns.reduce((a,b)=>a+b,0)),SS=BigInt(ns.reduce((a,b)=>a+b*b,0)),D=BigInt(DEN);
 // Every Number accumulation is an exact integer below 2^53; all divisions are rational.
 need(ns.every(n=>Number.isSafeInteger(n)&&n>=0&&n<=DEN)&&Number.isSafeInteger(Number(SS)),"bounded exact moment accumulation");
 const out=R(4n*W*D*S-W*SS+S*S,4n*W*W*D*D);
 need(cmp(out,Z)>=0&&cmp(out,O)<=0,"one-stage CE admitted domain");
 return out;
}
const inverseCache=new Map();
function inverse(rhs,bits){
 need(cmp(rhs,Z)>=0&&cmp(rhs,O)<=0,"positive cubic inverse domain");
 const id=K(rhs)+"@"+bits;if(inverseCache.has(id))return inverseCache.get(id);
 const G=1n<<BigInt(bits),G2=G*G,G3=G2*G;let lo=0n,hi=G;
 while(hi-lo>1n){const n=(lo+hi)>>1n;if((72n*n*G2+n*n*n)*rhs[1]<=64n*G3*rhs[0])lo=n;else hi=n;}
 const l=R(lo,G),u=eq(h(l),rhs)?l:R(lo+1n,G);
 need(cmp(h(l),rhs)<=0&&cmp(h(u),rhs)>=0,"exact monotone algebraic root bracket");
 const out=[l,u];inverseCache.set(id,out);audit.inverse_calls++;return out;
}
function atomInterval(atom,bits){
 const r=fromP(atom.slice(2).split("/"));
 return atom.startsWith("R:")?[r,r]:inverse(r,bits);
}
function atomValue(kind,rhs){return(kind==="rational"?"R:":"H:")+K(rhs);}
function cePolynomial(atoms){
 const terms=new Map(),mean=new Map(),keyOf=vars=>JSON.stringify(vars.sort());
 const plus=(map,key,c)=>{const v=add(map.get(key)||Z,c);if(v[0])map.set(key,v);else map.delete(key);};
 const addTerm=(vars,c)=>plus(terms,keyOf(vars),c);
 for(const [atom,p]of atoms){
  if(atom.startsWith("R:")){const v=fromP(atom.slice(2).split("/"));plus(mean,"",mul(p,v));addTerm([],sub(mul(p,v),div(mul(p,sq(v)),R(4))));}
  else {plus(mean,atom,p);addTerm([atom],p);addTerm([atom,atom],neg(div(p,R(4))));}
 }
 for(const[a,x]of mean)for(const[b,y]of mean)addTerm([a,b].filter(Boolean),div(mul(x,y),R(4)));
 return JSON.stringify([...terms].sort(([a],[b])=>a<b?-1:a>b?1:0).map(([key,v])=>[key,P(v)]));
}
function groupedAtoms(atoms){
 const m=new Map();for(const a of atoms)m.set(a,(m.get(a)||0)+1);
 return [...m].sort(([a],[b])=>a<b?-1:a>b?1:0).map(([a,n])=>[a,R(n,atoms.length)]);
}
function ceInterval(terms,bits){
 const iv=terms.map(([a])=>atomInterval(a,bits)),ps=terms.map(([,p])=>p);
 const low=ceR(iv.map(x=>x[0]),ps),high=ceR(iv.map(x=>x[1]),ps);
 need(cmp(low,high)<=0&&cmp(low,Z)>=0&&cmp(high,O)<=0,"monotone full CE interval");
 return[low,high];
}

const scenarioCache=new Map(),scenarioResults=[];
function solveScenario(name,root,eta,lawName,mode){
 const cacheId=[stateKey(root),eta,lawName,mode].join(";");
 if(scenarioCache.has(cacheId))return scenarioCache.get(cacheId);
 const worlds=lawRows[lawName],acts=allowed(mode),last=new Map();
 need(worlds&&root.t<=2&&root.b<=8,"finite two-stage scenario");
 function child(s){
  const id=stateKey(s);if(last.has(id))return last.get(id);
  audit.last_state_solves++;
  const phi=terminal(s),stopRhs=h(phi),scores=[{id:"STOP",rhs:stopRhs,k:null}];
  if(s.t>0&&s.b>=4){
   need(s.t===1,"only exact last-stage solve below root");
   for(const k of acts){
    const ns=worlds.map(z=>terminalNumerator(step(s,k,z,eta)));
    scores.push({id:actionId(k),k,rhs:ceTerminalNumerators(ns)});audit.last_action_scores++;
   }
  }
  let best=scores[0];
  for(const row of scores)if(cmp(row.rhs,best.rhs)>0)best=row;
  const ties=scores.filter(r=>eq(r.rhs,best.rhs)).map(r=>r.id);
  const other=scores.filter(r=>!eq(r.rhs,best.rhs));
  let runner=null;for(const r of other)if(runner===null||cmp(r.rhs,runner)>0)runner=r.rhs;
  const atom=best.id==="STOP"?atomValue("rational",phi):atomValue("h_inverse",best.rhs);
  const out={state:stateData(s),state_key:id,phi:P(phi),chosen:best.id,value_atom:atom,
   comparison_rhs:P(best.rhs),candidate_count:scores.length,exact_ties:ties,
   runner_up_rhs:runner===null?null:P(runner),
   strict_gap_rhs:runner===null?null:P(sub(best.rhs,runner))};
  audit.exact_ties+=Math.max(0,ties.length-1);last.set(id,out);return out;
 }
 const phi=terminal(root),stopRhs=h(phi);
 if(root.t===0||root.b<4){
  const out={name,eta,law:lawName,strategy:mode,root:stateData(root),chosen:"STOP",
   exact_terminal:true,value_interval:[P(phi),P(phi)],value_expression:"R:"+K(phi),
   certificate_bits:0,root_candidates:[],last_stage_table:[],counts:{legal_allocations:0,physical_root_worlds:0,distinct_child_states:0}};
  scenarioCache.set(cacheId,out);scenarioResults.push(out);return out;
 }
 const candidates=[{id:"STOP",k:null,constant:stopRhs,polynomial:JSON.stringify([["[]",P(stopRhs)]]),terms:null,children:[]}];
 for(const k of acts){
  const children=worlds.map(z=>child(step(root,k,z,eta))),terms=groupedAtoms(children.map(x=>x.value_atom));
  need(eq(sum(terms.map(x=>x[1])),O),"all physical branch mass retained after grouping");
  candidates.push({id:actionId(k),k,terms,polynomial:cePolynomial(terms),children:children.map(x=>x.state_key)});
  audit.root_action_scores++;
 }
 let winning=null,bitUsed=null;
 for(const bits of cfg.certificate.precision_bits){
  for(const row of candidates)row.interval=row.constant?[row.constant,row.constant]:ceInterval(row.terms,bits);
  let contender=candidates[0];
  for(const row of candidates)if(cmp(row.interval[0],contender.interval[0])>0)contender=row;
  const admits=candidates.every(row=>row.polynomial===contender.polynomial||
      cmp(contender.interval[0],row.interval[1])>0);
  if(admits){winning=contender;bitUsed=bits;break;}
 }
 need(winning!==null,"all optimal root comparisons must have exact rational separation or exact polynomial identity");
 const ties=candidates.filter(row=>row.polynomial===winning.polynomial);
 // STOP then lexicographic k is the frozen deterministic representative among exact ties.
 winning=candidates.find(row=>row.polynomial===winning.polynomial);audit.exact_ties+=Math.max(0,ties.length-1);
 let value;
 if(winning.id==="STOP")value=[phi,phi];
 else value=[inverse(winning.interval[0],bitUsed)[0],inverse(winning.interval[1],bitUsed)[1]];
 const rootRows=candidates.map(row=>{
  const tied=row.polynomial===winning.polynomial;
  need(tied||cmp(winning.interval[0],row.interval[1])>0,"retained complete root optimality witness");
  return{id:row.id,k:row.k,comparison_interval:row.interval.map(P),
   terms:row.terms?.map(([a,p])=>({atom:a,weight:P(p)}))||[],
   physical_child_states:row.children,tied_with_selected:tied,
   strict_selected_gap:tied?null:P(sub(winning.interval[0],row.interval[1]))};
 });
 const expression=winning.id==="STOP"?"R:"+K(phi):"H("+winning.polynomial+")";
 const out={name,eta,law:lawName,strategy:mode,root:stateData(root),chosen:winning.id,
  exact_terminal:false,value_interval:value.map(P),value_expression:expression,
  certificate_bits:bitUsed,root_candidates:rootRows,last_stage_table:[...last.values()],
  counts:{legal_allocations:acts.length,physical_root_worlds:acts.length*worlds.length,distinct_child_states:last.size},
  exact_root_ties:ties.map(x=>x.id)};
 scenarioCache.set(cacheId,out);scenarioResults.push(out);return out;
}
function globalOf(rows,label){
 const lows=rows.map(r=>fromP(r.value_interval[0])),highs=rows.map(r=>fromP(r.value_interval[1]));
 const n=R(rows.length),interval=[div(sum(lows),n),div(sum(highs),n)];
 const signature=JSON.stringify(rows.map(r=>r.value_expression).sort());
 return{label,scenario_names:rows.map(r=>r.name),value_interval:interval.map(P),exact_expression_multiset:signature};
}
function compareGlobal(a,b){
 const al=fromP(a.value_interval[0]),au=fromP(a.value_interval[1]),bl=fromP(b.value_interval[0]),bu=fromP(b.value_interval[1]);
 if(a.exact_expression_multiset===b.exact_expression_multiset)return{order:0,kind:"exact expression identity",gap:["0","1"]};
 if(cmp(al,bu)>0)return{order:1,kind:"strict rational separation",gap:P(sub(al,bu))};
 if(cmp(bl,au)>0)return{order:-1,kind:"strict rational separation",gap:P(sub(bl,au))};
 throw Error("unresolved global algebraic comparison; cannot claim finite optimum");
}
function bestGlobal(rows){
 let winner=rows[0];
 for(const r of rows)if(compareGlobal(r,winner).order>0)winner=r;
 const witnesses=rows.map(r=>({candidate:r.label,...compareGlobal(winner,r)}));
 need(witnesses.every(x=>x.order>=0),"global finite-catalog exact optimum");
 return{selected:winner.label,value_interval:winner.value_interval,witnesses};
}
function moments(vectors){
 const n=vectors.length,p=R(1,n),dim=vectors[0].length;
 const mean=Array.from({length:dim},(_,j)=>sum(vectors.map(v=>mul(p,v[j]))));
 const covariance=Array.from({length:dim},(_,i)=>Array.from({length:dim},(_,j)=>
  sub(sum(vectors.map(v=>mul(p,mul(v[i],v[j])))),mul(mean[i],mean[j]))));
 return{mean,covariance};
}
function oneStepCovariance(root,k,eta,law){
 const worlds=lawRows[law],states=worlds.map(z=>step(root,k,z,eta));
 const vectors=states.map(s=>s.x.map(n=>R(n,SCALE))),m=moments(vectors);
 const zstats=moments(worlds.map(z=>z.map(n=>R(n))));
 const gn=gains(k,eta),d=root.x.map((n,j)=>mul(R(SCALE-n,SCALE),R(gn[j],12)));
 for(let i=0;i<4;i++)for(let j=0;j<4;j++)need(eq(m.covariance[i][j],mul(mul(d[i],d[j]),zstats.covariance[i][j])),"actual allocation-dependent cross-modal covariance");
 const weights=Array.from({length:worlds.length},()=>R(1,worlds.length)),values=states.map(terminal);
 const average=sum(m.mean.map(x=>div(x,R(4)))),cost=R(states[0].c,1024);
 const varFromCov=div(sum(m.covariance.flat()),R(16));
 const ce=ceR(values,weights),mean=sub(average,cost),second=sum(values.map(v=>div(sq(v),R(values.length))));
 need(eq(sub(second,sq(mean)),varFromCov),"terminal utility variance equals full covariance quadratic form");
 need(eq(ce,sub(mean,div(varFromCov,R(4)))),"CE uses covariance and actual allocation fee");
 return{law,allocation:k,mean_outputs:m.mean.map(P),joint_innovation_covariance:zstats.covariance.map(r=>r.map(P)),
  output_covariance:m.covariance.map(r=>r.map(P)),terminal_mean:P(mean),terminal_variance:P(varFromCov),
  terminal_CE:P(ce),utility_interval:inverse(ce,80).map(P),physical_worlds:worlds.length};
}

function forwardContract(s,k,z,eta){
 const next=step(s,k,z,eta),fee=k.reduce((n,q,j)=>n+(j+1)*q,0);
 return{schema:"hepta.j3.joint-forward-receipt.v1",fixed_shared_eta:eta,
  four_outputs:next.x.map(n=>P(R(n,SCALE))),next_state:stateData(next),
  observation:stateData(next),resource_receipt:{allocation_counts:k,allocation_weights:k.map(n=>P(R(n,4))),
   per_modality_work:k,total_work:4,remaining_budget_before:s.b,remaining_budget_after:next.b,
   per_modality_fee:k.map((n,j)=>P(R((j+1)*n,1024))),fee_increment:P(R(fee,1024)),
   accumulated_fee_before:P(R(s.c,1024)),accumulated_fee_after:P(R(next.c,1024))},
  artifact_scope:"four generated exact scalar outputs; not text/audio/image/video media"};
}
const roots=cfg.objective.root_contexts.map(r=>({name:r.name,state:rootState(r)}));
need(roots.length===3&&roots.every(r=>r.state.x.every(n=>n>=SCALE/8)),"frozen three complete public roots");
const primaryEta=K(fromP(cfg.shared_generator.primary_eta)),primaryLaw=cfg.innovation_laws.primary;
const globals=[];
for(const mode of modes){
 const rows=roots.map(r=>solveScenario("primary/"+mode+"/"+r.name,r.state,primaryEta,primaryLaw,mode));
 globals.push(globalOf(rows,"primary/"+mode));
}
const feedback=globals.find(x=>x.label==="primary/feedback"),uniformGlobal=globals.find(x=>x.label==="primary/uniform");
const primaryComparisons=globals.map(g=>({candidate:g.label,...compareGlobal(feedback,g)}));
need(primaryComparisons.every(x=>x.order>=0),"full feedback weakly dominates each nested feasible baseline");
const bestSingle=bestGlobal(globals.filter(x=>x.label.startsWith("primary/single")));
const thetaGlobals=[];
for(const eta of etaKeys){
 const rows=roots.map(r=>solveScenario("theta/"+eta+"/"+r.name,r.state,eta,primaryLaw,"feedback"));
 thetaGlobals.push(globalOf(rows,"theta/"+eta));
}
const finiteTraining=bestGlobal(thetaGlobals);
const correlatedGlobals=[];
for(const law of ["common_bernoulli_half","balanced_two_of_four"]){
 const gs=modes.map(mode=>globalOf([solveScenario("correlation/"+law+"/"+mode,roots[0].state,primaryEta,law,mode)],law+"/"+mode));
 const fb=gs[0];need(gs.every(g=>compareGlobal(fb,g).order>=0),"correlated full feedback dominates its feasible baselines");
 correlatedGlobals.push({law,strategies:gs,feedback_comparisons:gs.map(g=>({candidate:g.label,...compareGlobal(fb,g)}))});
}
const budgetRows=[];
for(const budget of [4,0])for(const mode of ["feedback","uniform"]){
 const state={...roots[0].state,x:[...roots[0].state.x],b:budget};
 budgetRows.push(solveScenario("budget/"+budget+"/"+mode,state,primaryEta,primaryLaw,mode).name);
}
const oneStep={...roots[0].state,x:[...roots[0].state.x],b:4};
const covariances=Object.keys(lawRows).map(law=>oneStepCovariance(oneStep,uniform,primaryEta,law));
const byLaw=Object.fromEntries(covariances.map(x=>[x.law,x]));
need(eq(fromP(byLaw.independent_bernoulli_half.terminal_mean),fromP(byLaw.common_bernoulli_half.terminal_mean))&&
 eq(fromP(byLaw.independent_bernoulli_half.terminal_mean),fromP(byLaw.balanced_two_of_four.terminal_mean)),"same means and actual fee under all three joint laws");
need(cmp(fromP(byLaw.balanced_two_of_four.terminal_CE),fromP(byLaw.independent_bernoulli_half.terminal_CE))>0&&
 cmp(fromP(byLaw.independent_bernoulli_half.terminal_CE),fromP(byLaw.common_bernoulli_half.terminal_CE))>0,"strict covariance-dependent CE order for the declared linear terminal utility");
const worldList=lawRows[primaryLaw];
const potential=worldList.map(z=>Array.from({length:4},(_,m)=>terminal(step(oneStep,vertex(m),z,primaryEta))));
const simultaneous=worldList.map(z=>terminal(step(oneStep,uniform,z,primaryEta)));
for(let i=0;i<worldList.length;i++)need(eq(simultaneous[i],div(sum(potential[i]),R(4))),"same-world simultaneous return is weighted joint generation, not a selected outcome");
const p16=Array.from({length:16},()=>R(1,16)),p64=Array.from({length:64},()=>R(1,64));
const simCE=ceR(simultaneous,p16),lotteryCE=ceR(potential.flat(),p64),pm=moments(potential);
const simMean=div(sum(simultaneous),R(16)),lotMean=div(sum(potential.flat()),R(64));
const simVar=sub(div(sum(simultaneous.map(sq)),R(16)),sq(simMean)),
 lotVar=sub(div(sum(potential.flat().map(sq)),R(64)),sq(lotMean));
need(eq(simMean,lotMean)&&cmp(simVar,lotVar)<0&&cmp(simCE,lotteryCE)>0,"actual finite simultaneous law has same mean and strictly lower variance than the vertex lottery");
need(eq(sub(simCE,lotteryCE),div(sub(lotVar,simVar),R(4))),"exact risk-gap identity");
const contraction={same_initial_state:stateData(oneStep),same_fixed_eta:primaryEta,
 simultaneous_allocation:uniform,lottery_control:"separate comparison only: choose one vertex allocation uniformly, independently of innovation",
 simultaneous_worlds:16,lottery_joint_worlds:64,mean:P(simMean),
 simultaneous_variance:P(simVar),lottery_variance:P(lotVar),simultaneous_CE:P(simCE),lottery_CE:P(lotteryCE),
 exact_CE_gap:P(sub(simCE,lotteryCE)),potential_return_covariance:pm.covariance.map(r=>r.map(P)),
 terminal_fee_scope:"the actual per-allocation fee is included, so the lottery also carries its genuine random fee; no fee was changed for the comparison"};
let rejected=0;
for(const thunk of [
 ()=>step(oneStep,[1,1,1,2],[1,1,1,1],primaryEta),
 ()=>step(oneStep,[-1,1,2,2],[1,1,1,1],primaryEta),
 ()=>step({...oneStep,b:3},uniform,[1,1,1,1],primaryEta),
 ()=>step(oneStep,uniform,[1,1,1,2],primaryEta)
]){let threw=false;try{thunk();}catch(e){threw=true;}need(threw,"invalid action/budget/innovation rejected");rejected++;}
const example=forwardContract(roots[0].state,uniform,[1,1,1,1],primaryEta);
need(example.four_outputs.every((v,j)=>cmp(fromP(v),R(roots[0].state.x[j],SCALE))>0),"all four allocations generate all four outputs in one step");
return{schema:"hepta.j3.simultaneous-allocation.finite-result.v1",protocol:protocolPin,
 status:"EXACT_FINITE_TABULAR_SOLUTION_WITH_ALGEBRAIC_INTERVAL_CERTIFICATES",
 arithmetic:{state_grid:SCALE,terminal_denominator:DEN,all_physical_grid_numbers_exact:true,inverse_precision_schedule:cfg.certificate.precision_bits,
  root_value_kind:"algebraic expression plus certified rational enclosure; no rounded value presented as exact rational"},
 audit,legal_allocations:actions,primary:{fixed_eta:primaryEta,law:primaryLaw,global_results:globals,
  feedback_vs_baselines:primaryComparisons,best_fixed_single_modality:bestSingle,uniform_global:uniformGlobal},
 shared_finite_training:{candidate_global_results:thetaGlobals,selection:finiteTraining,
  scope:"One eta selected for all three roots and all nodes; inner controls solved tabularly. No shared neural actor, encoder training or gradient descent is claimed."},
 correlation_experiments:correlatedGlobals,budget_scenarios:budgetRows,one_step_covariance:covariances,
 simultaneous_vs_lottery:contraction,joint_forward_example:example,invalid_contract_cases_rejected:rejected,
 scenarios:scenarioResults,scope:{finite_only:true,continuous_allocation_optimum:false,neural_parameter_optimum:false,
 state_sufficiency_by_explicit_toy_kernel_only:true,actual_media_generated:false,neural_model_calls:0,native_calls:0,H_calls:0,refs_changed:0,
 original_J1_J2_registration_or_results_changed:false,new_fixed22e9_semantic_coverage:0}};
}
