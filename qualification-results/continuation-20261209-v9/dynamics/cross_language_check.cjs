const abs=n=>n<0n?-n:n;
function gcd(a,b){a=abs(a);b=abs(b);while(b){let r=a%b;a=b;b=r;}return a;}
function f(n,d=1n){if(d===0n)throw Error("zero divisor");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return [n/g,d/g];}
const add=(a,b)=>f(a[0]*b[1]+b[0]*a[1],a[1]*b[1]), mul=(a,b)=>f(a[0]*b[0],a[1]*b[1]),neg=a=>[-a[0],a[1]],div=(a,b)=>f(a[0]*b[1],a[1]*b[0]),eq=(a,b)=>a[0]===b[0]&&a[1]===b[1],F=(s)=>{const [a,b="1"]=s.split("/");return f(BigInt(a),BigInt(b))},str=a=>a[1]===1n?String(a[0]):String(a[0])+"/"+String(a[1]);
const zero=f(0n),one=f(1n),sum=xs=>xs.reduce(add,zero),norm=r=>sum(r.map(x=>[abs(x[0]),x[1]])),dot=(a,b)=>sum(a.map((x,j)=>mul(x,b[j]))),cmp=(a,b)=>{const v=a[0]*b[1]-b[0]*a[1];return v<0n?-1:v>0n?1:0},sub=(a,b)=>add(a,neg(b));
function binaryWord(s){if(!/^[0-9a-f]{16}$/.test(s))throw Error("bad original FP64 word");const n=BigInt("0x"+s.match(/../g).reverse().join("")),m=n&((1n<<52n)-1n),e=Number((n>>52n)&2047n);if(e===2047)throw Error("nonfinite");const x=(e===0?m:m+(1n<<52n))*(n>>63n?-1n:1n);const k=BigInt(e===0?-1074:e-1075);return k<0n?f(x,1n<<(-k)):f(x<<k);}
const det=(a,b,c)=>add(sub(mul(a[0],sub(mul(b[1],c[2]),mul(b[2],c[1]))),mul(a[1],sub(mul(b[0],c[2]),mul(b[2],c[0])))),mul(a[2],sub(mul(b[0],c[1]),mul(b[1],c[0]))));
function verify(rows,strict,cert){
 if(cert.kind==="DIRECTION"){const d=cert.d.map(F);if(cmp(norm(d),zero)<=0||!d.some(v=>eq([abs(v[0]),v[1]],one))||d.some(v=>cmp([abs(v[0]),v[1]],one)>0))throw Error("dir");
 rows.forEach((r,i)=>{const v=dot(r,d);if(cmp(v,zero)>0||(strict.has(i)&&cmp(v,zero)>=0)||!eq(v,F(cert.directional_derivatives[i])))throw Error("bad primal");});}
 else{const w=Object.entries(cert.weights).map(([i,v])=>[+i,F(v)]);if(w.some(([i,v])=>i<0||i>=rows.length||cmp(v,zero)<=0)||!eq(sum(w.filter(([i,v])=>strict.has(i)).map(([i,v])=>v)),one))throw Error("bad dual weights");
 for(let j=0;j<3;j++)if(!eq(sum(w.map(([i,v])=>mul(v,rows[i][j]))),zero))throw Error("bad dual sum");}
}
function run(m,wordSet,result,c,marg){
 const assert=(b,s)=>{if(!b)throw Error(s);},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);assert(m.points.length===12&&Object.keys(wordSet).length===168&&Object.values(wordSet).flat().length===984,"984 words");
 let rawMatrices=[],blockers=[];const points=[];
 for(let i=0;i<12;i++){
  const p=m.points[i],g=p.six_by_three_fp64_le,cr=c.per_point[i],mr=marg.rows[i],src=result.rows[i];assert(p.point===cr.point&&p.point===mr.point&&p.point===src.point&&same(g,cr.jacobian_fp64_le)&&same(g,mr.jacobian_fp64_le)&&same(g,src.contraction.jacobian_fp64_le),"original matrix");
  function original(suffix){const matches=Object.entries(wordSet).filter(([k])=>k.includes("-"+p.point+"-")&&k.endsWith(suffix));assert(matches.length===1,"unambiguous original");return matches[0][1];}
  assert(same(g.flat(),original("joint_six_by_three.npy"))&&same(p.four_by_three_fp64_le.flat(),original("joint_components_by_three.npy")),"actual NPY word joins");
  for(let j=0;j<3;j++){assert(same(g.map(r=>r[j]),original(m.axis_order[j]+"__six_gradients.npy")),"matrix vs column");assert(same(p.four_by_three_fp64_le.map(r=>r[j]),original(m.axis_order[j]+"__objective_gradient_components.npy")),"component vs column");}assert(same(g.map(r=>r[2]),original("original_six_gradients.npy")),"old theta");
  const rows=g.map(r=>r.map(binaryWord));rawMatrices.push(...rows);for(const [label,target] of Object.entries(cr.results))verify(rows,label==="all_six_strict"?new Set([0,1,2,3,4,5]):new Set([0]),target.certificate);
  const ns=rows.map(norm),an=rows.map((r,i)=>r.map(v=>div(v,ns[i])));const mix=mr.risk_mix.map(F),d=mr.direction.map(F),t=F(mr.exact_margin);
  assert(eq(sum(mix),one)&&mix.every(v=>cmp(v,zero)>=0)&&d.every(v=>cmp([abs(v[0]),v[1]],one)<=0),"feasible margin witnesses");
  const slopes=an.map(r=>neg(dot(r,d))),mixture=[0,1,2].map(j=>sum(mix.map((v,i)=>mul(v,an[i][j]))));
  assert(slopes.every(x=>cmp(x,t)>=0)&&slopes.some(x=>eq(x,t))&&eq(norm(mixture),t),"exact primal-dual margin");
  const a=cr.results.J_strict_other_five_weak.certificate;if(a.kind==="OBSTRUCTION"){
   const weights=Object.entries(a.weights).map(([i,v])=>[+i,F(v)]),pr=weights.filter(([i])=>i!==0);assert(eq(F(a.weights["0"]),one)&&pr.length===3,"objective normalized positive set");const rank3=!eq(det(...pr.map(([i])=>rows[i])),zero);assert(rank3,"independent protector normals");
   const bound=div(ns[0],sum(pr.map(([j,v])=>mul(v,ns[j]))));blockers.push({point:p.point,positive_support:weights.map(([j])=>m.row_order[j]),protector_rank:3,weak_cone:"zero only",minimum_some_normalized_regression_per_unit_normalized_J_descent:str(bound),lower_bound_approx:Number(bound[0])/Number(bound[1])});}
  points.push({point:p.point,exact_margin:mr.exact_margin,approximate_margin:mr.margin_approx,kind:a.kind});
 }
 for(const [label,target] of Object.entries(c.shared))verify(rawMatrices,new Set(Array.from({length:72},(_,i)=>i).filter(i=>label==="all_six_strict"||i%6===0)),target.certificate);
 return {status:"INDEPENDENT_ALL_WORD_JOINS_AND_EXACT_CERTIFICATE_VERIFICATION_PASSED",original_small_npy:168,original_fp64_words:984,verified_matrix_words:216,per_point_problems:24,shared_problems:2,exact_margin_problems:12,critical_blockers:blockers,points,new_dynamical_integrations:0,scientific_task_outcomes:0,adoption:false};
}
const fs=require('node:fs');const args=process.argv.slice(2);if(args.length!==5)throw Error('usage: node cross_language_check.cjs MATRICES.json ORIGINAL-WORDS.json RESULT.json CERTIFICATES.json MARGINS.json');console.log(JSON.stringify(run(...args.map(p=>JSON.parse(fs.readFileSync(p,'utf8')))),null,2));
