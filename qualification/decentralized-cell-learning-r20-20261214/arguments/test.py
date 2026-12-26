"""Synthetic typed JSON, channel removal and prefix isolation tests. No sample export."""
from spans import canonical,visible,leaves,calls
from guard import Bound
from experiment import rules,np
from literal import unmodified,emit,Fraction

def test():
    assert tuple(leaves({'a':[1,2],'b':False}))==tuple(leaves({'b':False,'a':[1,2]}))
    for a,b in ((0,False),(1.,1),([1,2],[2,1]),({},[]),([],None),([''],[' '])):
        assert tuple(leaves({'y':a}))!=tuple(leaves({'y':b}))
    # All sentinel values below are constructed by the test.
    messages=[dict(role='user',content='Beta Omega'),dict(role='assistant',content='secret',
             tool_calls=[dict(name='synthetic',arguments={'q':1})]),dict(role='tool',content=canonical({'id':77})),
             dict(role='user',content='Sigma'),dict(role='assistant',tool_calls=[]),dict(role='user',content='End')]
    original=list(visible(messages))
    assert not original[0][1] and not original[0][2] and canonical(77) in original[1][2].values()
    labels=calls(messages)
    assert labels[1]==[] and labels[2] is None
    messages[1]['tool_calls'][0]['arguments']={'q':2}
    assert labels!=calls(messages) and original==list(visible(messages))
    messages[2]['content']=canonical({'id':99})
    new=list(visible(messages))
    assert original[0]==new[0] and original[1][2]!=new[1][2]
    guard=Bound(messages)
    guard.end=0
    stream=visible(guard)
    next(stream)
    try:next(stream)
    except RuntimeError:pass
    else:raise AssertionError('future read was not blocked')
    x=np.array([[1,2,0],[2,2,2],[3,3,3],[4,4,4],[5,2,5]],np.int32)
    m,o=rules(x,[1,2,3,4,5])
    assert o[0]==0
    for i in range(1,4):
        a,b=rules(x[:,:i],[1,2,3,4,5])
        assert a==m and b==[j for j in o if j<i]
    assert not rules(x[:2],[1,2])[1]
    assert unmodified('2RF/name') and unmodified('0Lemail')
    assert not unmodified('1ELintdigits3') and not unmodified('2RF.tagdigits3')
    spec=[(('a',),[(0,Fraction(4,5))]),(('b',),[(1,Fraction(3,5))])]
    assert emit(spec,[1,2],[0,1],1,0)==((('a',),1),(('b',),2))
    assert emit(spec,[1,2],[0,1],1,Fraction(2,3)) is None
    assert emit(spec,[1,2],[0,1],0,0) is None
    print('PASS typed JSON, assistant and future exclusion, tool ablation, scoring ties and low-support fallback')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    test()
