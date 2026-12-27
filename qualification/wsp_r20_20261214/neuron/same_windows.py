"""Ex-post comparison to the R19 full W/X/Z windows. No fitting on held labels."""
from joint_credit import fit, inputs, design_choice, Path, argparse, json
from envelope import all_pairs


def full(path):
    _, p, _ = inputs(path)
    _, variant, reg = design_choice(p['fit'], p['B'])[0]
    model = fit(p['fit'], variant, reg)[0]
    return all_pairs(p, model, ['W_all','X_all','Z_all','C','F'], 'flip')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path)
    print(json.dumps(full(ap.parse_args().archive), indent=2))
