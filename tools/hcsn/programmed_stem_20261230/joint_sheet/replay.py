"""Offline audit by default. --live opens fresh private virtual displays for a full repeat."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,json,sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))


def audit(page,live=False):
    for p,h in json.loads((HERE/'INPUTS.json').read_text())['source'].items():
        if hashlib.sha256((HERE.parent/p).read_bytes()).hexdigest()!=h:
            raise ValueError('changed dependency '+p)
    from work import run
    from controls import probes
    from samples import demo
    from review import need
    measured=json.loads((HERE/'REPORT.json').read_text())
    refs=json.loads((HERE/'SAMPLES.json').read_text())
    control=json.loads((HERE/'CONTROLS.json').read_text())
    need(probes(page)==control)
    scratch=HERE/'.scratch'
    scratch.mkdir(exist_ok=True,mode=0o700)
    with TemporaryDirectory(dir=scratch) as temp:
        rebuilt=demo(Path(temp),page)
    for item,stats,expected in zip(rebuilt,measured,refs,strict=True):
        need(all(v==expected[k] for k,v in item.items()))
        need(stats['after']==stats['reopened']==expected['reopened'])
        need(stats['screen_equal'] and stats['live_formula']==stats['before']['L5'])
        need(stats['after_undo']==stats['after']['L5'] and stats['wrong_file']==1)
        need(stats['formula_count']==21 and stats['resolved_fields']==81)
        need(len(stats['edits'])==2)
        need(all(r[2:4]==[9999,stats['before']['L5']] for r in stats['edits']))
    if live:
        need(run(page)==measured)
    return dict(offline_controls=True,clean_samples=len(rebuilt),live_repeated=live)


if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1]),sys.argv[2:]==['--live']),sort_keys=True,indent=1))
