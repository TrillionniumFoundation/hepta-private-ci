from pathlib import Path
import json,os,subprocess,hashlib,time
root=Path('/tmp/pft_ed55cd_agentd_full_v1')
repo=root/'checkout'
out=root/'external_actual_agentd_v2';out.mkdir(exist_ok=False)
assert json.loads((root/'FULL_CRATE_CHECK_V2.json').read_text())['exit_code']==0
env=os.environ.copy();env.update(RUSTUP_TOOLCHAIN='1.96.0',GIT_TERMINAL_PROMPT='0');env['PATH']='/home/qian-qi/.cargo/bin:'+env.get('PATH','')
raw_agentd=list((root/'target_check').rglob('libcodex_hepta_agentd-*.rmeta'))
candidates=[]
agentd=[]
for p in raw_agentd:
 suffix=p.stem.split('-')[-1]
 fp=p.parent.parent/'.fingerprint'/('codex-hepta-agentd-'+suffix)/'lib-codex_hepta_agentd.json'
 candidates.append({'path':str(p),'bytes':p.stat().st_size,'library_fingerprint':str(fp),'fingerprint_exists':fp.is_file()})
 if fp.is_file():agentd.append(p)
print(json.dumps({'actual_agentd_metadata_candidates':candidates}),flush=True)
neuron=list((root/'target_check').rglob('libcodex_hepta_neuron-*.rmeta'))
assert len(agentd)==len(neuron)==1,(agentd,neuron)
deps=agentd[0].parent
assert neuron[0].parent==deps
positive="""use codex_hepta_agentd::PftVocabularyFeaturePredictionV1;
use codex_hepta_agentd::PftVocabularySameHiddenPredictionV1;
use codex_hepta_neuron::PftProducedVocabularyBaseV1;
pub fn read_pair(value: &PftVocabularySameHiddenPredictionV1)
    -> (&PftProducedVocabularyBaseV1, &PftVocabularyFeaturePredictionV1) {
    (value.base(), value.corrected())
}
"""
negative="""use codex_hepta_agentd::PftVocabularyFeaturePredictionV1;
use codex_hepta_agentd::PftVocabularySameHiddenPredictionV1;
use codex_hepta_neuron::PftProducedVocabularyBaseV1;
pub fn mix_two_evaluations(
    base: PftProducedVocabularyBaseV1,
    corrected: PftVocabularyFeaturePredictionV1,
) -> PftVocabularySameHiddenPredictionV1 {
    PftVocabularySameHiddenPredictionV1 { base, corrected }
}
"""
(out/'positive.rs').write_text(positive)
(out/'negative.rs').write_text(negative)
def identity(p):
 b=p.read_bytes();return {'path':str(p.relative_to(root)),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
results=[]
for label in ['positive','negative']:
 command=['/home/qian-qi/.cargo/bin/rustc','--edition=2024','--crate-type=lib','--emit=metadata','--crate-name=pft_actual_agentd_'+label,'-L','dependency='+str(deps),'--extern','codex_hepta_agentd='+str(agentd[0]),'--extern','codex_hepta_neuron='+str(neuron[0]),str(out/(label+'.rs')),'--out-dir',str(out)]
 t=time.monotonic()
 p=subprocess.run(command,cwd=repo/'codex-rs',env=env,capture_output=True,timeout=120)
 (out/(label+'.stdout')).write_bytes(p.stdout);(out/(label+'.stderr')).write_bytes(p.stderr)
 results.append({'label':label,'command':command,'exit_code':p.returncode,'wall_seconds':time.monotonic()-t,'source':identity(out/(label+'.rs')),'stdout':identity(out/(label+'.stdout')),'stderr':identity(out/(label+'.stderr'))})
neg=(out/'negative.stderr').read_text()
ok=results[0]['exit_code']==0 and results[1]['exit_code']!=0 and 'E0451' in neg and 'base' in neg and 'corrected' in neg and 'private' in neg
receipt={'schema':'pft.agentd.external-actual-crate-compile.v1','source_commit':'a088b487b014aac584cd6ba4098d994bde79ddb3','source_freeze_sha256':hashlib.sha256((root/'ACTUAL_BUILD_SOURCE_FREEZE_V2.json').read_bytes()).hexdigest(),'agentd_rmeta':identity(agentd[0]),'metadata_candidates':candidates,'neuron_rmeta':identity(neuron[0]),'toolchain':'1.96.0','results':results,'passed':ok,'mock_agentd_crate':False,'linking_performed':False,'numeric_fixture_repeated':False,'production_started':False}
(root/'EXTERNAL_ACTUAL_AGENTD_COMPILE.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt),flush=True);print(neg,flush=True)
assert subprocess.run(['git','status','--porcelain'],cwd=repo,env=env,capture_output=True,text=True,check=True).stdout.strip()==''
# Reproduce the earlier unsupported option without changing checkout contents.
repro=subprocess.run(['git','sparse-checkout','add','--no-cone','/docs/modules/MODULES.json'],cwd=repo,env=env,capture_output=True,timeout=30)
same=repro.stderr==(root/'15_expand_checkout.stderr').read_bytes()
note={'schema':'pft.agentd.preparation-error-reproduction.v1','exit_code':repro.returncode,'stderr_identical_to_original':same,'command':['git','sparse-checkout','add','--no-cone','/docs/modules/MODULES.json'],'explanation':'Original preparation wrapper retained stderr but not a separate git return-code receipt; 129 is confirmed by this identical-stderr reproduction, not a separately retained original process receipt.'}
(root/'PREPARATION_ERROR_REPRODUCTION.json').write_text(json.dumps(note,indent=2)+'\n')
assert repro.returncode==129 and same
raise SystemExit(0 if ok else 1)
