function verifyResourceHamiltonianExact(input,I){
"use strict";let assertions=0;const need=(x,m)=>{assertions++;if(!x)throw Error("resource reference: "+m);};
need(I.pinText(input.proof).git_blob==="d8e1afe8d15131fecd1f572324a2ea011206f1fc","complete corrected proof");
need(I.pinText(input.solver).git_blob==="45b70395a82059106f392121391dae87b81a4bd2","complete exact reference solver");
need(I.pinText(input.protocol).git_blob==="590fde772f9870fb59b51923a19d860117ed83d5","complete frozen finite protocol");
const P=JSON.parse(input.protocol),R=new Function(input.solver+";return createExactResourceHamiltonianReference;")()();
const {Q,Z,O,T,add,neg,sub,mul,div,cmp,eq,parse,sum,dot,matvec,objective}=R;
const vector=v=>v.map(parse),matrix=A=>A.map(vector),sameVector=(a,b)=>a.length===b.length&&a.every((x,i)=>eq(x,b[i])),sameMatrix=(a,b)=>a.length===b.length&&a.every((r,i)=>sameVector(r,b[i]));
need(P.resource_limit===4&&P.grid_denominator===8&&P.cases.length===10,"fixed scope and cases");need(new Set(P.cases.map(c=>c.id)).size===10,"unique complete cases");
function independentObjective(K,ell,w){let v=Z;for(let i=0;i<w.length;i++){v=add(v,mul(ell[i],w[i]));for(let j=0;j<w.length;j++)v=sub(v,mul(K[i][j],mul(w[i],w[j])));}return v;}
function grid(n){const out=[];function visit(prefix,remaining,left){if(left===1){out.push([...prefix,remaining].map(k=>Q(BigInt(k),8n)));return;}for(let k=0;k<=remaining;k++)visit([...prefix,k],remaining-k,left-1);}visit([],8,n);need(out.length===(n===4?165:n===2?9:0),"full denominator-eight composition grid");for(const v of out)need(eq(sum(v),O)&&v.every(x=>cmp(x,Z)>=0),"grid simplex exact feasibility");return out;}
const h=P.hamiltonian,g=vector(h.g),H=matrix(h.H),lambda=parse(h.lambda),G=h.G.map(matrix);
const negativeH=R.psdPrincipalMinors(H.map(row=>row.map(neg)));need(negativeH.is_psd,"negative Hessian PSD");
need(eq(R.determinant(H),Q(31n,256n)),"exact Hessian determinant");
const K=R.hamiltonianK(g,H,lambda,G);need(sameMatrix(K,matrix(h.expected_K)),"derived exact diagonal Hamiltonian");
const B=H.map((row,i)=>row.map((v,j)=>sub(mul(lambda,mul(g[i],g[j])),div(v,T))));
const secondK=G.map(A=>G.map(C=>{let v=Z;for(let k=0;k<A[0].length;k++)for(let i=0;i<g.length;i++)for(let j=0;j<g.length;j++)v=add(v,mul(A[i][k],mul(B[i][j],C[j][k])));return v;}));
need(sameMatrix(K,secondK),"independent state-metric loading expansion");need(sameMatrix(K,matrix(P.cases[0].K)),"primary solver input is derived K");
const rows=[];let supportRows=0,singularRows=0,acceptedRows=0,psdGridRows=0,nonPsdGridRows=0;
function validateKKT(K,ell,a,b,c){
 const w=c.weights,n=w.length;need(w.every(x=>cmp(x,Z)>=0)&&eq(dot(a,w),b),"candidate primal feasibility");
 const eta=ell.map((x,i)=>sub(mul(c.multiplier,a[i]),sub(x,mul(T,dot(K[i],w)))));
 need(sameVector(c.eta,eta)&&eta.every(x=>cmp(x,Z)>=0),"candidate stationarity and dual feasibility");
 need(eq(dot(eta,w),Z),"candidate complementarity");need(eq(c.objective,independentObjective(K,ell,w)),"independent objective at certificate");return eta;
}
for(const C of P.cases){
 const originalK=matrix(C.K),originalEll=vector(C.ell),n=originalEll.length;let A=originalK,ell=originalEll,floor=null;
 if(C.kind==="floor"){floor=R.floorTransform(A,ell,vector(C.rho));A=floor.K;ell=floor.ell;need(eq(floor.s,parse(C.expected_s))&&eq(floor.constant,parse(C.expected_constant)),"floor exact mass and constant");}
 const a=C.kind==="sole_cost"?vector(C.a):Array.from({length:n},()=>O),b=C.kind==="sole_cost"?parse(C.b):O;
 const solved=R.solveConcaveQuadratic(A,ell,a,b),record={id:C.id,kind:C.kind,K:A,ell,equality:{a,b},solution:solved};
 need(solved.psd.principal_minors.length===(1<<n)-1,"all principal minors, including non-leading");
 if(C.kind==="reject_non_psd"){
  need(solved.status==="NON_PSD_REJECTED"&&solved.support_rows.length===0&&solved.candidate===null,"non-PSD route stops before optimality certificate");
  const center=Array.from({length:n},()=>Q(1n,BigInt(n))),vertex=Array.from({length:n},(_,i)=>i===0?O:Z),Fc=independentObjective(A,ell,center),Fv=independentObjective(A,ell,vertex);
  need(eq(Fc,parse(C.expected_center))&&eq(Fv,parse(C.expected_vertex))&&eq(sub(Fv,Fc),parse(C.expected_vertex_gap)),"negative-definite stationary center loses to vertex");
  const centerGradient=ell.map((x,i)=>sub(x,mul(T,dot(A[i],center))));
  need(centerGradient.every(x=>eq(x,centerGradient[0])),"center satisfies equality stationarity despite not maximizing");
  const tests=grid(n).map(w=>{const f=independentObjective(A,ell,w);need(cmp(f,Fv)<=0,"non-PSD finite grid witness upper value");return{weights:w,objective:f};});nonPsdGridRows+=tests.length;
  Object.assign(record,{classification:C.classification,center:{weights:center,objective:Fc,multiplier:centerGradient[0]},vertex:{weights:vertex,objective:Fv},strict_vertex_gain:sub(Fv,Fc),full_grid_rows:tests});rows.push(record);continue;
 }
 need(solved.status==="OPTIMAL_CERTIFIED"&&solved.psd.is_psd,"PSD certified result");need(solved.support_rows.length===(1<<n)-1,"all nonempty supports enumerated");
 supportRows+=solved.support_rows.length;const singular=solved.support_rows.filter(x=>x.status.startsWith("SINGULAR_"));singularRows+=singular.length;acceptedRows+=solved.accepted_masks.length;
 for(const row of solved.support_rows){
  if(row.status.startsWith("SINGULAR_")){need(eq(row.bordered_determinant,Z)&&row.linear_rank<row.support.length+1,"singular systems explicitly skipped");continue;}
  need(!eq(row.bordered_determinant,Z),"unique bordered system nonzero determinant");
  need(eq(dot(a,row.weights),b),"every unique candidate equality exact");
  need(row.support.every(i=>eq(row.eta[i],Z)),"every active stationarity equation exact");
  const admissible=row.support.every(i=>cmp(row.weights[i],Z)>0)&&row.eta.every(x=>cmp(x,Z)>=0);
  need((row.status==="KKT_ACCEPTED")===admissible,"acceptance iff strict positive support and KKT dual signs");
  if(admissible){validateKKT(A,ell,a,b,row);need(eq(row.objective,solved.candidate.objective),"all certified candidates tie exactly");}
 }
 validateKKT(A,ell,a,b,solved.candidate);
 need(sameVector(solved.candidate.weights,vector(C.expected_weights)),"independent expected optimal weights");
 need(eq(solved.candidate.objective,parse(C.expected_objective)),"independent expected optimum");
 if(C.expected_accepted!==undefined)need(solved.accepted_masks.length===C.expected_accepted&&singular.length===C.expected_singular,"singular minimal-support counts");
 if(C.expected_weight_sum)need(eq(sum(solved.candidate.weights),parse(C.expected_weight_sum))&&!eq(sum(solved.candidate.weights),O),"sole cost optimum is not constrained to sum one");
 if(C.id==="anticorrelated_two_resource"){need(eq(R.determinant(A),Z),"anticorrelated K singular");need(!eq(solved.support_rows.find(x=>x.mask===3).bordered_determinant,Z),"singular K has invertible equality border");}
 let physicalBest=null;
 if(floor){physicalBest=floor.rho.map((x,i)=>add(x,mul(floor.s,solved.candidate.weights[i])));need(sameVector(physicalBest,vector(C.expected_physical_weights)),"floor physical optimal weights");need(eq(independentObjective(originalK,originalEll,physicalBest),parse(C.expected_physical_objective)),"floor original objective");need(eq(independentObjective(originalK,originalEll,physicalBest),add(floor.constant,solved.candidate.objective)),"floor optimal affine objective identity");record.floor_transform=floor;record.physical_optimum={weights:physicalBest,objective:independentObjective(originalK,originalEll,physicalBest)};}
 const tests=[];
 for(const v of grid(n)){
  const w=C.kind==="sole_cost"?v.map((x,i)=>div(mul(b,x),a[i])):v;
  const cert=R.gapCertificate(A,ell,solved,w),f=independentObjective(A,ell,w);
  need(eq(f,objective(A,ell,w)),"independent objective at full grid point");need(cert.identity&&cert.nonnegative&&cmp(cert.gap,Z)>=0,"exact global-gap identity and signs on full finite grid");
  need(eq(cert.gap,sub(solved.candidate.objective,f)),"objective gap independently reconstructed");
  const out={coordinate_simplex:v,weights:w,objective:f,gap:cert.gap,curvature:cert.curvature,dual_slack:cert.slack};
  if(floor){const physical=floor.rho.map((x,i)=>add(x,mul(floor.s,w[i]))),pf=independentObjective(originalK,originalEll,physical);need(eq(sum(physical),O)&&physical.every((x,i)=>cmp(x,floor.rho[i])>=0),"floor full grid feasible");need(eq(pf,add(floor.constant,f)),"floor full grid affine objective identity");need(eq(sub(independentObjective(originalK,originalEll,physicalBest),pf),cert.gap),"floor physical and transformed gaps coincide");out.physical_weights=physical;out.physical_objective=pf;}
  tests.push(out);
 }
 psdGridRows+=tests.length;record.full_grid_rows=tests;rows.push(record);
}
need(supportRows===123&&singularRows===22&&acceptedRows===13,"complete support outcomes");
need(psdGridRows===1329&&nonPsdGridRows===165,"complete finite feasible grids");
return R.encode({schema:"hepta.resource-hamiltonian.exact-reference-result.v1",passed:true,assertions,input_pins:{proof:I.pinText(input.proof),solver:I.pinText(input.solver),protocol:I.pinText(input.protocol)},derived_hamiltonian:{g,H,lambda,G,negative_H_PSD:negativeH,state_metric:B,K,independent_loading_expansion:secondK},summary:{cases:rows.length,PSD_optimal_cases:9,non_PSD_rejected_cases:1,enumerated_supports:supportRows,singular_supports:singularRows,accepted_supports:acceptedRows,PSD_grid_points:psdGridRows,non_PSD_grid_points:nonPsdGridRows},cases:rows,scope:{continuous_optimality_from:"PSD KKT gap theorem and minimal-support completeness, not grid search",arithmetic:"exact BigInt rationals",grid_points_are_scientific_samples:false,H:0,Python:0,models:0,HIA:0,foundation_training:0,performance_claims:0,refs_changed:0}});
}
