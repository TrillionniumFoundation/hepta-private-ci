"""Fast replay of gradient, lookup-table, stability and result-integrity checks."""
import run
import hashlib
import json
import csv
import scipy
import numpy as np
from sklearn.datasets import load_digits
from contract import bound, lock
from encoder import checks
from hx_table import table, inspect


def main():
    sha256 = lambda x: hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()
    for key in ('protocol','finite','contract','delay'):
        record = json.loads((run.ROOT/(key+'.json')).read_text())
        reference = record['max_abs_error_float64']
        actual = checks(reference.keys())
        assert max(actual.values()) < 1e-6
        print(key, 'gradient error',max(actual.values()))
    record = json.loads((run.ROOT/'finite.json').read_text())
    for risk in ('first_passage','shortfall'):
        params = inspect(risk)
        for k,v in params.items():
            np.testing.assert_allclose(v,record[risk][k],rtol=1e-5,atol=1e-9)
        print(risk,'table sha256',sha256(table(risk)))
    assert bound() < .950108
    assert [r['spectral_radius'] < 1 for r in lock()] == [True, False, True]
    x,y = load_digits(return_X_y=True)
    print('digits float64 x, int64 y sha256',sha256(x.astype('<f8')),sha256(y.astype('<i8')))
    print('scipy',scipy.__version__)
    for name in ('trials','finite','contract','delay'):
        with (run.ROOT/(name+'.csv')).open() as f:
            for row in csv.DictReader(f):
                assert int(row['n_train'])==1437 and int(row['n_test'])==360
                assert int(row['parameters'])== (3805 if row['mode']=='transformer' else 3786)
                if row['mode']=='hx_contract':
                    assert float(row['max_column_l1']) <= .04
                for key in ['clean_acc','noise_acc','missing_acc']:
                    p = float(row[key])
                    assert 0 <= p <= 1 and abs(round(p*360)-p*360) < 1e-9
    from summarize import load
    print('models',len(load()))


if __name__ == '__main__':
    main()
