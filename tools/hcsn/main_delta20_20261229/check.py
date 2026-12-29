"""Independently tie both CPU runs to the sparse source bytes at the pinned revision."""
import sys,json,re
from pathlib import Path
from ..main_delta11_20261229.check import blob,check
from ..main_delta13_20261229.check import read,identity
from ..main_delta16_20261229.check import inventory
from ..main_delta19_20261229.check import HEAD as BASE
HEAD="1f512e1bb72564a37a508e0dd18b3516ef8dc5ef"
DOC=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta20_20261229"
MODULES=set("torch_long_duration hx_renewal theta_memory hx_readout hx_opposed analytic_target renewal_risk positive_weight_q48".split())

def run(root,results):
    n=inventory(root,read(DOC/'SOURCES.json'),BASE,HEAD,16,57)
    ci=read(DOC/'CI_TREE.json')
    check(len(ci)==len({v['filename'] for v in ci})==238,'sparse list')
    check(all(len(blob(root,v['filename'],v['sha']))==v['size'] for v in ci),'sparse bytes')
    log=(results/'input.log').read_text()
    check(len(re.findall(r'^test_.* \.\.\. ok$',log,re.M))==8 and log.strip().endswith('OK'),'inputs')
    v3=read(results/'v3.json')
    check(v3['methods']==9 and v3['all_passed'] and v3['skipped']==0 and v3['high_precision_digits']==900,'v3')
    r=read(results/'renewal/SUMMARY.json')
    check(r['all_sections_passed'] and set(r['sections'])=={'renewal_risk'},'subset')
    v=r['sections']['renewal_risk']
    f=r['input_preflight']['observed_sha256']
    y=v['result']
    check(len(f)==39 and f==y['frozen_before_sha256']==y['frozen_after_sha256'] and
        v['required_input_binding_passed'] and v['passed'] and y['passed']==y['checked']==1550,'risk')
    chosen=DOC/'SOURCES_79.json'
    pin=read(chosen)
    for k,s in {**r['source_sha256'],**f}.items():
        check(pin[k]==s,k)
    check(set(pin)<={v['filename'] for v in ci} and all(identity(root/k)==s for k,s in pin.items()),'sources')
    rem=read(DOC/'REMOTE.json')
    check(rem['input_sha']==identity(chosen) and rem['exit']==0 and rem['sources']==len(pin)==79 and
          rem['inputs']==39 and rem['all_passed'] and rem['binding'],'receipt')
    check(set(rem['parts'])==MODULES and all(z['passed'] for z in rem['parts'].values()),'eight modules')
    check(rem['parts']['torch_long_duration']['tests']==4 and
          rem['parts']['renewal_risk']['required_input_binding_passed'],'native')
    for name,count in [('renewal_risk',1550),('theta_memory',42),('analytic_target',41),('positive_weight_q48',195)]:
        check(rem['parts'][name]['checked']==count,name)
    return dict(commit=HEAD,net_paths=57,bytes=n,sparse_objects=len(ci),sparse_bytes=sum(v['size'] for v in ci),
                inputs=39,local_preflight_cases=8,local_renewal=y['checked'],local_v3=v3['methods'],
                v3_identical=v3==read(DOC/'V3.json'),remote_sections=sorted(MODULES),
                cpu_stack=rem['environment'],matches_workflow_versions=False)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2))
