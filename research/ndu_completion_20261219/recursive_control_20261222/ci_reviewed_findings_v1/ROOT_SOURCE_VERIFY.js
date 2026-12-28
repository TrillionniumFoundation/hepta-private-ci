const h=Function(load("r199_helpers"))(),b=load("ndu_ci_guard_candidate"),members=load("ndu_ci_guard_candidate_members");
const checks=[];const check=(name,ok)=>checks.push({name,passed:!!ok});
for(const f of b.files)check("full member pin "+f.path,h.utf8(f.content).length===f.bytes&&h.sha256(f.content)===f.sha256);
const d=JSON.parse(members["candidate/.github/codespell-reviewed.json"]),original=load("ndu_codespell_sources"),rows=load("ndu_codespell_exact_rows");
const key=(p,l,w,s)=>JSON.stringify([p,l,w,s]);const observed=new Map();
for(const r of rows){const k=key(r.path,r.line,r.word,r.suggestions);observed.set(k,(observed.get(k)||0)+1);}
const expected=new Map();let total=0;
for(const f of d.files){
 const p=original[f.path];check("original bytes "+f.path,!!p&&p.bytes===f.bytes&&p.sha256===f.sha256&&h.sha256(p.content)===f.sha256);
 for(const [line,word,suggestion,count] of f.diagnostics){const k=key(f.path,line,word,suggestion);check("exact original diagnostic "+k,!expected.has(k)&&observed.get(k)===count);expected.set(k,count);total+=count;}
}
check("exact whole multiset",d.files.length===56&&expected.size===161&&observed.size===161&&total===182&&d.diagnostic_count===182&&rows.length===182);
for(const [k,n] of observed)check("no omitted original "+k,expected.get(k)===n);
for(const [path,pin] of Object.entries(d.config_pins))check("exact configuration "+path,h.utf8(members["parent/"+path]).length===pin.bytes&&h.sha256(members["parent/"+path])===pin.sha256);
check("known absent configs only",JSON.stringify(d.absent_configs)===JSON.stringify(["pyproject.toml","setup.cfg"]));
check("exact source lineage",d.review.base==="a09f6a410113eea200c5d4651d1c61d8dc7e0fea"&&d.review.head==="80c6fd8e5464e23587d62ad3c16ba2122ab88f7f"&&d.review.diagnostic_bundle_blob==="e30e582fd7ca5e44d3e27feb1409c9e79b38880f");
const old=members["parent/.github/workflows/blocking-ci.yml"],updated=members["candidate/.github/workflows/blocking-ci.yml"];
check("scope change exactly bounded window",updated===old.replace("    timeout-minutes: 5\n","    # Exact checkout and base retrieval share this bounded transport window.\n    timeout-minutes: 15\n")&&(old.match(/    timeout-minutes: 5\n/g)||[]).length===1);
const guard=members["candidate/scripts/hepta_codespell_guard.py"],tests=members["candidate/scripts/tests/test_hepta_codespell_guard.py"],workflow=members["candidate/.github/workflows/codespell.yml"];
check("all 18 planned tests present",(tests.match(/^    def test_/gm)||[]).length===18);
check("three real fixture routes",(tests.match(/result = self\.real_run\(\)/g)||[]).length===3);
check("both input checks present",(guard.match(/^        verify_inputs\(/gm)||[]).length===2);
check("no wider ignore mechanism",!guard.includes("--exclude-file")&&!guard.includes("--ignore-words-list")&&!guard.includes("continue-on-error")&&!workflow.includes("continue-on-error"));
check("pinned normal install",workflow.includes("codespell==2.4.3")&&workflow.includes("set -euo pipefail"));
check("native failure preserved",guard.includes('require(returncode in (0, 65)')&&guard.includes('require(returncode == (65 if reported else 0)')&&guard.includes('unknown = observed - expected')&&guard.includes('missing = expected - observed'));
check("clean-worktree gate retained",workflow.includes('if: always() && !cancelled()')&&workflow.includes('uses: ./.github/actions/check-clean-worktree'));
check("original permissions retained",workflow.includes("permissions:\n  contents: read"));
check("no dispatch or rerun",!workflow.includes("workflow_dispatch")&&!guard.includes("gh workflow")&&!guard.includes("gh run"));
const source=load("ndu_riccati_complete_root_verify_source"),a=source.indexOf("function applyPatch("),z=source.indexOf("\nconst before=",a);
const apply=Function(source.slice(a,z)+";return applyPatch;")();
const paths=[".github/workflows/codespell.yml",".github/workflows/blocking-ci.yml","scripts/hepta_codespell_guard.py","scripts/tests/test_hepta_codespell_guard.py",".github/codespell-reviewed.json"];
const before=Object.fromEntries(paths.map(p=>[p,members["parent/"+p]||""])),after=Object.fromEntries(paths.map(p=>[p,members["candidate/"+p]]));
const patch=members["CI_REVIEWED_FINDINGS.patch"].split("\n").filter(line=>!line.startsWith("diff --git ")&&!line.startsWith("new file mode ")&&!line.startsWith("index ")).join("\n");
const f=apply(patch,before,false),r=apply(patch,after,true);
check("five patch files",f.files===5&&r.files===5);
for(const p of paths)check("exact forward reverse "+p,f.result[p]===after[p]&&r.result[p]===before[p]);
const result={schema:"hepta.codespell.root-source-review.v1",passed:checks.every(x=>x.passed),checks:checks.length,failures:checks.filter(x=>!x.passed),results:checks,native_python_tests:0,native_cli_invocations:0,workflow_runs:0,scope:"Source and retained-diagnostic review; actual Python and full scan remain required.",requested_format_successor:"If the manifest exceeds 499 lines, retain exact parsed data with one file record per line before native qualification."};
store("ndu_ci_guard_root_static_review",result);return result;
