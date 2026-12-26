from fractions import Fraction
def recall(matrix):
    assert len(matrix)==10 and all(len(r)==10 for r in matrix)
    assert all(isinstance(v,int) and v>=0 for r in matrix for v in r)
    assert all(sum(r)>0 for r in matrix)
    return [Fraction(r[i],sum(r)) for i,r in enumerate(matrix)]
def select(source,final,numerically_eligible):
    a,b=recall(source),recall(final);assert [sum(r) for r in source]==[sum(r) for r in final]
    gain=(sum(b)-sum(a))/10;loss=max(x-y for x,y in zip(a,b))
    yes=bool(numerically_eligible and gain>0 and loss<=Fraction(1,50))
    return {'selected':'final' if yes else 'source','accepted':yes,'numerically_eligible':bool(numerically_eligible),
            'BA_gain_exact':{'numerator':str(gain.numerator),'denominator':str(gain.denominator)},
            'worst_recall_loss_exact':{'numerator':str(loss.numerator),'denominator':str(loss.denominator)},
            'logical_validation_budget':2,'logical_menu':['source','final'],'test_used':False}
def paired_changes(source,edited,labels):
    assert len(source)==len(edited)==len(labels)
    lost=sum(int(a==y and b!=y) for a,b,y in zip(source,edited,labels))
    gained=sum(int(a!=y and b==y) for a,b,y in zip(source,edited,labels))
    return {'source_correct_lost':lost,'source_wrong_gained':gained,'zero_source_correct_loss':lost==0}
