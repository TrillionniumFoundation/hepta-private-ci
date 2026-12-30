"""Operator and column proposals on an offline, synthetic twelve-row table."""
from pathlib import Path
from hashlib import sha256
import sys,struct
HERE=Path(__file__).resolve().parent
TABLE=HERE.parent/'table_cell'
sys.path.insert(0,str(TABLE))
from model import Table,need
HEADERS=['quantity','price','duration','distance']
TYPES=['real']*4
PATTERNS=[
    ['Return the value of {} at row 1','Show {} at row 1','Read {} for row 1','Fetch the {} in row 1'],
    ['What is the maximum {}?','Report the largest {}','Give me the highest {}','Find max {}'],
    ['What is the minimum {}?','Report the smallest {}','Give me the lowest {}','Find min {}'],
    ['Count {}','How many {} entries are there?','Give the number of {} entries','Count the entries for {}'],
    ['Sum {}','Report the sum of {}','Give the total {}','What is {} in total?'],
    ['What is the average {}?','Find mean {}','Report the arithmetic mean of {}','Give the avg {}']
]


def values():
    return tuple(tuple(((r+3)*(c+5)*17+11*c)%97-35+4*r for c in range(4)) for r in range(12))


def oracle(op,col,rows):
    cells=[r[col] for r in rows]
    return [(cells[0],1),(max(cells),1),(min(cells),1),(len(cells),1),
            (sum(cells),1),(sum(cells),len(cells))][op]


def fixture():
    model=Table()
    identity=sha256((TABLE/'model.py').read_bytes()+(TABLE/'WEIGHTS.json').read_bytes()).digest()
    wire=bytearray(b'HSTABLE1'+identity)
    plan=[]
    for wording in range(4):
        for field,label in enumerate(HEADERS):
            for operation,templates in enumerate(PATTERNS):
                q=templates[wording].format(label)
                proposal=model.propose(q,HEADERS,TYPES)
                need(proposal==(operation,field))
                plan.append(proposal)
                wire.extend(struct.pack('bb',*proposal))
    need(len(wire)==232 and len(plan)==96)
    return bytes(wire),plan,model.calls


if __name__=='__main__':
    wire,plan,n=fixture()
    print(wire[8:40].hex(),sha256(wire).hexdigest(),n)
    print(wire.hex())
