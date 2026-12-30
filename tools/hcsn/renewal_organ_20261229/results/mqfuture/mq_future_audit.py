"""Recheck finite tests and aggregate identities without any corpus."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_future_input import b
from mq_future_test import pairs,common,counterexamples

def read(name):
    return json.loads((Path(__file__).resolve().parent/('mq_future_'+name+'.json')).read_bytes())

def audit():
    testing=dict(finite=pairs(),choices=common(),examples=counterexamples())
    b.check(read('test')==testing,'finite replay')
    common_data=read('common');local=read('local');steps=read('versions');tree=read('tree')
    n=common_data['anchors'];cases=common_data['cases'];certified=0
    for h in ('2','3','4'):
        z=common_data[h];frequencies=z['branches']['histogram']
        b.check(sum(frequencies.values())==n and
                sum(int(k)*v for k,v in frequencies.items())==z['branches']['total'],'anchors')
        b.check(z['entries']==z['entry_floor'] and z['joint_exact']==n,'fixed costs')
        certified+=z['joint_exact']
        entries=local[h]
        for label in ('together','keep_lineages'):
            m=entries[label]
            b.check(m['branches']==m['lower'] and m['entry_floor']<=m['entry_upper'],'cost bounds')
        one=entries['one']
        b.check(one['three']+one['four']==cases and one['same_branch']+
                one['move_only']+one['fixed_assignment_needs_four']==cases,'single case')
        b.check(one['non_bipartite_neighborhood']==one['four'],'mandatory fourth')
        k=entries['independent']
        b.check(k['before_request_entries']>=k['known_word_worst_entries'] and
                k['known_word_max']<=int(h),'timing')
    b.check(steps['checked_versions']==len(steps['stages'])*cases,'phases')
    total=0
    for x in steps['measurements']:
        total+=x['created']-x['released'];b.check(x['entries']==total,'differences')
    b.check(total==0,'restored')
    b.check(tree['retained_D']['flat']+tree['retained_committed']['flat']==tree['unique']*tree['edited_keys'],'distance')
    b.check(tree['route_bits']==(tree['unique']-1).bit_length(),'route length')
    for key in ('retained_D','retained_committed'):
        b.check(tree[key]['entries']<=tree[key]['flat'],'tree upper')
    return dict(synthetic=testing,common_optima=certified,versions=steps['checked_versions'],
                raw_required_for_corpus_verification=True)
if __name__=='__main__':print(json.dumps(audit(),sort_keys=True,separators=(',',':')))
