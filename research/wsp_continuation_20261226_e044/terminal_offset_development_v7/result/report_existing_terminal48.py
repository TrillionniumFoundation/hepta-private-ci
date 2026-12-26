"""Present saved values; no Actor, graph, optimizer, or quality re-evaluation."""
from pathlib import Path
from fractions import Fraction as F
import csv,hashlib,io,json,zipfile
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def identity(path):return {'local_path':str(path.resolve()),**pin(path.read_bytes())}
def fmt(x):return f'{float(F(x)):.12f}'
def main():
    here=Path(__file__).resolve().parent;root=Path('/tmp/e044-terminal48-storage-r2')
    result=json.loads((root/'summary/RESULT.json').read_bytes());pipe=json.loads((root/'PIPELINE_RESULT.json').read_bytes())
    assert result['completed'] and pipe['status']=='completed'
    labels=['e6','offset_eta_0','offset_eta_1','offset_eta_original_train']
    names={'e6':'原 E6','offset_eta_0':'offset η=0','offset_eta_1':'offset η=1','offset_eta_original_train':'offset η=原 TRAIN'}
    quality=[];effects=[];csvout=io.StringIO();writer=csv.writer(csvout)
    writer.writerow(['cohort','program','mean','CVaR_0.95_loss','inclusive_calls','J','delta_mean','delta_CVaR','delta_calls','delta_J','optimal_eta','scope'])
    for cohort in ('train','selection'):
        c=result['cohorts'][cohort];base=c['pooled_metrics']['e6']
        for label in labels:
            m=c['pooled_metrics'][label];delta={k:F(m[k])-F(base[k]) for k in ('mean','cvar','calls','J')}
            quality.append('| '+cohort+' | '+names[label]+' | '+' | '.join(fmt(m[k]) for k in ('mean','cvar','calls','J'))+' | '+fmt(delta['J'])+' |')
            writer.writerow([cohort,label]+[fmt(m[k]) for k in ('mean','cvar','calls','J')]+[fmt(delta[k]) for k in ('mean','cvar','calls','J')]+[fmt(m['optimal_eta']),'already exposed development publics'])
        for label,e in c['effects'].items():
            q=e['counts'];effects.append('| '+cohort+' | '+names[label]+' | '+' | '.join(str(v) for v in (q['physical_full_action_changes'],q['changes_at_original_positive_occupancy'],q['changes_at_candidate_positive_occupancy'],e['root_changes']))+' | '+fmt(e['original_expected_changed_state_visits'])+' | '+fmt(e['candidate_expected_changed_state_visits'])+' |')
    (here/'QUALITY_COMPONENTS.csv').write_text(csvout.getvalue())
    stage=['| '+s['id']+' | '+fmt(s['child_CPU_seconds'])+' | '+fmt(s['wall_seconds'])+' | '+str(s['returncode'])+' |' for s in pipe['stage_records']]
    text=(here/'RESULTS_TEMPLATE.zh.md').read_text()
    for key,rows in [('QUALITY',quality),('EFFECT',effects),('STAGE',stage)]:text=text.replace('{{'+key+'_TABLE}}','\n'.join(rows))
    report=here/'RESULTS.zh.md';report.write_text(text)
    receipts=here/'completion_records';receipts.mkdir(exist_ok=True)
    for block in ('train_0','train_1','train_2','train_3','selection_0','selection_1'):
        with zipfile.ZipFile(root/block/'OUTPUTS.private.zip') as z:(receipts/(block+'.json')).write_bytes(z.read('RESULT.json'))
    files=[('RESULTS.zh.md',report),('QUALITY_COMPONENTS.csv',here/'QUALITY_COMPONENTS.csv'),
        ('RESULT.json',root/'summary/RESULT.json'),('PIPELINE_RESULT.json',root/'PIPELINE_RESULT.json')]
    for name in ['AUTHORITY_STORAGE_R2.json','LAUNCH_INTENT_STORAGE_R2.json','LAUNCH_TOOL_STORAGE_R2.json','TERMINAL_TOOL_STORAGE_R2.json',
        'ARCHIVE_VERIFIED_STORAGE_R2.json','LIBRARY_SAVE_STORAGE_R2.json','LIBRARY_DELIVERY_VERIFIED_STORAGE_R2.json',
        'archive_existing_terminal48.py','report_existing_terminal48.py','RESULTS_TEMPLATE.zh.md']:files.append((name,here/name))
    files += [('completion_records/'+p.name,p) for p in sorted(receipts.iterdir())]
    prefix='research/wsp_continuation_20261226_e044/terminal_offset_development_v7/result/'
    mapping={'schema':'hepta-terminal48-results-publication-map','files':[{'repository_path':prefix+n,**identity(p)} for n,p in files],
        'Library_archive':json.loads((here/'LIBRARY_DELIVERY_VERIFIED_STORAGE_R2.json').read_bytes()),
        'new_Actor_graph_fit_in_reporting':0,'private_large_raw_in_Library':True}
    mp=here/'RESULT_PUBLICATION_MAP.json';mp.write_text(json.dumps(mapping,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'report':identity(report),'map':identity(mp),'files':len(files),'new_science':0}))
if __name__=='__main__':main()
