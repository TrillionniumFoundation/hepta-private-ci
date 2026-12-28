"""Local typed callbacks, denial, interrupted reads and reader recovery."""
from contextlib import closing
from pathlib import Path
import json
import tempfile
import sys
from sidecar import Stream,Blocked,strict

def require_rejected(action):
    try:
        action()
    except (Blocked,ValueError,BlockingIOError):
        return
    raise AssertionError('expected rejection')

def run(root):
    schema=json.loads(Path(__file__).with_name('schema.json').read_text())
    (root/'schema.json').write_text(json.dumps(schema))
    args=dict(source=0,user=1,generation=0)
    role=dict(args,op='grant',role='user')
    probe=dict(args,op='predict',reader=0,request=1,flags=['0'*61])
    event=dict(id=10,episode=9,flags='0'*61,action=schema['actions'][1])
    for bad in ['{"user":1,"user":2}','{"op":"a","op":"b"}']:
        require_rejected(lambda:json.loads(bad,object_pairs_hook=strict))
    with closing(Stream(root,True)) as st:
        require_rejected(lambda:Stream(root,False))
        st.handle(role)
        obs=dict(args,op='observe',events=[event])
        require_rejected(lambda:st.handle(obs))
        st.handle(dict(role,role='provider'))
        for bad in [dict(event,id=True),dict(event,flags='1'*62),dict(event,raw='x'),dict(event,action='foreign')]:
            require_rejected(lambda:st.handle(dict(obs,events=[bad])))
        # A duplicate anchor must roll back the whole batch, not terminate the source.
        require_rejected(lambda:st.handle(dict(obs,events=[event,dict(event,id=11)])))
        assert st.handle(obs)==1
        assert st.handle(obs)==0
        assert st.handle(probe)['actions']==[schema['actions'][1]]
        require_rejected(lambda:st.handle(probe))
        st.peers.ask('r0','arm','0/blocked',[0],False)
        assert st.handle(dict(role,op='retire'))[2] is False
        st.peers.stop('r0',crash=True)
    with closing(Stream(root,False)) as st:
        assert st.handle(dict(args,op='status'))[2]
        require_rejected(lambda:st.handle(dict(probe,request=2)))
        require_rejected(lambda:st.handle(role))
        st.handle(dict(role,generation=1))
        require_rejected(lambda:st.handle(dict(obs,generation=1)))
        st.handle(dict(role,generation=1,role='provider'))
        assert st.handle(dict(obs,generation=1))==1
        assert st.handle(dict(probe,generation=1))['count']==1
    schema['flags'].reverse()
    (root/'schema.json').write_text(json.dumps(schema))
    require_rejected(lambda:Stream(root,False))
    print('typed event, atomicity, grant, conflict, restart, recovery and layout checks passed')

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    with tempfile.TemporaryDirectory() as temp:
        run(Path(temp))
