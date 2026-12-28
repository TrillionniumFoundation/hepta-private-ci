"""All test inputs are synthetic. No scenario data or JSON fields are printed."""
from sets import *

def test():
    entry=lambda key:dict(item_id=key,name='toy',product_id=key,price=2.,options={})
    swap=lambda k:dict(item_id=k,price=3.,options={},available=True)
    tool=lambda x:dict(role='tool',content=json.dumps(x))
    user=dict(role='user',content='pair')
    msgs=[user,dict(role='assistant'),tool(dict(order_id='q',items=[entry('a'),entry('b')],status='pending',
        payment_history=[dict(payment_method_id='p')])),tool(dict(product_id='a',variants={'u':swap('u')})),
        tool(dict(product_id='b',variants={'v':swap('v')})),user]
    barrier=Bound(msgs)
    barrier.end=0
    g=stream(barrier);assert not next(g).orders
    try:next(g)
    except RuntimeError:pass
    else:raise AssertionError('future')
    barrier.end=5
    snapshot=list(stream(barrier))[-1]
    g=graph(snapshot)
    y=dict(order_id='q',payment_method_id='p',item_ids=['a','b'],new_item_ids=['u','v'])
    assert covered(g,y)
    paired=dict(y,item_ids=['b','a'],new_item_ids=['v','u'])
    assert measures(y,paired)['pairs'] and not measures(y,paired)['exact']
    crossed=dict(y,new_item_ids=['v','u'])
    assert measures(y,crossed)['bags'] and not measures(y,crossed)['pairs']
    assert not covered(g,crossed)
    dup=dict(y,item_ids=['a','a'],new_item_ids=['u','u'])
    assert not covered(g,dup)
    assert not covered(g,dict(y,item_ids=[]))
    model=fit([0],[g],[y])
    assert model and propose(model,g)==y
    assert propose(model,[]) is None
    assert not propose(model,graph(list(stream(msgs[:3]+[user]))[-1]))
    # A held-out label cannot change the training support, length or weights.
    z=fit([0],[g,[]],[y,dict(y,new_item_ids=[])])
    assert z[:2]==model[:2] and all(np.array_equal(w,z[2][role])for role,w in model[2].items())
    assert len(list(subsets(4)))==15 and len(list(subsets(9)))==10
    pool=generate(snapshot,g,True)
    assert len(pool)==3
    plan=learn_sets([0],[g],[y],lambda i,t:pool,model)
    assert infer(model,plan,g,pool,'both')==y
    a,b=centered([[1,3],[2,5]],[1,0])
    assert np.allclose(a.sum(0),0) and np.allclose(b.sum(),0)
    print('PASS prefix barrier, held-out mutation, pair crossing, duplicate capacity, order, empty graph')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    test()
