"""Summarize the new execution and inspect its actual small checkpoint files."""
from pathlib import Path
import hashlib,json
import numpy as np
ROOT=Path(__file__).resolve().parent
PRIVATE=ROOT.parent/'private'
SHA=lambda b:hashlib.sha256(b).hexdigest()

def tensor(raw,key):
 n=int.from_bytes(raw[:8],'little');m=json.loads(raw[8:8+n]);q=m[key];a,z=q['data_offsets']
 assert q['dtype']=='F32'
 return np.frombuffer(raw[8+n+a:8+n+z],'<f4').reshape(q['shape'])

def main():
 full=json.loads((ROOT/'reproduction_result.json').read_text())
 source=(PRIVATE/'source_adapter.safetensors').read_bytes();parent=(PRIVATE/'parent_adapter.safetensors').read_bytes()
 n=int.from_bytes(source[:8],'little');offset=8+n;m=json.loads(source[8:offset])
 key='model.scorer.3.A';lo,hi=m[key]['data_offsets']
 sf=np.frombuffer(source[offset:],'<f4');si=np.frombuffer(source[offset:],'<u4')
 with np.load(PRIVATE/'training_snapshot_4.npz',allow_pickle=False) as z:base=z['base_output_weight'].copy()
 wp=(base+tensor(parent,'model.scorer.3.B')@tensor(parent,key)).astype('float32')
 records={}
 for name,file in [('direct_m4_r128','r18_reproduced_direct_m4_r128.safetensors'),('ce_r128_s67','r18_reproduced_ce_r128_s67.safetensors')]:
  raw=(PRIVATE/file).read_bytes();cf=np.frombuffer(raw[offset:],'<f4');ci=np.frombuffer(raw[offset:],'<u4')
  changed=np.flatnonzero(ci!=si);numeric=np.flatnonzero(cf!=sf);equal=np.flatnonzero((ci!=si)&(cf==sf))
  assert len(raw)==len(source) and raw[:offset]==source[:offset]
  assert np.all((changed>=lo//4)&(changed<hi//4)) and np.isfinite(cf).all()
  delta=tensor(source,'model.scorer.3.B').astype(float)@(tensor(raw,key).astype(float)-tensor(source,key).astype(float))
  wc=(base+tensor(raw,'model.scorer.3.B')@tensor(raw,key)).astype('float32')
  relative=float(np.linalg.norm(wc.astype(float)-wp.astype(float))/np.linalg.norm(wp.astype(float)))
  r={'file':file,'provenance':'NEW_FAITHFUL_R18_REPRODUCTION_ACTUAL_FILE; same hash as the frozen historical candidate',
      'source_sha256':SHA(source),'candidate_sha256':SHA(raw),'file_bytes':len(raw),
      'header_bytes':n,'header_plus_prefix_sha256':SHA(source[:offset]),'payload_offset':offset,
      'header_unchanged':True,'payload_dtype':'F32','payload_words':len(sf),
      'source_payload_sha256':SHA(source[offset:]),'candidate_payload_sha256':SHA(raw[offset:]),
      'allowed_tensor':key,'allowed_shape':m[key]['shape'],
      'allowed_payload_word_start':lo//4,'allowed_payload_word_stop_exclusive':hi//4,
      'allowed_file_byte_start':offset+lo,'allowed_file_byte_stop_exclusive':offset+hi,
      'changed_bit_words':len(changed),'changed_numeric_words':len(numeric),
      'changed_payload_word_indices':changed.tolist(),'bit_only_equal_value_payload_indices':equal.tolist(),
      'protected_words_exact':True,'all_candidate_words_finite':True,
      'effective_delta_norm_F64_from_source':float(np.linalg.norm(delta)),
      'nominal_effective_radius':128.,'profile_reference':'F32 effective output row relative to configured parent',
      'output_row_relative_l2_vs_configured_parent_F32':relative,'profile_per_layer_limit':0.005,
      'passes_profile_output_row_norm':relative<=0.005,'production_eligible':False,
      'rollback_expected_full_sha256':SHA(source)}
  records[name]=r
  (PRIVATE/(name+'_preview_manifest.json')).write_text(json.dumps(r,indent=2)+'\n')
 (ROOT/'candidate_metadata.json').write_text(json.dumps({'schema':'hepta.wsp.r18-reproduced-candidates.v1','candidates':records},indent=2)+'\n')
 metrics={}
 for name,parts in full['quality'].items():
  metrics[name]={}
  for part,val in parts.items():
   keys=('input_rows','valid_labels','missing_labels','n','hits','accuracy','nll_row','nll_day','brier','prediction_counts_valid')
   metrics[name][part]={k:val[k] for k in keys if k in val}
 summary={k:full[k] for k in ['schema','complete','source_sha256','base_sha256','settlement_sha256','environment','scope','stages','cache','gradient_convergence','direct_gradient_pairs','CE_convergence','costs','source_adapter_unchanged','base_metadata_unchanged','elapsed_seconds','peak_rss_bytes','observations']}
 summary['quality']=metrics
 summary['candidate_files']={k:{a:b for a,b in v.items() if a!='changed_payload_word_indices'} for k,v in records.items()}
 (ROOT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
 print(json.dumps({'quality':metrics,'direct_gradient_pairs':full['direct_gradient_pairs'],'candidates':summary['candidate_files']},indent=2))

if __name__=='__main__':main()
