"""Create private documents using the frozen Calc template and two native Calc processes."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
TEMPLATE=HERE if (HERE/'visible_calc.py').is_file() else HERE.parent/'visible_calc_lab'
PINS={'visible_calc.py':'f7d45b2cd9329391ed0fd3920f2e6c95fbd47abb5c98bd139738e3a119c11ac8',
      'visible_calc_native.py':'9f74cde924ea951ed4666688c8ef8ebb837329b35568d212f8c66c1333632ca9'}
for name,pin in PINS.items():
    if sha256((TEMPLATE/name).read_bytes()).hexdigest()!=pin:
        raise ValueError('renderer source')
sys.path.insert(0,str(TEMPLATE))
from visible_calc import design,convert,layout_for,FIELDS
from booking_desk_gate import issue,require
from booking_desk_office import matrix


def payload(records,strict=True):
    require(type(records) is list and 1<=len(records)<=10,'batch size')
    txs=set()
    rows=matrix({})
    for x in records:
        require(type(x) is dict and set(x)==set(FIELDS),'fields')
        code=x['tx']
        require(type(code) is str and re.fullmatch('D[0-9]{3}',code) and code not in txs,'row ID')
        txs.add(code)
        d={k:v for k,v in x.items() if k!='tx'}
        if strict:
            require(issue(d) is None,'invalid proposal')
        else:
            # Only the isolated controls use abnormal spaces and alternate domain spelling.
            require(all(v is None or type(v) is int or
                        (type(v) is str and 0<len(v)<=128 and not any(ord(c)<32 for c in v))
                        for v in d.values()),'control value')
        rows.append(['-' if x[k] is None else str(x[k]) for k in FIELDS])
    return rows


@contextmanager
def render(rows):
    with TemporaryDirectory(prefix='visible-calc-') as d:
        root=Path(d)
        source=root/'new.fods'
        sheet=root/'drafts.ods'
        pdf=root/'drafts.pdf'
        source.write_bytes(design(rows))
        convert(root,source,sheet)
        convert(root,sheet,pdf)
        yield pdf


@contextmanager
def candidate(records):
    with render(payload(records)) as pdf:
        yield pdf
