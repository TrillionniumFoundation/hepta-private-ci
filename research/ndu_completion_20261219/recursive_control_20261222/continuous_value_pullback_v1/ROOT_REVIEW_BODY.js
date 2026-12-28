
const h=Function(load("r199_helpers"))(),m=load("ndu_continuous_pullback_source_members_v1"),bundle=load("ndu_continuous_pullback_source_v1"),freeze=h.losslessJSON(m["SOURCE_FREEZE.json"].content);
const checks=[];function ck(n,v){checks.push({name:n,pass:!!v});if(!v)throw Error(n);}
const pin=s=>({bytes:h.utf8(s).length,sha256:h.sha256(h.utf8(s))}),cap=load("ndu_counted_continuation_actual_capture_v1").files;
for(const f of bundle.files){const n=f.filename||f.path||f.name;ck("whole member "+n,m[n].content===f.content&&pin(f.content).bytes===f.bytes&&pin(f.content).sha256===f.sha256);}
const {apply}=Function(m["PATCH_HELPER.js"].content)();
const parts=m["SOURCE_DELTA.patch"].content.split(/(?=^--- )/m).filter(Boolean);ck("eight exact patches",parts.length===8);
for(const p of parts){const first=p.split("\n").slice(0,2);const path=first[1].slice("+++ b/".length),f=freeze.files.find(f=>f.path===path);ck("declared path "+path,!!f);const before=f.before.absent?"":m[f.before.member].content,after=m[f.member].content;ck("forward "+path,apply(before,p)===after);ck("reverse "+path,apply(after,p,true)===before);ck("frozen source "+path,pin(after).bytes===f.bytes&&pin(after).sha256===f.sha256&&after.split("\n").length-1===f.lines&&f.lines<500);if(!f.before.absent)ck("published exact parent "+path,cap.find(x=>x.path===path)?.content===before);}
let joins=0;
for(const [n,f] of Object.entries(m).filter(([n])=>n.startsWith("review_source/"))){const p=n.slice("review_source/".length),v=cap.find(x=>x.path===p);if(v){ck("actual final capture "+p,v.content===f.content);joins++;}}
ck("eleven independently retained production joins",joins===11);
const tests=freeze.files.filter(f=>f.before.absent&&f.path.endsWith("_tests.rs")).flatMap(f=>Array.from(m[f.member].content.matchAll(/#\[test\]\s*fn\s+(\w+)/g),x=>x[1]));
ck("seven unique authored tests",tests.length===7&&new Set(tests).size===7&&freeze.authored_tests===7);
const code=m["candidate/codex-rs/hepta-ndu/src/riccati_graph_credit.rs"].content,bounds=m["candidate/codex-rs/hepta-ndu/src/riccati_credit_bounds.rs"].content;
ck("same account and private successful primal",code.includes("run(&self.progress, &mut self.counter, output)")&&code.includes("!primal.completed || primal.first_error.is_some()")&&!code.includes("LocalWorkMeter"));
ck("selected strict reachable nodes",code.includes("if lambda.upper_raw == 0")&&code.includes("if !node.strict_first_action")&&code.includes("other_upper[index]")&&code.includes("child <= index"));
ck("exact counts and incoming sum",code.includes("bounds::probability(mean, atom.count, total)")&&code.includes("bounds::add(adjoints[child], incoming)")&&code.includes("atom_digest: atom.atom_digest"));
ck("original exp mean reused",code.includes("row.receipt.numeric.mean_interval")&&code.includes("row.receipt.numeric.exp_lower_q48")&&!code.includes("exp_bounds("));
ck("no fake model execution or parameter adoption",!/(?:SharedEncoderDriver|backward\(|Command::|unsafe\s*\{|evaluate_counted_riccati|fit_joint_transition)/.test(code+bounds));
ck("integer only outward arithmetic",!/(?:\bf32\b|\bf64\b)/.test(code+bounds)&&bounds.includes("lower.div_euclid(Q), -(-upper).div_euclid(Q)")&&bounds.includes("checked_mul"));
ck("explicit original shape caps",code.includes("RICCATI_GRAPH_MAX_NODES_V1")&&code.includes("RICCATI_GRAPH_MAX_ROWS_V1"));
const plan=h.losslessJSON(m["QUALIFICATION_PLAN.json"].content);ck("unbound gate and no execution",plan.not_dispatchable&&plan.actual===null&&plan.future_normal_gate.h_requests===null&&plan.h_dispatches===0&&plan.rust_compilations===0);
ck("exact proposed structural work sum",1+1024+256*4096+128*4096+1024*4096+512*16384===plan.source_caps.additional_work_upper);
ck("fixed known AGENTS",pin(m["review_source/AGENTS.md"].content).sha256==="c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480");
store("ndu_continuous_pullback_root_checks_v1",checks);
return {checks:checks.length,all_pass:true,source:load("ndu_continuous_pullback_source_pin_v1"),parent:"d6473aee54ef87f1ec191b66015b4e4e5a70b857",declared_files:8,independent_actual_parent_joins:joins,authored_tests:7,new_execution:0};
