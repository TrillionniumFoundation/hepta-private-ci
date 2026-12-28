"""Check the published receipt matrix and repeat every SDK and worker transaction."""
import json,statistics,subprocess,sys
from compact import D,need

def verify():
    z=json.loads((D/'RESULT.json').read_text())
    notes=z['receipts']
    need(len(notes)==7 and z['matched_views']==18,'matrix')
    for step in z['steps']:
        q=notes[step['name']]
        need(len(q)==3 and len({r['mark'] for r in q})==1,'agreement')
        for r in q:
            need(r['audit']=='complete' and r['revision']==step['rev'] and r['live_rows']==step['active'],
                 'synchronized state')
            need(r['withdrawn_ids_in_metadata']==r['withdrawn_decisions_present']==r['missing_groups']==0,
                 'residue')
    n=notes['after_exit_before_recovery']
    need([r['audit'] for r in n]==['complete','old_mark','missing_live_group'],'negative controls')
    need([r['withdrawn_decisions_present'] for r in n]==[0,4,0],'retention')
    need(notes['all_retired']==notes['cold_empty'],'restart changed inventory')
    flags=['-S'] if sys.flags.no_site else []
    subprocess.run([sys.executable,'-B',*flags,'experiment.py'],cwd=D,check=True)
    samples=json.loads((D/'TIMING.json').read_text())
    need(len(samples)==5,'timing sample')
    print('ok 21 receipts with two distinct partial failure states')
    print('recorded elapsed median ms',statistics.median(t['elapsed_ns'] for t in samples)/1e6)
if __name__=='__main__':verify()
