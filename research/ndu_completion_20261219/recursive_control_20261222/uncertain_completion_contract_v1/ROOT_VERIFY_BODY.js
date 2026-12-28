const h=Function(load("r199_helpers"))(),s=load("ndu_uncertain_state_source"),a=load("ndu_uncertain_state_actual"),sm=Object.fromEntries(s.files.map(f=>[f.path,f])),am=Object.fromEntries(a.files.map(f=>[f.path,f])),checks=[],ck=(name,ok)=>checks.push({name,passed:!!ok}),pin=(t,p)=>h.utf8(t).length===p.bytes&&h.sha256(t)===p.sha256;
ck("source outer",pin(load("ndu_uncertain_state_source_text"),load("ndu_uncertain_state_source_pin")));ck("actual outer",pin(load("ndu_uncertain_state_actual_text"),load("ndu_uncertain_state_actual_pin")));for(const f of [...s.files,...a.files])ck("member "+f.path,pin(f.content,f));
const r=h.losslessJSON(am["RESULT.json"].content),ex=h.losslessJSON(am["EXECUTION.json"].content),req=h.losslessJSON(sm["REQUEST.json"].content);
ck("one original entry",a.entry_attempts===1&&ex.attempts===1&&ex.completed&&ex.first_failure===null&&req.execution_limit===1);ck("151 original successful checks",a.checks===151&&r.complete&&r.passed===151&&r.checks.length===151&&r.checks.every(x=>x.passed)&&new Set(r.checks.map(x=>x.name)).size===151);
ck("reference exact source",req.source.sha256===sm["UNCERTAIN_LEDGER_EXACT_CHECKS.js"].sha256&&req.source.bytes===sm["UNCERTAIN_LEDGER_EXACT_CHECKS.js"].bytes&&s.actual===null);
ck("no actual model/native",r.runtime_calls===0&&r.model_calls===0&&r.owner_calls===0&&r.old_fixture_calls===0&&ex.H_calls===0&&ex.Rust_calls===0&&ex.Reader_calls===0&&ex.source_changes===0);
const q=s=>{const [n,d="1"]=String(s).split("/");return {n:BigInt(n),d:BigInt(d)};},add=(a,b)=>({n:a.n*b.d+b.n*a.d,d:a.d*b.d}),neg=a=>({n:-a.n,d:a.d}),sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>({n:a.n*b.n,d:a.d*b.d}),div=(a,b)=>({n:a.n*b.d,d:a.d*b.n}),eq=(a,b)=>a.n*b.d===b.n*a.d,cmp=(a,b)=>a.n*b.d-b.n*a.d;const one=q(1),four=q(4),zero=q(0),F=(e,y)=>div(mul(mul(four,e),y),sub(four,mul(sub(e,one),y)));
for(const [i,p]of r.derivative_points.entries()){
 const e=q(p.E),y=q(p.y),d=sub(four,mul(sub(e,one),y)),d2=mul(d,d);
 const fy=div(mul(q(16),e),d2),fe=div(mul(mul(four,y),add(four,y)),d2);
 const ds=add(four,mul(add(e,one),y)),rhs=div(mul(ds,ds),mul(e,d2));
 ck("retained derivative values "+i,eq(q(p.denominator),d)&&eq(q(p.fy),fy)&&eq(q(p.fe),fe)&&eq(q(p.identity_rhs),rhs));
 ck("exact derivative square "+i,eq(add(div(one,e),fe),rhs));
 ck("positive domain "+i,cmp(d,four)>=0&&cmp(d,mul(four,e))<=0&&cmp(fe,zero)<=0);
 ck("sensitivity bounds "+i,cmp(fy,div(one,e))>=0&&cmp(fy,e)<=0&&cmp(neg(mul(e,fe)),one)<=0);
}
ck("15 point extent",r.derivative_points.length===15);
for(const [i,row]of r.five_rows.entries()){ck("five row arithmetic "+i,eq(q(row.lower),F(q("4/3"),q(row.mean_lower)))&&eq(q(row.upper),q(row.mean_upper))&&eq(sub(q(row.mean_upper),q(row.mean_lower)),q("1/8")));}
ck("five exact menu and strict margin",r.five_rows.length===5&&eq(sub(q(r.five_rows[0].lower),q(r.five_rows[1].upper)),q("1/280"))&&r.five_rows.slice(1).every(x=>cmp(q(r.five_rows[0].lower),q(x.upper))>0));
ck("geometric exponential bounds",eq(div(one,sub(one,q("3/16"))),q("16/13"))&&cmp(q("16/13"),q("4/3"))<0&&eq(div(one,sub(one,q("1/32"))),q("32/31")));
ck("deadline lower gap identity",eq(F(q("32/31"),q("-1")),q("-128/125"))&&eq(sub(q("-128/125"),q("-2")),q("122/125")));
for(const p of r.deadline_points)ck("deadline pair "+p.epsilon,cmp(add(q(p.early),q(p.duration)),one)<0&&cmp(add(q(p.late),q(p.duration)),one)>0&&eq(sub(q(p.late),q(p.early)),mul(q(2),q(p.epsilon))));
ck("original operation caps",r.work.rational_operations===688&&r.work.comparisons===222&&r.work.gcd_steps===1509&&r.work.max_reduced_bits===21&&r.work.max_intermediate_bits===33);
const report={schema:"hepta.uncertain-completion-ledger.root-retained-review.v1",passed:checks.every(x=>x.passed),checks:checks.length,failures:checks.filter(x=>!x.passed),results:checks,original_reference_checks:151,old_entry_reexecution:0,native_or_model_runs:0,manual_proof_read:"All 185 proof lines and reference source read. Log-parameter bound, joint-law/child error terms, union competitors and intersection-admissible winner, regret and deadline counterexamples reviewed. Hidden random completion duration requires original pending/age filtration; no early observation of D.",scope:"Conditional mathematical contract and exact retained rational identities. No stochastic-clock production implementation, natural-law calibration or runtime latency guarantee."};store("ndu_uncertain_state_root_review",report);return report;
