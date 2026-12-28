const h=Function(load("r199_helpers"))(),m=load("ndu_cohort_valuation_v2_root_members"),bundle=load("ndu_cohort_valuation_v2_source_bundle");
const checks=[];function ck(name,value){checks.push({name,pass:!!value});if(!value)throw Error(name);}
const pin=s=>({bytes:h.utf8(s).length,sha256:h.sha256(h.utf8(s))});
for(const f of bundle.files)ck("member pin "+f.filename,pin(f.content).bytes===f.bytes&&pin(f.content).sha256===f.sha256);
const freeze=h.losslessJSON(m["SOURCE_FREEZE.json"].content),edits=h.losslessJSON(m["PARENT_EDIT_PLAN.json"].content);
const {applyOne}=Function(m["PATCH_HELPERS.js"].content+"\nreturn {applyOne};")();
const patches=(m["SOURCE_DELTA.patch"].content+m["NEW_FILES.patch"].content).split(/(?=diff --git )/).filter(Boolean);
let hunks=0;
for(const patch of patches){const match=/^diff --git a\/(.*?) b\/(.*?)\n/.exec(patch);ck("same patch target "+match?.[1],match&&match[1]===match[2]);const path=match[1],before=m["parents/"+path]?.content||"",after=m["proposal/"+path]?.content||m["candidate/"+path]?.content;ck("patch forward "+path,typeof after==="string"&&applyOne(patch,before)===after);ck("patch reverse "+path,applyOne(patch,after,true)===before);hunks+=(patch.match(/^@@ /gm)||[]).length;}
ck("eleven files fourteen hunks",patches.length===11&&hunks===14);
for(const edit of edits.files){const path="codex-rs/hepta-ndu/src/"+edit.filename;let after=m["parents/"+path].content;for(const [a,b] of edit.changes){ck("unique exact edit "+edit.filename+" "+a.slice(0,24),after.split(a).length===2);after=after.replace(a,b);}ck("independent edits "+edit.filename,after===m["proposal/"+path].content);}
for(const f of freeze.files){ck("source freeze "+f.path,m[f.path].bytes===f.bytes&&m[f.path].sha256===f.sha256&&m[f.path].content.trimEnd().split("\n").length===f.lines);ck("source size "+f.path,m[f.path].content.split("\n").length-1<500&&f.bytes<512000);}
for(const f of freeze.inherited_interfaces)ck("inherited interface "+f.path,m[f.path].bytes===f.bytes&&m[f.path].sha256===f.sha256);
const old=m["parents/codex-rs/hepta-ndu/src/riccati_common_clock.rs"].content,newer=m["proposal/codex-rs/hepta-ndu/src/riccati_common_clock.rs"].content;
ck("complete old scalar body preserved",old.slice(old.indexOf("const Q:"))===newer.slice(newer.indexOf("const Q:"))&&old.includes("const Q:"));
const candidates=freeze.files.filter(f=>f.path.startsWith("candidate/")),tests=candidates.filter(f=>f.path.includes("_tests.rs")),names=tests.flatMap(f=>Array.from(m[f.path].content.matchAll(/#\[test\]\s*fn\s+(\w+)/g),x=>x[1]));
ck("27 unique authored names",names.length===27&&new Set(names).size===27&&names.every(x=>freeze.authored_tests.includes(x)));
const production=candidates.filter(f=>!f.path.includes("_tests.rs")).map(f=>m[f.path].content).join("\n");
ck("no new hidden executor",!/(?:LocalWorkMeter|unsafe\s*\{|Command::|std::process|thread::spawn|f64|f32)/.test(production));
const solve=m["candidate/codex-rs/hepta-ndu/src/cohort_valuation_solve_v2.rs"].content;
ck("only declared original terminal assessment",solve.includes("riccati_terminal_assessment_v1(gross, cost)")&&!solve.includes("original.outcome"));
ck("numerical adapter no V1 service projection",!production.includes("CountedRiccatiServiceV1")&&!production.includes("terminal_fee_q32"));
ck("same state operation retained",m["proposal/codex-rs/hepta-ndu/src/cohort_episode_v2.rs"].content.split("fn operation<T>")[1]===m["parents/codex-rs/hepta-ndu/src/cohort_episode_v2.rs"].content.split("fn operation<T>")[1]);
ck("no H request",h.losslessJSON(m["STATUS.json"].content).next_gate.request===null);
store("ndu_cohort_valuation_v2_root_static_checks",checks);
return {source:load("ndu_cohort_valuation_v2_source_pin"),checks:checks.length,passed:true,files:11,new_files:7,patch_hunks:hunks,authored_tests:names.length,executed_tests:0,exact_final_parent_bound:false,new_H:0};
