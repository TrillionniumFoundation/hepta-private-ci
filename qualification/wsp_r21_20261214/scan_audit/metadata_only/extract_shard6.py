"""Export verified result-gzip metadata, deliberately NOT a collector receipt.

No parameter archive is read, no continuation candidate is added, and no F
example, prediction or score is read. A future original collector invocation
must still bind the complete parameter archive and official runtime receipt.
"""
import gzip,hashlib,json,sys
from pathlib import Path
GZIP_SHA='1c272254a779a8b918b456494a0345f1aa2af480b40b5838f276b722ac1a2112'
RAW_SHA='1aa134fa16f3bf7beaa901c5ed2e9e8c0e047a50354ebdc12053232379db466e'
SOURCE_SHA='d174d20fbf22b3d938c403669cdf3ba6c0ba5bdbd61d88f00199850fc5edba5b'
def sha(b):return hashlib.sha256(b).hexdigest()
def main(gzip_path,source_path,inspect_path,output):
 b=Path(gzip_path).read_bytes();assert sha(b)==GZIP_SHA and len(b)==3523
 raw=gzip.decompress(b);assert sha(raw)==RAW_SHA and len(raw)==12514
 data=json.loads(raw);source=Path(source_path).read_bytes();assert sha(source)==SOURCE_SHA
 inspect_raw=Path(inspect_path).read_bytes();receipt=json.loads(inspect_raw)['result']
 assert receipt['state']=='COLLECTED' and receipt['intent']['source_sha256']==SOURCE_SHA
 assert data['shard']['index']==6 and data['shard']['phase']=='C-only' and data['shard']['F_predictions_evaluated'] is False
 assert data['device']['device']=='cuda' and data['device']['name']=='Tesla T4'
 assert data['complete'] and data['original_unchanged'] and not data['full_study_complete']
 assert len(data['candidates'])==8
 rows=[]
 for c in data['candidates']:
  v=c['validation'];assert v['new']['n']==2569 and v['old']['n']==1000
  rows.append({'key':c['key'],'learning_rate':c['lr'],'steps':c['steps'],'changed_parameters':c['changed'],
   'C_new':{k:v['new'][k] for k in ('n','em_base','em_child','fixed','broken','token_acc_base','token_acc_child')},
   'C_old':{k:v['old'][k] for k in ('n','em_base','em_child','fixed','broken','token_acc_base','token_acc_child')},
   'C_gain_points':v['gain_points'],'C_clean_points':v['clean_points'],'C_joint_points':v['joint_points'],
   'reported_candidate_params_sha256':c['params_sha256'],'C_prediction_sha256':c['validation_prediction_sha256']})
 result={'schema':'hepta.wsp.scan-shard-result-metadata-only.v1','status':'RAW_RESULT_GZIP_VERIFIED_NOT_COLLECTOR_EXPORT',
  'source_sha256':SOURCE_SHA,'source_bytes':len(source),'upstream_source_commit':data['source_commit'],
  'result_gzip_sha256':GZIP_SHA,'result_gzip_bytes':len(b),'decompressed_raw_json_sha256':RAW_SHA,'decompressed_raw_json_bytes':len(raw),
  'official_inspect_bytes_sha256':sha(inspect_raw),'observed_state_in_inspect':'COLLECTED',
  'device':data['device'],'shard':data['shard'],'wall_seconds_reported':data['wall_seconds'],'C_candidates':rows,
  'reported_parameter_archive':{'sha256':data['parameter_artifact']['sha256'],'bytes':data['parameter_artifact']['bytes'],'public_benchmark_only':data['parameter_artifact']['public_benchmark_only'],'full_archive_verified_by_this_export':False},
  'collector_redact_executed':False,'eligible_for_continuation':False,'eligible_for_selection_freeze':False,
  'C_count_added_to_verified_continuation':0,'selection_frozen':False,'F_examples_read':False,'F_predictions_evaluated':False,
  'new_training_jobs':0,'new_parameter_or_hyperparameter_selection':False,
  'limitation':'Metadata extracted from the SHA-verified complete C-only gzip. It does not replace original collect_colab.py checking the complete params archive with the official inspect receipt, does not enter the 64-candidate freeze and provides no F result.'}
 out=Path(output);encoded=(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
 assert not out.exists() or out.read_bytes()==encoded
 out.write_bytes(encoded);print(json.dumps({'bytes':len(encoded),'sha256':sha(encoded),'C_rows':len(rows),'collector_equivalent':False}))
if __name__=='__main__':main(*sys.argv[1:])
