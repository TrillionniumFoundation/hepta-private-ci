"""Synthetic receipt fixtures exercise evaluator guards; no real-source claim."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import numpy as np
from evaluate import load_replay,sha_file,PROTOCOL_SHA

def main():
 with tempfile.TemporaryDirectory() as temporary:
  root=Path(temporary);capture=root/'capture';capture.mkdir()
  protocol={'capture_dir':str(capture),'collector_sha256':'c'*64,'models_frozen_before_cutoff':{}}
  freeze={'protocol_sha256':PROTOCOL_SHA,'cutoff_after_protocol_durable_write':True,'observer_outcome_values_decoded_or_used':False,'observer_sequence_exclusive_cutoff':10,'freeze_monotonic_ns':100}
  (root/'freeze_receipt.json').write_text(json.dumps(freeze))
  raw=np.zeros((3,16));raw[:,0]=1;raw[:,8:12]=[60,100,1073741824,0];raw[:,12:]=1
  d={'features_raw':raw,'feature_mask':np.ones((3,16),bool),'duration_ms':np.array([1000.,2000.,np.nan]),'log_duration':np.array([np.log(2),np.log(3),np.nan]),'exit_nonzero':np.array([0,1,-1],np.int8),
   'duration_mask':np.array([1,1,0],bool),'exit_nonzero_mask':np.array([1,1,0],bool),'primary_indices':np.array([0,1]),'new_group_indices':np.array([1]),'request_group_id':np.array(['a'*64,'b'*64,'c'*64],dtype='S64'),'execution_id':np.array(['1'*64,'2'*64,'3'*64],dtype='S64'),
   'input_valid':np.ones(3,bool),'observer_candidate':np.ones(3,bool),'measurement_mask':np.array([1,1,0],bool),'start_sequence':np.array([11,12,13]),'first_terminal_presence_sequence':np.array([15,16,-1]),'label_sequence':np.array([17,18,-1]),'start_observed_monotonic_ns':np.array([110,120,130]),'label_observed_monotonic_ns':np.array([170,180,-1]),
   'historical_train_group_overlap':np.array([1,0,0],bool),'historical_development_group_overlap':np.zeros(3,bool),'prefreeze_observer_group_overlap':np.zeros(3,bool),'historical_train_or_development_execution_overlap':np.zeros(3,bool),'historical_test_overlap':np.full(3,-1,np.int8),'disposition':np.array(['normal_zero_exit','normal_nonzero_exit','label_not_observed_by_horizon'],dtype='S64')}
  def run(values,gap=True,predictions=0):
   summary={'observer_script_sha256':'c'*64,'models_run':0,'actual_predictions_made':predictions,'events_sha256':'d'*64,'gap_free_duration_complete':gap};(capture/'summary.json').write_text(json.dumps(summary))
   path=root/'fixture.npz';np.savez_compressed(path,**values);ds=sha_file(path);rows=len(values['duration_ms']);count=len(values['primary_indices'])
   manifest={'dataset_sha256':ds,'protocol_sha256':PROTOCOL_SHA,'freeze_receipt_sha256':sha_file(root/'freeze_receipt.json'),'source_capture_summary_sha256':sha_file(capture/'summary.json'),'source_events_sha256':'d'*64,'capture_gap_free_duration_complete':gap,'models_frozen_before_cutoff':{},'old_worker_test_arrays_or_labels_accessed':False,'weights_or_normalizers_fit':False,'model_predictions_made':0,'rows':rows,'primary_labeled_executions':count}
   verification={'dataset_sha256':ds,'verified':True,'old_worker_test_read':False,'models_run':0,'rows':rows,'primary_labeled_executions':count}
   path.with_suffix('.manifest.json').write_text(json.dumps(manifest));path.with_suffix('.verification.json').write_text(json.dumps(verification))
   args=SimpleNamespace(dataset=str(path),dataset_sha256=ds,manifest_sha256=sha_file(path.with_suffix('.manifest.json')),verification_sha256=sha_file(path.with_suffix('.verification.json')))
   return load_replay(args,protocol)
  run(d);checks=['valid_fixture_accepted']
  for name,edit in [('prefreeze_start',lambda x:x['start_sequence'].__setitem__(0,10)),('unknown_label_in_primary',lambda x:x['exit_nonzero'].__setitem__(0,-1)),('old_group_in_new_cohort',lambda x:x.__setitem__('new_group_indices',np.array([0,1]))),('label_before_presence',lambda x:x['label_sequence'].__setitem__(0,14))]:
   altered=copy.deepcopy(d);edit(altered)
   try:run(altered);raise AssertionError('invalid fixture accepted '+name)
   except ValueError:checks.append(name+'_rejected')
  try:run(d,predictions=1);raise AssertionError('online source accepted')
  except ValueError:checks.append('prediction_in_capture_rejected')
  empty=copy.deepcopy(d);empty['duration_mask'][:]=False;empty['exit_nonzero_mask'][:]=False;empty['primary_indices']=np.empty(0,np.int64);empty['new_group_indices']=np.empty(0,np.int64)
  run(empty,gap=False);checks.append('source_gap_requires_empty_scoring_mask')
 report={'passed':True,'synthetic_receipt_fixtures_only':True,'real_source_verification_claim':False,'future_data_read':False,'checks':checks,'evaluator_sha256':sha_file(Path(__file__).with_name('evaluate.py'))}
 Path(__file__).with_name('mask_qualification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':main()
