"""Pre-freeze development examples. These are not blind conditions."""
import itertools
from mobile_next_nl_field import W,MINIMUM,MARGIN,analytic
from mobile_next_nl_text import analyze,numbers
from mobile_next_trial import STATIONS
from mobile_next_runtime import check

# Independent fault probes use explicit requested rows in their own isolated fixtures.
CONTROL=[
    ('请把 Maple Grove 的库存设为一百二十件。','set',4,120),
    ('Add eleven units to the stock at Hill Depot.','add',1,11),
    ('Resta dieciséis unidades al inventario de Ocean Park.','sub',3,16),
]
DEV=CONTROL+[
    ("Please increase Cedar Point's inventory to 112.",'set',0,112),
    ('Raise inventory at Hill Depot by twenty-three.','add',1,23),
    ('Set the total of stock and reserve at Lunar Field to 190.','total',5,190),
    ('Deduct 9 units from Alpine Lake.','sub',2,9),
    ('麻烦给Ocean Park加上十三件','add',3,13),
    ('将 Hill Depot 库存减少到１０５','set',1,105),
    ('把 Lunar Field 的总库存改成 130。','total',5,130),
    ('请从 Cedar Point 扣除八件。','sub',0,8),
    ('Por favor, fija el total de Maple Grove en ciento treinta.','total',4,130),
    ('Aumenta el inventario de Hill Depot en veintidós unidades.','add',1,22),
    ('Cambia a ciento veinte el stock de Cedar Point.','set',0,120),
    ('Bring stock plus reserve at Maple Grove to 151.','total',4,151),
    ('Haz que el inventario más la reserva de Hill Depot sea 150.','total',1,150),
    ('请将 Maple Grove 的库存加上储备调整为一百三十。','total',4,130),
    ('Quita tres unidades de Lunar Field.','sub',5,3),
]
REFUSE=[
    '不要把 Hill Depot 的库存改到 120','请把 Hill Depot 的储备设为 100',
    '请把 Lunar Field 的库存增加 2 到 4 件','请把 Ocean Park 和 Cedar Point 的库存改成 110',
    '把 Maple Grove 的库存减掉 900','把 Cedar Point 库存修改到 2.5','请把库存改成 160',
    'Do not set Alpine Lake to 100','Set Ocean Park or Hill Depot to 100',
    'Set the stock at Pine Square to 100','Make Cedar Point stock 1,200','Can I check 8 items at Ocean Park?',
    'If stock is available at Lunar Field, add 5','Increase Maple Grove by 7%',
    'No cambies las existencias de Lunar Field a 120','Añade 6 a Cedar Point y 3 a Hill Depot',
    '¿Cuántas unidades quedan en Ocean Park?','Reduce a cero el inventario de Hill Depot',
]


def mock():
    return [dict(label=s,kind='EditText',stock=50,reserve=9) for s in STATIONS]+[
        dict(label=s,kind='Button') for s in ('Save','Undo')]


def tests():
    nodes=mock()
    for q,kind,i,n in DEV:
        check(analytic(q,nodes)==(kind,STATIONS[i],n),'development positive '+q)
    for q in REFUSE:
        check(analytic(q,nodes)[0]=='refuse','development refusal '+q)
    # Analytical safety checks include every 12-bit pattern, even unreachable ones.
    for f in itertools.product((0,1),repeat=12):
        z=[sum(a*b for a,b in zip(f,row,strict=True)) for row in W]
        check(min(z)>=-12288 and max(z)<=4096,'codebook range')
        if any(f[5:]):
            check(max(z)<MINIMUM,'veto insufficient')
    return dict(development_positive=len(DEV),development_refusal=len(REFUSE),binary_states=4096)


if __name__=='__main__':
    print(tests())
