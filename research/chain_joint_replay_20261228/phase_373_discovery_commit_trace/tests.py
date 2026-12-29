"""Synthetic fixtures test the checker only. Never run a native test here."""
from pathlib import Path
from runpy import run_path
from copy import deepcopy
v=run_path(str(Path(__file__).resolve().with_name('verify.py')))
base=v['load']()
check=v['check']
report=v['review'](base)
check(len(report)==4,'baseline')
tested=[]
def invalid(label,fn):
    d=deepcopy(base)
    fn(d)
    d['trace_sha256']=v['sha'](d['trace'])
    try:v['review'](d)
    except ValueError as e:
        tested.append(label)
        return
    raise RuntimeError(label)
def change(label,a,b):
    def apply(d):
        check(a in d['trace'],'missing test marker '+a)
        d['trace']=d['trace'].replace(a,b,1)
    invalid(label,apply)
invalid('wrong native exit',lambda d:d['receipt'].update(code=0))
invalid('wrong image after run',lambda d:d['after'].update(image=''))
invalid('another selector',lambda d:d['freeze']['argv'].append('another'))
invalid('no runtime opt-in',lambda d:d['freeze'].update(environment={}))
invalid('unexpected source',lambda d:d['modified'].update({v['TEST']:d['modified'][v['TEST']]+' '}))
invalid('unmatched linked libraries',lambda d:d['build'].update(profile_match=False))
change('lost event','overflow=0','overflow=1')
change('lost thread','excess_threads=0','excess_threads=1')
change('sequence','sequence=6 stage=client_reply_header','sequence=9 stage=client_reply_header')
change('client outcome','stage=client_exchange outcome=io','stage=client_exchange outcome=ok')
change('client error','stage=client_reply_header outcome=io','stage=client_reply_header outcome=ok')
change('deadline arithmetic','remaining_ns=Some(199734438)','remaining_ns=Some(1)')
change('announcement commit','stage=directory_write_commit outcome=ok','stage=directory_write_commit outcome=io')
change('visibility','stage=directory_readback_commit outcome=ok','stage=directory_readback_commit outcome=io')
change('response','stage=server_final_write outcome=ok','stage=server_final_write outcome=io')
change('completion marker','test result: FAILED.', 'RS46_LOOPBACK {} test result: FAILED.')
print('OK one reference transcript and',len(tested),'synthetic checker cases.')
