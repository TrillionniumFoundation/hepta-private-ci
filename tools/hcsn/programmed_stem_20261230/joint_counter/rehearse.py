"""An independently replayable X11 pass. Never uses an inherited display."""
from counter import Desk,Local,EVENTS,guard
from evaluate import stats,selected,trace,hash_rows
from cases import pools
from window import isolated

TESTS=[(a,k) for a in ('full','direct') for k in EVENTS]+[
    ('rate6','ok'),('lifetime','ok'),('rotate','ok'),('blind','changed'),
    ('no_clock','late'),('full','ok')]


def trial(d,channel):
    groups={}
    for j,(name,images,qs,y) in enumerate(pools()):
        if j==0:
            fixture=selected(d,images)
        n=(16,8)[j]
        before=channel.writes
        g=stats(d,channel,images[:n],qs[:n],y[:n],base=1000*(j+1))
        g['writes']-=before
        groups[name]=g
    before=channel.writes
    stress=trace(d,channel,fixture,TESTS)
    guard(stress[0][2:]==stress[-1][2:])
    groups['scenarios']=dict(writes=channel.writes-before,rows=[r[:7] for r in stress],
          reached=sum(r[4] for r in stress),read_void=sum(r[5] for r in stress))
    # Automation-only demonstration on predetermined harmless packets.
    # The app is an isolated calculator, it cannot attest that a model ran.
    from box import Note
    note=Note(8000,0,0,0,3,3,6,999,63)
    phases=[int(channel.exchange(note.wire(op))[0]) for op in (1,2,3,1)]
    guard(phases==[1,2,3,4])
    groups['control_without_models']=phases
    groups['writes_and_reads']=channel.writes
    return groups


def run():
    d=Desk()
    baseline=trial(d,Local())
    with isolated() as window:
        observed=trial(d,window)
    guard(baseline==observed)
    return dict(window='private Xvfb + Tk',only_owned_canvas=True,
                baseline_digest=hash_rows(baseline),observed=observed,
                equivalent=True,temporary_removed=True,external_actions=0)


if __name__=='__main__':
    import json
    print(json.dumps(run(),indent=1,sort_keys=True))
