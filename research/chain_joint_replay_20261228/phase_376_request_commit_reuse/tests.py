"""Examples mutate only in-memory copies. No native invocation."""
from pathlib import Path
from runpy import run_path
from copy import deepcopy
v=run_path(str(Path(__file__).resolve().with_name('verify.py')))
base=v['load']()
check=v['check']
report=v['review'](base)
check(len(report)==12,'positive')
tested=[]
def invalid(label,fn):
    d=deepcopy(base)
    fn(d)
    for z in (d,d['reference']):z['trace_sha256']=v['sha'](z['trace'])
    try:v['review'](d)
    except ValueError:
        tested.append(label)
        return
    raise RuntimeError(label)
def change(label,a,b,ref=False):
    def apply(d):
        if ref:d=d['reference']
        check(a in d['trace'],'missing marker '+a)
        d['trace']=d['trace'].replace(a,b,1)
    invalid(label,apply)
invalid('wrong native exit',lambda d:d['receipt'].update(code=13))
invalid('wrong image after run',lambda d:d['after'].update(image=''))
invalid('another selector',lambda d:d['freeze']['argv'].append('another'))
invalid('no runtime opt-in',lambda d:d['freeze'].update(environment={}))
invalid('unexpected source',lambda d:d['modified'].update({v['TEST']:d['modified'][v['TEST']]+' '}))
invalid('unmatched linked libraries',lambda d:d['build'].update(profile_match=False))
invalid('unexpected candidate',lambda d:d.update(standalone_dir=''))
invalid('isolated program identity',lambda d:d['units']['post'].update(candidate='not pinned'))
invalid('isolated order',lambda d:d['units']['results'][1].update(position=3))
invalid('different volume profile',lambda d:d['freeze'].update(device='missing'))
invalid('different Cargo profile',lambda d:d['build'].update(compiler='other'))
def change_log(d):
    case=next(log for log in d['logs']if log['log']=='candidate-test.log')
    case['text']=case['text'].replace('points=6 counts=2','points=7 counts=2')
invalid('wrong cumulative statement runs',change_log)
change('lost event','overflow=0','overflow=1')
change('lost thread','excess_threads=0','excess_threads=1')
change('sequence','sequence=6 stage=client_reply_header','sequence=9 stage=client_reply_header',True)
change('wrong reference outcome','stage=client_exchange outcome=io','stage=client_exchange outcome=ok',True)
change('deadline arithmetic','remaining_ns=Some(199734438)','remaining_ns=Some(1)',True)
change('wrong reference marker','test result: FAILED.', 'RS46_LOOPBACK {} test result: FAILED.',True)
print('OK matched data and',len(tested),'synthetic checker cases.')
