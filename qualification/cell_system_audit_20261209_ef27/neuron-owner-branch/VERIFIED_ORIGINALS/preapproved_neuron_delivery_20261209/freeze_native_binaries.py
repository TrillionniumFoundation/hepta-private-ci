from pathlib import Path
import hashlib,json,time,shutil,os,sys
b=Path(__file__).resolve().parent
attempt=sys.argv[1];native=b/attempt;out=b/('frozen-'+attempt)
meta=json.loads((native/'command.json').read_text())
if meta['exit_code']!=0 or meta.get('missing') or meta.get('extra') or meta.get('not_passed'):
 raise SystemExit('Positive freeze requires the complete passing native run; preserve any failure separately.')
out.mkdir(exist_ok=False,mode=0o700)
def file_sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
s=(native/'stderr').read_text(errors='replace');src=b/'source/codex-rs/hepta-infer-worker-host';marker='Compiling codex-hepta-infer-worker-host '
compile_lines=[l for l in s.splitlines() if marker in l]
observed=meta['observed'];positive=[n for n in observed if n.endswith('::delivery_of_pinned_bytes_precedes_one_original_numeric_effect')];assert len(positive)==1
items=[]
for row in meta['fresh_binaries']:
 p=Path(row['path']);d=out/p.name
 assert p.is_file() and file_sha(p)==row['sha256'];shutil.copyfile(p,d);d.chmod(0o400)
 assert d.stat().st_ino!=p.stat().st_ino and file_sha(d)==row['sha256']
 dep=p.with_suffix('.d');depdata=dep.read_bytes() if dep.is_file() else b''
 if depdata:(out/(p.name+'.d')).write_bytes(depdata)
 items.append({**row,'copy_inode':d.stat().st_ino,'source_inode':p.stat().st_ino,'depfile_sha256':hashlib.sha256(depdata).hexdigest() if depdata else None,'new_delivery_module_in_depfile':b'neuron_envelope_delivery.rs' in depdata,'new_delivery_tests_in_depfile':b'neuron_envelope_delivery_tests.rs' in depdata})
rec={'observed_count':len(observed),'positive_path':positive[0],'compiler_lines':compile_lines,'source':str(src),'artifacts':items,'junit_sha256':meta['junit_sha256'],'evidence_note':'The chosen run executes the compiled test and its real controlled numerical consumer, with the separate relay binary. This list documents newly written ELF paths and available depfiles. It does not audit every transitive dependency link.'}
(out/'IDENTITIES.json').write_text(json.dumps(rec,indent=2)+'\n')
print(json.dumps(rec))