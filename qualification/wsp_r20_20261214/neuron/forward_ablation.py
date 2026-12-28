"""Run the frozen no-PRICE frontend with the old Dec 9-11 inputs."""
from freeze_next import jc, FIELDS, replay, Path, argparse, json


def ablate(root):
    path = root/'control'/'sample.npz' if root.is_dir() else root
    _, p, _ = jc.inputs(path)
    historical = {k: p['F' if k == 'Y' else k+'_F'] for k in 'YWXZA'}
    panels = {k: dict(zip(FIELDS,(x.time,x.idx,x.cost,x.code,x.age,x.post,x.pay)))
              for k, x in historical.items()}
    results = replay(path, panels)
    return {k: {a:[v['call'], v['put'], *v['nominal'][:2], v['max_holes'], *v['passes_del_012']]
                for a, v in item['arms'].items()} for k, item in results.items()}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path)
    print(json.dumps(ablate(ap.parse_args().archive), indent=2, allow_nan=False))
