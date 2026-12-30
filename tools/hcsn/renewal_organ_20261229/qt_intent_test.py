"""Exercise offline review semantics. No corpus or outside application is used."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import tempfile
import qt_intent as q

LABELS=('AddToPlaylist','BookRestaurant','GetWeather','PlayMusic',
        'RateBook','SearchCreativeWork','SearchScreeningEvent')


def check(value,label):
    if not value:
        raise AssertionError(label)


def tag(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def trial(layout):
    pairs=list(product(range(7),repeat=2))
    receipts=q.run_batch(pairs,layout)
    observed=[tuple(r['observed']) for r in receipts]
    check(observed==pairs and len(set(observed))==49,'coverage')
    check(all(r['verified'] and not r['external_effect'] and r['status']=='staged'
              and r['layout']==layout and r['scope']=='local_draft_only' for r in receipts),'receipts')
    check(sum(a==b for a,b in observed)==7,'diagonal')
    check(sum((a,b)==(j,i) for (a,b),(i,j) in zip(observed,pairs))==7,'swapped order')
    checks=[]
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        with q._Desk(root,layout) as app:
            def unchanged(request,expected,case):
                row=app.row
                check(app.exchange(request)==expected and app.row==row,case)
                checks.append(case)
            info={k:v for k,v in app.info.items() if k!='screen'}
            unchanged(app.packet('Stage'),'blocked','empty_stage')
            unchanged(app.packet('Cancel'),'blocked','empty_cancel')
            first=app.packet(LABELS[5])
            other=app.packet(LABELS[2],token=first['token'])
            competing=app.packet(LABELS[0])
            check(app.exchange(first)=='changed' and app.row==(1,1,'partial',5,None),'choose')
            unchanged(first,'replayed','repeat_same_click')
            unchanged(other,'conflict','same_token_different_selection')
            unchanged(competing,'stale','competing_first_slot')
            unchanged(app.packet('Stage'),'blocked','partial_stage')
            unchanged(app.packet('Reset'),'blocked','partial_reset')
            check(app.click('Cancel')==(1,2,'cancelled',None,None),'cancel partial')
            unchanged(app.packet(LABELS[0]),'blocked','cancelled_pick_without_reset')
            check(app.click('Reset')==(2,3,'empty',None,None),'reset')
            app.click(LABELS[4])
            app.click(LABELS[3])
            unchanged(app.packet(LABELS[6]),'blocked','third_selection')
            check(app.click('Stage')==(2,6,'staged',4,3),'stage')
            unchanged(app.packet('Stage'),'blocked','repeat_stage')
            unchanged(app.packet(LABELS[1]),'blocked','staged_replacement')
        # Reopen the same private desk. No reference labels enter the worker.
        with q._Desk(root,layout) as app:
            check(app.row==(2,6,'staged',4,3),'cold readback')
            check(app.click('Cancel')==(2,7,'cancelled',None,None),'cancel staged draft')
            check(app.click('Reset')==(3,8,'empty',None,None),'reset staged')
            r=app.stage((3,4))
            check(r['observed']==[3,4] and r['observed']!=[4,3],'reverse order')
        with q.reader(root) as c:
            cards=c.execute('SELECT card,rev,state,a,b FROM cards ORDER BY card').fetchall()
            history=c.execute('SELECT rev,state,a,b FROM audit ORDER BY rev').fetchall()
        check(cards==[(1,2,'cancelled',None,None),(2,7,'cancelled',None,None),(3,11,'staged',3,4)],
              'post-exit cards')
        check(len(history)==11 and history[5:7]==[(6,'staged',4,3),(7,'cancelled',None,None)],
              'post-exit history')
    return dict(runtime=info,geometry=q.SIZES[layout],pairs=len(observed),verified=len(receipts),
                diagonal=7,off_diagonal=42,incorrect_reverse_targets_rejected_by_comparison=42,
                batch_visible_clicks=4*len(observed)-1,batch_sha256=tag(receipts),
                unchanged_checks=checks,negative_events_unchanged=len(checks),
                partial_and_staged_cancellation=True,reset_then_reorder=True,cold_readback=True,
                after_exit_cards=cards,after_exit_history_sha256=tag(history))


def main():
    check(q.NAMES==LABELS,'intent order')
    invalid=[(-1,4),(2,7),(True,3),(4,False),(0.5,1),('3',0),(1,),(),(1,2,3),'34',None]
    for pair in invalid:
        try:
            q.run_batch([(0,2),pair])
        except ValueError:
            continue
        raise AssertionError('invalid input accepted')
    check(q.run_batch([])==[],'empty batch')
    cases={k:trial(k) for k in ('desktop','narrow')}
    check(cases['desktop']['after_exit_cards']==cases['narrow']['after_exit_cards'],'layouts')
    return dict(scope='local_drafts_only',external_effects=0,model_or_corpus_used=False,
                invalid_inputs_rejected=len(invalid),layouts=cases,
                source_sha256={f.name:sha256(f.read_bytes()).hexdigest()
                    for f in (Path(q.__file__),q.WORKER,Path(__file__))})


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True))
