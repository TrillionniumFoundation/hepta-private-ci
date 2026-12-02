"""Create one public qualification asset; no model import or forward."""
from pathlib import Path
import ast,gzip,hashlib,json,os,zipfile,time
R=Path('/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-methods-recovery-20261202-v1')
S=R/'single_row_qualification_v1'
W=Path('/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-rule-data-cost-h-v1/work')
WEIGHTS={"base":{"path":"weights/base.npz","bytes":4612300,"sha256":"0962af1cef27ac32b119f8a858a7e9fc6061d45a01ca7e4c1f97a71e0ea719e6","canonical_sha256":"64a68cce87324d1ad44388a73ebad0a54dac9d536bd78ecfdd33e4623eb44662","source":"/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-rule-data-cost-h-v1/work/public/weights/instances/p6ce8ad67/model.npz"},"published":{"path":"weights/published.npz","bytes":4612300,"sha256":"ff813b2d2e245706129f855970dcb7317a2a2d2476a9efd32f8be99aa9348bf8","canonical_sha256":"43fc68d6d913bc60d917c665a59833b529231fd4cd284cbd3036477d5116f9ad","source":"/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-rule-data-cost-h-v1/work/public/weights/session_finals/s2502912e3f1b2c04/model.npz"},"original_bc":{"path":"weights/original_bc.npz","bytes":4612300,"sha256":"20d020f2809462a72abd8d24b2286beeb08d74fe8fe680d1725efa25a295006e","canonical_sha256":"39e6c0d1d94c85ae55ae400631e2b6be8b393828d4ea5da672c996d2d92bd481","source":"/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-methods-recovery-20261202-v1/original01_recovery_v1/artifacts/science/SELECTED_MODEL.npz"},"same_rule_bc":{"path":"weights/same_rule_bc.npz","bytes":4612300,"sha256":"7bd091063190abfcd6abc58ee9068a9b8d7d36a52912acf105cac0ec971cfd6b","canonical_sha256":"7cbe58ff5fad805e58a86dcb1a1d3b36fbe96d26269ebface98e8526b8edac36","source":"/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-babyai-train04-hcpu-v1/work/output/SELECTED_MODEL.npz"},"gauge":{"path":"weights/gauge.npz","bytes":4612300,"sha256":"c5a6bf071e0227244b049c2a796ea0725c9c3091714cc4fcb82de230f97561ce","canonical_sha256":"c48cf992e7a73c0fe4aa76234aac32ce620353c3c46bdacd8f1f0b970234a23f","source":"/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-babyai-gauge-v1/qualify/GAUGE_ONLY_MODEL.npz"},"fc":{"path":"weights/fc.npz","bytes":4235632,"sha256":"7d62914c2cdad4829c859eaf8a1b268074c6f2f3dd9173021bf1cd950b3c2f86","canonical_sha256":"05c6a0aa7498a033dbdc172c95b96f1632f403bad9017898d0e2daa61ce464f6","source":"/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-babyai-gauge-v1/epsilon_profile_v1/fc_only_ablation_v1/execution_v1/CANDIDATE_F32_IDENTICAL_COPY.npz"}}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def put(p,raw):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==raw
started=time.perf_counter();cpu=time.process_time()
stage=S/'input_staging_v1';stage.mkdir()
source=R/'independent_original_replications_v1'/'source'/'sources_f1.json.gz'
compressed=source.read_bytes();assert sha(compressed)=='678465321f6aa9cd9c2960b8656e138dde5805c694f0df278d259bac84ec8b76'
old=json.loads(gzip.decompress(compressed));files={}
for name,text in old.items():
 if name.startswith('official/'):
  assert '..' not in Path(name).parts and not Path(name).is_absolute();files[name]=text.encode()
original=json.loads((W/'PROTOCOL.json').read_bytes())
assert sha((W/'PROTOCOL.json').read_bytes())=='6954e9466ab2f0811ba60bba6300493a6ac1cc7540dac6c5ccfd89f18f4c2fa9'
for name,expected in original['official_source_pins'].items():assert sha(files['official/'+name])==expected
for key,item in WEIGHTS.items():
 raw=Path(item['source']).read_bytes();assert len(raw)==item['bytes'] and sha(raw)==item['sha256'],key
 files[item['path']]=raw
for name,source,expected in [
 ('evidence.npz',W/'public/weights/instances/p6ce8ad67/evidence.npz','d2f35c78ca8d14202f1e81a8ffc660abfb2b78807dad6d6e6d2cf211d306dd96'),
 ('forward.py',W/'public/weights/instances/p6ce8ad67/forward.py','985e5df1a931c3329612be73c7616bb8c4b613bdf8227d6d810822efd34ff6cf'),
 ('SIX_SELECTION_LINEAGE.json',R/'six_family_lineage_v1/SIX_SELECTION_LINEAGE.json','502e8e46e9ea95e33ddb23d35c38375bebc9bd639102c749837c0d98731dc423')]:
 raw=source.read_bytes();assert sha(raw)==expected;files[name]=raw
for name in ['qualifier.py','rowwise_engine.py','synthetic_controls.py','QUALIFICATION_PROTOCOL.json','ENDPOINTS.json','EXPECTED_RUNTIME.json']:
 raw=(S/name).read_bytes()
 if name.endswith('.py'):ast.parse(raw)
 files[name]=raw
files['ORIGINAL_TRAINING_PROTOCOL.json']=(W/'PROTOCOL.json').read_bytes()
manifest={'schema':'hepta.babyai.single-row.input-manifest.v1','public_inputs_only':True,'new_optimizer_steps':0,'new_model_forward_calls':0,'new_final_worlds':0,'files':{k:{'bytes':len(v),'sha256':sha(v)} for k,v in sorted(files.items())}}
manifest_raw=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
files['INPUT_MANIFEST.json']=manifest_raw
assert sum(map(len,files.values()))<=67108864
for name,raw in files.items():put(stage/name,raw)
asset=S/'QUALIFICATION_INPUTS.zip'
with zipfile.ZipFile(asset,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for name,raw in sorted(files.items()):
  info=zipfile.ZipInfo(name,date_time=(2026,12,2,0,0,0));info.external_attr=0o100600<<16
  z.writestr(info,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
assert asset.stat().st_size<=67108864
with zipfile.ZipFile(asset) as z:
 assert z.testzip() is None and set(z.namelist())==set(files)
 for name,raw in files.items():assert z.read(name)==raw
put(S/'INPUT_MANIFEST.json',manifest_raw)
driver=(S/'driver.template.py').read_text().replace('__INPUT_BYTES__',str(asset.stat().st_size)).replace('__INPUT_SHA256__',sha(asset.read_bytes())).replace('__INPUT_MANIFEST_SHA256__',sha(manifest_raw))
ast.parse(driver);assert len(driver.encode())<=262144
put(S/'driver.py',driver.encode())
manifest={'schema':'hepta.babyai.single-row.source-manifest.v1','input_assets':[{'path':str(asset),'bytes':asset.stat().st_size,'sha256':sha(asset.read_bytes()),'remote_path':'/content/hepta_wsp3fa_single_row_qualification_20261202_v1__inputs.zip'}],'remote_input_prefix':'/content/hepta_wsp3fa_single_row_qualification_20261202_v1__','runtime_anchor':'/content/hepta_wsp3fa_single_row_qualification_20261202_v1__runtime_identity.json','arms':[{'task_key':'wsp3fa-babyai-single-row-qualification-20261202-v1','driver':{'path':str(S/'driver.py'),'bytes':len(driver.encode()),'sha256':sha(driver.encode())},'artifact':'QUALIFICATION_EVIDENCE.zip','extra_artifact':'PACK_RECEIPT.json'}],'input_manifest_sha256':sha(manifest_raw),'run_code_cap_bytes':262144,'control_write_bytes_cap':65536,'input_asset_experiment_cap_bytes':67108864,'input_asset_cap_origin':'New reviewed experiment budget only. Official fixed-session ContentsClient file transport is supported and unchanged; it is distinct from native code/control-message limits. Old1MiB asset budget belonged to prior experiment.'}
put(S/'SOURCE_MANIFEST.json',(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode())
receipt={'schema':'hepta.babyai.single-row.input-build.v1','CPU_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-started,'all_members_readback':True,'members':len(files),'uncompressed_bytes':sum(map(len,files.values())),'input_bytes':asset.stat().st_size,'input_sha256':sha(asset.read_bytes()),'new_model_forward_calls':0,'new_optimizer_steps':0,'new_worlds':0,'files':{name:{'bytes':(S/name).stat().st_size,'sha256':sha((S/name).read_bytes())} for name in ['driver.py','INPUT_MANIFEST.json','SOURCE_MANIFEST.json']}}
put(S/'INPUT_BUILD_RECEIPT.json',(json.dumps(receipt,indent=2,sort_keys=True)+'\n').encode());print(json.dumps(receipt))
