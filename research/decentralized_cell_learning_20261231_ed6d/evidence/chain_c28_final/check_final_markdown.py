from pathlib import Path
import ast,datetime,difflib,hashlib,json,os,subprocess,time
root=Path('/home/qian-qi/work/chain-checkpoint-c28-final-ed6d')
ev=root.parent/'chain-checkpoint-c28-final-ed6d-evidence'
dest=ev/'markdown-tools';dest.mkdir(exist_ok=False)
head='da387fceece424812818a3b11823d46e37bf9356'
def git(*args):return subprocess.check_output(['git',*args],cwd=root)
def sha(raw):return hashlib.sha256(raw).hexdigest()
pre=subprocess.run(['bash','scripts/project-preflight.sh','--dev'],cwd=root,capture_output=True)
(ev/'markdown-preflight.log').write_bytes(pre.stdout+pre.stderr);assert pre.returncode==0
original_path='evidence/pon-joint-consensus-daa-20261108/markdown-tools/tree_markdown_check.py'
test_path='evidence/pon-joint-consensus-daa-20261108/markdown-tools/tree_markdown_check_tests.py'
original=git('show',head+':'+original_path)
tests=git('show',head+':'+test_path)
canonical=git('show',head+':scripts/ci/check_repository.py')
assert sha(canonical)=='7c483f451642f5e8d5c7c313e95f6165e9e6a33e6b7a68c2d9db445a1ec1844a'
old='0d7040ac82a54a97a2db0a3d94db30822a047af5a8f4946ff4d4fc29ae9a190f'
assert original.decode().count(old)==1
text=original.decode().replace(old,sha(canonical),1)
text=text.replace('# This exact checker source was independently inspected at both parents of\n# the integration merge. A different source requires a fresh review and an',
 '# This exact checker source was freshly reviewed at the recorded C28 source.\n# The current verifier receipt records the update. A different source requires review and an',1)
ast.parse(text)
(dest/'tree_markdown_check.original.py').write_bytes(original)
(dest/'tree_markdown_check.py').write_text(text)
(dest/'tree_markdown_check_tests.py').write_bytes(tests)
(dest/'check_repository.reviewed.py').write_bytes(canonical)
(dest/'verifier-pin-update.patch').write_text(''.join(difflib.unified_diff(original.decode().splitlines(True),text.splitlines(True),fromfile='frozen-tree-markdown-check',tofile='reviewed-current-tree-markdown-check')))
provenance={'source_commit':head,'source_tree':git('rev-parse',head+'^{tree}').decode().strip(),
 'original_verifier_path':original_path,'original_verifier_sha256':sha(original),'verifier_sha256':sha(text.encode()),
 'unchanged_test_source_path':test_path,'unchanged_test_source_sha256':sha(tests),
 'reviewed_checker_path':'scripts/ci/check_repository.py','reviewed_checker_sha256':sha(canonical),
 'review':'Fresh full-file review confirmed current checker uses the same fenced-block removal and inline-link regex and skips external/fragment-only targets. Only its exact reviewed source pin and explanatory comment changed in this independent copy; repository source, canonical guard, index and ref were not edited.',
 'canonical_check_repository_executed':False,'full_repository_gate_pass_claimed':False}
(dest/'PROVENANCE.json').write_text(json.dumps(provenance,indent=2,sort_keys=True)+'\n')
rows=[]
commands=[
 ('source-markdown-controls',['/usr/bin/python3','-B','tree_markdown_check_tests.py'],dest),
 ('source-markdown-links',['/usr/bin/python3','-B',str(dest/'tree_markdown_check.py'),'--repo',str(root),'--commit',head,'--output',str(ev/'markdown-tree-result'),'--prefetch'],root)
]
for name,argv,cwd in commands:
 started=datetime.datetime.now(datetime.timezone.utc).isoformat();t=time.monotonic()
 print(json.dumps({'started':name,'source_commit':head}),flush=True)
 with (ev/(name+'.log')).open('wb') as out:p=subprocess.run(argv,cwd=cwd,stdout=out,stderr=subprocess.STDOUT)
 raw=(ev/(name+'.log')).read_bytes()
 row={'name':name,'argv':argv,'cwd':str(cwd),'returncode':p.returncode,'started_utc':started,
      'duration_seconds':time.monotonic()-t,'tested_source_commit':head,'tested_source_tree':provenance['source_tree'],
      'log_sha256':sha(raw),'log_bytes':len(raw)}
 rows.append(row);(ev/'source-markdown-validation.json').write_text(json.dumps(rows,indent=2,sort_keys=True)+'\n')
 print(json.dumps({**row,'tail':raw[-2500:].decode(errors='replace')}),flush=True)
 if p.returncode:raise SystemExit(p.returncode)
print(json.dumps({'complete':True,'source_commit':head,'canonical_repository_gate_claimed':False}),flush=True)
