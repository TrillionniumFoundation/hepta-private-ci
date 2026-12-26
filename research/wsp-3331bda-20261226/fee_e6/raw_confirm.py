"""New paired worlds. Reuse original implementation and change only the scalar feature."""
from unittest.mock import patch
from shared import (HERE, OWN, E6, CTX, BASE, codec, context, np, json, digest, pins,
                    READOUT, F, tests, training, worlds, r, feature)
import train
import evaluate as ev

TEST, BOOT = 902756851, 902756867
MATCH = ('fee50','fee50_adam','q150','q150_adam')
MAIN = ('e6','suffix','all_paths','analytic','q147',*MATCH)
RAW = tuple('raw_'+k for k in MATCH)


def raw_cost(fee,eta):
    return float(fee)


def refit():
    with patch.object(train,'feature',raw_cost):
        alt = train.fit()
    # The 147-dimensional action fit and hidden-only gate are invariant controls.
    prior = json.loads((HERE/'trained.json').read_text())
    assert alt['eta'] == prior['eta']
    for k in ('q147','q147_adam','h49'):
        assert prior['params'][k] == alt['params'][k]
    theta = {k:np.array(x) for k,x in alt['params'].items()}
    actors = {}
    for label in READOUT:
        raw, rec = codec.apply(E6,theta[label][:,:49],F(5,8))
        assert codec.restore(raw,E6,rec) == E6
        weights = codec.decode(raw)
        del weights['nominal_raw']
        actors[label] = CTX.deploy['NumpyPolicy'](weights)
    return (F(prior['eta']), theta, actors),dict(digest=alt['parameter_hash'],
            stats={k:alt['stats'][k] for k in MATCH})


def aggregate(records, eta):
    n = len(records)
    draws = np.random.default_rng(BOOT).multinomial(n,[1/n]*n,size=2048)/n
    samples, table = {}, {}
    for label in (*MAIN,*RAW):
        rows = [record[label] for record in records]
        m = worlds.pool(rows,eta)
        values = {key:float(m[key]) for key in ev.FIELDS}
        values.update({key:float(sum(x[key] for x in rows)/n) for key in ('fees','wrong','submit')})
        values['error_given_submit'] = values['wrong']/values['submit']
        table[label] = values
        if label not in ('q147','analytic'):
            samples[label] = ev.resamples(rows,draws,values['J'])
    pairs = [(k,'e6') for k in samples if k!='e6']+[('raw_'+k,k) for k in MATCH]
    return dict(metrics=table,comparisons={a+'-'+b:dict(delta=table[a]['J']-table[b]['J'],
        paired_95=np.quantile(samples[a]-samples[b],[.025,.975]).tolist()) for a,b in pairs})


def run():
    main = ev.load()
    alt, stats = refit()
    old = tests()
    fresh = worlds.sample(TEST,256,'fee_raw')
    panels = dict(iid=fresh,stress=[r.stress(p) for p in fresh])
    every = training()+old['iid']+old['stress']+panels['iid']+panels['stress']
    assert len({digest({k:p[k] for k in worlds.DOMAIN}) for p in every})==len(every)
    plans = {}
    for name,cases in panels.items():
        plans[name] = [ev.plan(p,*main) for p in cases]
        with patch.object(ev,'BRANCHES',MATCH),patch.object(ev,'feature',raw_cost):
            for row,p in zip(plans[name],cases):
                row.update({'raw_'+k:v for k,v in ev.plan(p,*alt).items()})
    assert ev.feature is feature
    seals = {k:digest(v) for k,v in plans.items()}
    independent = context.load_independent(codec.decode(E6)['nominal_raw'],31)
    output = {}
    for name,cases in panels.items():
        result = output[name] = dict(worlds=digest(cases),plans=seals[name])
        for label, law in [('learned',OWN),('independent',independent)]:
            records = []
            for p,table in zip(cases,plans[name]):
                record = ev.score(p,table,law,main[0])
                for k in RAW:
                    if 'fee50' in k:
                        assert record[k]['calls'] == record['e6']['calls']
                    else:
                        assert record[k]['submit'] == 1
                records.append({k:record[k] for k in table})
            result[label] = aggregate(records,main[0])
        assert digest(plans[name])==seals[name]
    return dict(panels=output,raw_fit=stats,eta=str(main[0]),n=256,seed=TEST,bootstrap=BOOT,adopted=False,
                source=pins('train.py','evaluate.py','raw_confirm.py','RAW_PROTOCOL.md','trained.json'))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,allow_nan=False,indent=2))
