"""Read-only report-to-result audit; no model data, forward or solver execution."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
report=(ROOT/'REPORT_ZH.md').read_bytes()
summary=(ROOT/'checkpoint/r18_reproduction/summary.json').read_bytes()
s=json.loads(summary);text=report.decode();section=text.split('## 8. ',1)[1].split('## 9. ',1)[0]
keys=['original','fixed_B_Jeffreys_prior','direct_m4_r128','APG4096_m4_r128','PCG_m4_r128','CE_selected']
rows=[r for r in section.splitlines() if r.startswith('| ') and not r.startswith('| 方法') and not r.startswith('| ---')]
assert len(rows)==6
checks=[]
for line,key in zip(rows,keys,strict=True):
 cells=[x.strip() for x in line.strip().strip('|').split('|')];assert len(cells)==5
 c=s['quality'][key]['C'];f=s['quality'][key]['F']
 assert [cells[1],cells[2],cells[3],cells[4]]==[str(c['hits']),f"{c['nll_row']:.7f}",str(f['hits']),f"{f['nll_row']:.7f}"],key
 checks.append({'summary_key':key,'report_method':cells[0],'C_hits':c['hits'],'F_hits':f['hits'],'C_nll_row':c['nll_row'],'F_nll_row':f['nll_row'],'C_nll_day':c['nll_day'],'F_nll_day':f['nll_day'],'all_reported_7_decimal_values_match_nll_row':True})
identities={}
for key in ('direct_m4_r128','ce_r128_s67'):
 q=s['candidate_files'][key];identities[key]={k:q[k] for k in ('candidate_sha256','changed_bit_words','changed_numeric_words','bit_only_equal_value_payload_indices','output_row_relative_l2_vs_configured_parent_F32')}
assert identities['direct_m4_r128']['changed_bit_words']==identities['direct_m4_r128']['changed_numeric_words']==677
assert identities['ce_r128_s67']['changed_bit_words']==identities['ce_r128_s67']['changed_numeric_words']==676
pcg=s['gradient_convergence']['m4_r128'];direct=s['direct_gradient_pairs']['m4_r128']['direct']
result={'schema':'hepta.wsp.report-section8-independent-audit.v1','report_sha256':hashlib.sha256(report).hexdigest(),'summary_sha256':hashlib.sha256(summary).hexdigest(),'all_six_table_rows_match':True,'table_NLL_metric':'nll_row, not nll_day','row_checks':checks,'candidate_identity_checks':identities,'PCG_changed_numeric_words_separate_from_direct':pcg['identity']['changed_f32_words'],'PCG_5630_iterations':pcg['iterations'],'PCG_regularized_objective_difference':pcg['regularized_loss_difference_from_direct'],'PCG_unregularized_MSE_difference':pcg['continuous_mse']-direct['fit_loss'],'PCG_F32_argmax_disagreements':pcg['F32_argmax_disagreements'],'costs':s['costs'],'new_process_seconds':s['elapsed_seconds'],'peak_RSS_MB_decimal':s['peak_rss_bytes']/1e6,'corrections_required':[],'clarifications_recommended':['Label the table NLL columns explicitly as per-sample averages. The original C selection criterion uses per-day NLL.','The -4.55e-13 PCG quantity is the regularized objective difference; distinguish it from the plain squared-fit MSE difference.','Direct candidate timing includes serialization/readback/rollback/forward, whereas PCG and CE optimizer timings have narrower boundaries. The derived phase also has a separate shared SVD cost.'],'new_data_or_experiment':False}
result['clarifications_resolved']={'per_sample_NLL_and_day_selection':('逐样本NLL' in section and '按日期平均' in section),'regularized_objective_explicit':'同一正则化目标差' in section,'timing_boundaries_explicit':('计时含落盘' in section and 'PCG/CE为迭代计时' in section)}
if all(result['clarifications_resolved'].values()):result['clarifications_recommended']=[]
(HERE/'section8_audit.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({'pass':True,'rows':6,'NLL_values':12,'direct_words':677,'CE_words':676,'PCG_words':pcg['identity']['changed_f32_words'],'report_sha256':result['report_sha256']}))
