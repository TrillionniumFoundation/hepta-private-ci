"""Follow-up sample for a revised, separately frozen method."""
import cohort as study
from cohort import OUT, save, digest, tr, IMG, ProcessPoolExecutor, os
SEEDS = [314151 + 7001 * i for i in range(6)]
CLEAN = SEEDS + [914782 + 701 * i for i in range(24)]
TOTAL = 420


def generate():
    assert not set(CLEAN).intersection(study.CLEAN)
    study.SEEDS = SEEDS
    study.CLEAN = CLEAN
    tr.verify(IMG)
    for folder in ('open', 'closed', 'results'):
        (OUT / folder).mkdir(parents=True, exist_ok=False)
    rows = []
    with ProcessPoolExecutor(max_workers=int(os.environ.get('FIT_WORKERS', '2'))) as p:
        for result in p.map(study.worker, study.jobs()):
            rows += result
            if len(rows) % 30 == 0:
                print('trained', len(rows), flush=True)
    assert len({r['key'] for r in rows}) == len(rows) == TOTAL
    save(OUT / 'closed' / 'design.json', rows)
    save(OUT / 'cohort.json', {'num_models': len(rows), 'target_sweep_seeds': SEEDS, 'clean_seeds': CLEAN,
         'counts': {str(u): sum(r['keep'] == u for r in rows) for u in (1, 5, 20, 100)},
         'generator': digest(__file__), 'cohort_py': digest(study.__file__),
         'train_py': digest(study.REPO / 'lit_extension' / 'transfer.py'),
         'closed_design': digest(OUT / 'closed' / 'design.json')})


if __name__ == '__main__':
    generate()
