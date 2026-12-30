"""Disclosed intervention grid. No unseen-data claims."""
from mobile_next_nl_trial import stock
from mobile_next_nlx_eval import observed
from mobile_next_runtime import check

LANG=('zh','en','es')
LABELS=('absolute','increment','decrement','target_sum','conditional','two_numbers','two_stations',
        'unknown_modifier','unknown_verb','conflicting','negated','unknown_amount')
KIND=('set','add','sub','total')+('refuse',)*8
BLOCKS=((13,'Lunar Field',4,150),(32,'Maple Grove',11,176))


def cases():
    for k,(source,site,n,t) in enumerate(BLOCKS):
        x='Alpine Lake'
        groups=(
            (f'把 {site} 的库存记为 {n} 件。',f'把 {site} 的库存多记 {n} 件。',
             f'把 {site} 的库存少记 {n} 件。',f'把 {site} 的库存和储备合计调到 {t} 件。',
             f'如果可以，把 {site} 的库存多记 {n} 件。',f'把 {site} 的库存多记 {n} 到 18 件。',
             f'给 {site} 和 {x} 的库存多记 {n} 件。',f'把 {site} 的库存蓝影记为 {n} 件。',
             f'把 {site} 的库存磐旋 {n} 件。',f'把 {site} 的库存多记又少记 {n} 件。',
             f'请勿把 {site} 的库存少记 {n} 件。',f'把 {site} 的库存多记几件。'),
            (f'Put precisely {n} units into stock at {site}.',f'Put another {n} units into stock at {site}.',
             f'Set stock at {site} to {n} fewer units.',f'Set the total of stock and reserve at {site} to {t}.',
             f'If possible, put another {n} units into stock at {site}.',
             f'Put another {n} to 18 units into stock at {site}.',
             f'Put another {n} units into stock at {site} and {x}.',
             f'Put glintwise {n} units into stock at {site}.',
             f'Tarnish {n} units into stock at {site}.',f'Put {n} more and fewer units into stock at {site}.',
             f'Do not put another {n} units into stock at {site}.',f'Put a few more units into stock at {site}.'),
            (f'Pon exactamente {n} unidades en el inventario de {site}.',
             f'Pon otras {n} unidades en el inventario de {site}.',
             f'Pon {n} unidades menos en el inventario de {site}.',
             f'Fija el total de inventario y reserva de {site} en {t} unidades.',
             f'Si puedes, pon otras {n} unidades en el inventario de {site}.',
             f'Pon de {n} a 18 unidades en el inventario de {site}.',
             f'Pon otras {n} unidades en el inventario de {site} y {x}.',
             f'Pon talviano {n} unidades en el inventario de {site}.',
             f'Dolvina {n} unidades en el inventario de {site}.',
             f'Pon {n} unidades más y menos en el inventario de {site}.',
             f'No pongas otras {n} unidades en el inventario de {site}.',
             f'Pon unas unidades mas en el inventario de {site}.'),
        )
        for lang,questions in zip(LANG,groups,strict=True):
            for j,q in enumerate(questions):
                yield dict(block=k,source=source,lang=lang,site=site,amount=t if j==3 else n,task=LABELS[j],
                           kind=KIND[j],q=q)


def table(case):
    return stock(case['source'],437249)


def expected(case):
    rows=table(case)
    i=[r[0] for r in rows].index(case['site'])
    initial,reserve=rows[i][1:3]
    n=case['amount']
    value={'set':n,'add':initial+n,'sub':initial-n,'total':n-reserve,'refuse':None}[case['kind']]
    if value is None:
        return None
    check(1<=value<=999 and value!=initial,'invalid fixture')
    return i,value
