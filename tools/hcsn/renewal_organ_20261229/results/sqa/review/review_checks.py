"""Self-checks, generated examples and an optional train-only numerical control."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import review_score as t

def rejected(fn):
    try:fn()
    except ValueError:return True
    raise RuntimeError('negative accepted')
def selftest():
    import itertools
    from fractions import Fraction
    check=t.need
    # Brute-force fair sign flips, no binomial formula in this check.
    tally=0
    for n in range(13):
        hist=[sum(s)for s in itertools.product((0,1),repeat=n)]
        for w in range(n+1):
            v=t.sign(w,n-w,17)
            p=Fraction(sum(abs(2*h-n)>=abs(2*w-n) for h in hist),len(hist))
            check(p==Fraction(v['exact'])and v['below_005']==(p<Fraction(1,20)),'sign error')
            tally+=1
    check(t.sign(6,0,0)['below_005']and not t.sign(5,0,0)['below_005'],'boundary')
    A=[['name','group'],['same','red'],['same','blue']]
    B=[['name','group'],['other','red'],['other','blue']]
    x=[[0,0]];y=[[1,0]];z=[[0,1],[1,1]];p=[[1,1]]
    ds=[[A,['alpha','one','two']],[A,['alpha','one','two']],[A,['alpha','other']],[B,['alpha','one','two']]]
    key=[[x,y,z],[y,x,z],[x,p],[x,y,z]]
    raw=lambda rows:b''.join(t.encoded(r)for r in rows)
    rows=t.parse(raw(ds),raw(key))
    same,dup=t.read_arm(rows,raw([[x,y,z[::-1]+z],*key[1:]]))
    check(dup==2 and all(all(v)for v in t.bit_rows(rows,same)),'set normalization')
    shifted,_=t.read_arm(rows,raw([key[1],key[0],*key[2:]]))
    check(sum(map(sum,t.bit_rows(rows,shifted)))==7,'swapped dialogues')
    # Identical textual cell values in the wrong rows still lose.
    check(rows[0].reference[0]!=shifted[0][0]and A[1][0]==A[2][0],'coordinate substitution')
    bads=[raw(key[:-1]),raw(key+[key[0]]),raw([[x,y]]+key[1:]),raw([[x,y,z,x]]+key[1:]),raw(key).rstrip(b'\n')]
    for bad in [True,'0',0.0,-1,2]:
        bads.append(raw([[[[bad,0]],y,z]]+key[1:]))
        bads.append(raw([[[[0,bad]],y,z]]+key[1:]))
    for bad in [None,{},[0,0],[[0]],[[0,0,0]]]:
        bads.append(raw([[bad,y,z]]+key[1:]))
    for b in bads:check(rejected(lambda:t.read_arm(rows,b)),'bad input')
    check(rejected(lambda:t.read_arm(rows,raw(key),'0'*64)),'identity')
    check(rejected(lambda:t.parse(raw(ds),raw(key[:-1]))),'source')
    # First dialogue gives the trajectory 1,0,1. Last dialogue has overlap plus extra.
    seq,_=t.read_arm(rows,raw([[x,x,z],[[],x,z],[[],[]],[x,y,p]]))
    names=['seed','edited','static','previous','linear']
    arms=dict(zip(names,[seq,same,shifted,seq,same]))
    plan=dict(initial='seed',final='edited',static='static',previous='previous',linear='linear',generations=['seed','static','edited'])
    report=t.panel(rows,arms,plan,t.index(rows[:1]))
    a=report['arms']['seed']
    check(a['turn_exact']==6 and a['turns']==11 and a['first']==2 and a['later']==4,'turns')
    check(a['dialog_exact']==0 and a['dialog_all_wrong']==1 and a['partial']==1 and a['disjoint_wrong']==4,'overlap')
    check(a['transitions']=={'00':1,'01':2,'10':2,'11':2},'transitions')
    check(a['recovered_after_any_error']==2 and a['lost_then_recovered']==1,'recovery')
    check(report['arms']['edited']['same_input_checks']['prefix']['different']==2,'prefix disagreement')
    check(report['causal_dialog_oracle_upper']==3 and report['duplicates']['dialog']['conflicting_groups']==1,'prefix bound')
    p=report['pairs']['edited/seed']
    check(p['dialog_table_sign']==t.sign(2,0,0)and p['slices']['dialogs']['gain']==4,'one vote per table')
    check(p['no_turn_loss']and p['no_dialog_loss'] and report['pairs']['edited/linear']['same_answers'],'losses')
    # Combined same-content table wins one dialogue and loses one across two panels. It must tie.
    first=t.compare([rows[0]],same[:1],shifted[:1],[(1,1,1)],[(0,0,1)],t.index([]),t.index(rows[:1]))
    mixed=t.compare([rows[0],rows[1]],[same[0],shifted[1]],[shifted[0],same[1]],
        [(1,1,1),(0,0,1)],[(0,0,1),(1,1,1)],t.index([]),t.index(rows[:2]))
    check(first['dialog_table_sign']['wins']==1 and mixed['dialog_table_sign']==t.sign(0,0,1),'merge before sign')
    check(report['history']['turns']['ever_lost']>0 and report['history']['turns']['regained_after_loss']>0,'history')
    # Local-mode oracle sees the same visible prefixes even when the full conversations diverge.
    z=t.parse(raw([[A,['k','z']],[A,['k','x']]]),raw([[x,x],[y,y]]))
    check(t.causal_exact_upper(z)==1,'future leakage')
    # Equal scores by turn do not imply equal dialogue totals.
    q=t.parse(raw([[A,['a','b']],[B,['b','a']]]),raw([[x,x],[x,x]]))
    a,_=t.read_arm(q,raw([[x,x],[y,y]]))
    b,_=t.read_arm(q,raw([[x,y],[y,x]]))
    c=t.compare(q,a,b,t.bit_rows(q,a),t.bit_rows(q,b),t.index([]),t.index(q))
    check(c['slices']['turns']['net']==0 and c['slices']['dialogs']['net']==1 and not c['no_turn_loss'],'split')
    return dict(brute_sign_pairs=tally,malformed_rejections=len(bads)+2,swapped_turn_errors=4,
                prefix_conflict=True,cross_split_tie=True,duplicate_set_pass=True,prior_loss_regained=True,
                same_text_wrong_row_loses=True,dialogue_gain_without_turn_gain=True)
def numerical(folder):
    rows=t.read_data(folder,'train')
    # Two input-independent controls. Neither uses answers for its choices.
    def before(d):return tuple(frozenset({(0,0)})for _ in d.prompts)
    def missing(d):return tuple(frozenset()for _ in d.prompts)
    a=list(map(before,rows));b=list(map(missing,rows))
    ix=t.index(rows)
    test=t.panel(rows,{'fixed':a,'empty':b},dict(final='fixed',initial='empty'),ix)
    # Independent direct recount in a different representation.
    u=v=0
    for g in t.lines((Path(folder)/'key.jsonl').read_bytes()):
        y=[x==[[0,0]] for x in g]
        u+=all(y);v+=sum(y)
    t.need(test['arms']['fixed']['turn_exact']==v and test['arms']['fixed']['dialog_exact']==u,'raw recount')
    return test
if __name__=='__main__':
    data=dict(synthetic=selftest())
    if len(sys.argv)==2:data['training']=numerical(sys.argv[1])
    print(json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False))
