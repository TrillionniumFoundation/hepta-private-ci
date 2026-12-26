"""All messages and tokens below are synthetic. No training data are printed."""
from gate import *
sys.path.insert(0,str(R/'arrays'))
from relations import stream,graph
from reader import covered

def test():
    # An error payload and a literal token from an unlisted JSON property both enter the old reader.
    old=[dict(role='tool',content=json.dumps({'private_key':'x7'}),error=True),dict(role='user',content='a')]
    assert json.dumps('x7') in next(visible(old))[2].values()
    assert not next(visible(old[1:]))[2]
    # An owner change leaves the old order available for the next account's payment method.
    tool=lambda x:dict(role='tool',content=json.dumps(x))
    old=[tool(dict(order_id='o',status='delivered',items=[dict(item_id='it',product_id='p',name='toy',options={},price=1)],
                   payment_history=[],user_id='a')),
         tool(dict(orders=[],payment_methods={'q':dict(id='q',source='s')},user_id='b')),
         dict(role='user',content='x')]
    assert covered(graph(next(stream(old))),dict(item_ids=['it'],order_id='o',payment_method_id='q'))
    event=object()
    assert authorized({},event,None) is None
    assert authorized({},event,Permission(object(),True,SCOPE)) is None
    assert authorized({},event,Permission(event,False,SCOPE)) is None
    assert authorized({'role':'tool'},event,Permission(event,True,SCOPE)) is None
    assert authorized({'role':'user'},event,Permission(event,True,frozenset())) is None
    t=TOOLS.index('find_user_id_by_name_zip')
    a=Permission(event,True,SCOPE)
    user=dict(role='user',content='Gamma Delta 00000')
    _,slots=authorized(user,event,a)
    rank={(t,s):[(Fraction(9,10),10,k)for k in slots[t,s]]for s in SCHEMAS[t]}
    raw=np.eye(len(TOOLS))[t]
    proposal=propose(raw,rank,slots)
    assert proposal and all(v in slots[t,p[0]].values()for p,v in proposal[1])
    for s in SCHEMAS[t]:
        grant=Permission(event,True,SCOPE-{(t,s)})
        assert propose(raw,rank,authorized(user,event,grant)[1]) is None
    raw[0]=np.nan
    assert not propose(raw,rank,slots)
    stream1=features([dict(role='tool',content='Zeta'),user,dict(role='assistant',content='O')])
    stream2=features([user])
    v1,t1=next(stream1);v2,t2=next(stream2)
    assert np.array_equal(v1,v2) and t1==t2
    ok=[(i%4,'exact',{'joint':.5})for i in range(20)]
    assert calibrate(ok,'joint')==0
    assert calibrate(ok[:-1],'joint')==21
    assert calibrate([(0,l,s)for _,l,s in ok],'joint')==21
    assert calibrate(ok+[(1,'waiting',{'joint':.1})]*2,'joint')==3
    print('PASS old-reader counterexamples, event scope, partial grants, role invariance and threshold edge cases')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    test()
