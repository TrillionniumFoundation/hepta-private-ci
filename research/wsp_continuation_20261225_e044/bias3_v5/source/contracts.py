"""Two declared selection contracts over the same immutable finite metrics."""

ALIASES=('strict_selected','j_selected')

def components(metric,baseline,prefix,score_monotone):
    return {'prefix':bool(prefix),'score_monotone':bool(score_monotone),
            'mean':metric['mean']>=baseline['mean'],
            'risk':metric['pooled_CVaR95']<=baseline['pooled_CVaR95'],
            'calls':metric['calls']<=baseline['calls']}

def choose(metrics,prefix,monotone,order):
    assert len(order)==len(set(order)) and set(order)==set(metrics)-{'e6'}
    baseline=metrics['e6']
    strict={label:components(metrics[label],baseline,prefix[label],monotone[label]) for label in order}
    objective={label:{'prefix':bool(prefix[label]),'score_monotone':bool(monotone[label]),
                'J_strictly_above_E6':metrics[label]['J']>baseline['J']} for label in order}
    selected=dict.fromkeys(ALIASES,'e6')
    for label in order:
        for alias,gates in [('strict_selected',strict),('j_selected',objective)]:
            if all(gates[label].values()) and metrics[label]['J']>metrics[selected[alias]]['J']:
                selected[alias]=label
    assert metrics[selected['j_selected']]['J']>=metrics[selected['strict_selected']]['J']
    return selected,{'strict':strict,'J':objective}

def test_gates(groups,prefix,monotone):
    base=groups['e6']
    return {'strict_selected':components(groups['strict_selected'],base,
                prefix['strict_selected'],monotone['strict_selected']),
            'j_selected':{'prefix':bool(prefix['j_selected']),
                'score_monotone':bool(monotone['j_selected']),
                'J':groups['j_selected']['J']>=base['J']}}
