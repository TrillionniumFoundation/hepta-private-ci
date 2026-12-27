from pathlib import Path
import hashlib,json
root=Path('/dev/shm/pft_charpoly_integration_66c09050769a')
b=root/'base/codex-rs/hepta-neuron';u=root/'updated/codex-rs/hepta-neuron'
sha=lambda x:hashlib.sha256(x).hexdigest()
files=['src/head_charpoly_psd_moments.rs','src/head_charpoly_psd_moments_tests.rs','src/head_ridge.rs','src/head_psd_moment_sum.rs','src/lib.rs','examples/head_sdd_compile.rs','examples/head_sdd_compile/tests.rs','examples/head_sdd_compile/charpoly_tests.rs']
report={'profile':'charpoly-typed-static-review-20261217','files':{p:{'bytes':len((u/p).read_bytes()),'sha256':sha((u/p).read_bytes())} for p in files},'checks':{}}
for name in ['head_charpoly_psd_math.rs','head_charpoly_psd_math_tests.rs']:
 data=(Path('/dev/shm/pft_native_charpoly_66c09050769a')/name).read_bytes()
 report['files']['src/'+name]={'bytes':len(data),'sha256':sha(data),'source':'separate mathematics overlay'}
old=(b/'src/head_ridge.rs').read_text();new=(u/'src/head_ridge.rs').read_text();marker='fn compile_ridge_moments('
x=old[old.index(marker):];y=new[new.index(marker):]
report['checks']['existing_ridge_solver_tail']={'unchanged':x==y,'sha256':sha(y.encode()),'bytes':len(y.encode())}
old=(b/'src/head_psd_moment_sum.rs').read_text();new=(u/'src/head_psd_moment_sum.rs').read_text();marker='    pub fn merge_exact('
x=old[old.index(marker):];y=new[new.index(marker):]
report['checks']['merge_and_identity_tail']={'unchanged':x==y,'sha256':sha(y.encode()),'bytes':len(y.encode())}
old=(b/'src/head_exact_psd_moments.rs').read_text();new=(u/'src/head_charpoly_psd_moments.rs').read_text();marker='        let contract_digest = contract.digest().map_err(|_| E::InvalidContract)?;'
x=old[old.index(marker):old.index('        let check =')];y=new[new.index(marker):new.index('        let check =')]
report['checks']['contract_id_shape_bias_rhs_and_range_validation']={'unchanged':x==y,'sha256':sha(y.encode()),'bytes':len(y.encode())}
old=(b/'examples/head_sdd_compile.rs').read_text();new=(u/'examples/head_sdd_compile.rs').read_text();start='    let rows = request\n        .central_rows';end='    let candidate = &solution.candidate;'
x=old[old.index(start):];y=new[new.index(start):];x=x[:x.index(end)];y=y[:y.index(end)]
report['checks']['central_row_oracle_and_entire_solution_comparison']={'unchanged':x==y,'sha256':sha(y.encode()),'bytes':len(y.encode())}
marker='        if shard\n            .contract_digest';end='        let mut charpoly_check'
x=old[old.index(marker):];x=x[:x.index('        let (source, admission)')];y=new[new.index(marker):];y=y[:y.index(end)]
report['checks']['shard_contract_head_pins_and_moment_parsing']={'unchanged':x==y,'sha256':sha(y.encode()),'bytes':len(y.encode())}
oldtests=(b/'examples/head_sdd_compile/tests.rs').read_text();newtests=(u/'examples/head_sdd_compile/tests.rs').read_text()
report['checks']['legacy_example_tests_preserved_prefix']={'unchanged':newtests.startswith(oldtests),'legacy_bytes':len(oldtests.encode())}
report['all_unchanged_checks_passed']=all(item['unchanged'] for item in report['checks'].values())
path=Path('/dev/shm/inverse_theory_charpoly_review_20261217/INTEGRATION_BYTE_COMPARISON.json');path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
