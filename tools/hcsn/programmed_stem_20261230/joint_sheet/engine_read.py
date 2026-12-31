"""One fixed projected page -> raster identity, progression parameters and arithmetic kernel."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re,sys
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'joint_signal'),str(HERE.parent)]
import organ
from quantity_symbolic import Solver
from quantity_symbolic.field import NBITS
from quantity_math.field import Page,edit
from quantity_math.model import Program

PIN='95ac8810da8332ecb7cddb683e73d08b7bf8a1a1e4b8e4de828aef1c15df3cd6'


class Invalid(ValueError):
    pass


def require(v):
    if not v:
        raise Invalid('unsupported paper study')


@dataclass(frozen=True)
class Plan:
    row:tuple
    kind:str
    rate:int
    end:int
    total:int
    add:int


class Reader:
    def __init__(self,path):
        raw=Path(path).read_bytes()
        require(sha256(raw).hexdigest()==PIN)
        bits=np.frombuffer(raw,'u1')
        head=organ.open_layer(bits.reshape(2560,28))
        self.glyph={head.letters[d][::6,::6].tobytes():d for d in '0123456789'}
        require(len(self.glyph)==10)
        packed=lambda a,n:np.packbits(bits[a:a+n],bitorder='little').tobytes()
        self.sequence=packed(35840,NBITS)
        self.math=packed(68488,1840)
        self.sources=dict(glyph=organ.PIN,sequence=sha256(self.sequence).hexdigest(),
                          math=sha256(self.math).hexdigest())

    def raster(self,raw,arm='page'):
        require(type(raw) is bytes and len(raw)<100000 and raw.startswith(b'\x89PNG'))
        with Image.open(BytesIO(raw)) as image:
            require(image.size==(596,310) and image.mode=='RGB')
            mask=np.array(image)[:,:,1]<128
        glyph=self.glyph
        if arm=='swap':
            glyph={k:('7' if d=='2' else '2' if d=='7' else d) for k,d in glyph.items()}
        rows=[]
        for i in range(6):
            row=[]
            for x,width in zip((30,104,204,304,406,480),(2,3,3,3,1,4)):
                digits=''
                for k in range(width):
                    u,y=x+19*k,77+37*i
                    grid=mask[y:y+21,u:u+15].reshape(7,3,5,3).sum((1,3))
                    require(np.all((grid<=1)|(grid>=8)))
                    key=(grid>=8).tobytes()
                    require(key in glyph)
                    digits+=glyph[key]
                row.append(int(digits))
            rows.append(tuple(row))
        return tuple(rows)

    def solve(self,row,arm='page'):
        require(arm in ('page','swap','sum','multiply','restore'))
        item,a,b,c,n,stock=row
        require(10<=item<=99 and 0<a<b<c<=999 and 4<=n<=8 and 0<=stock<=9998)
        table=self.sequence
        ops=self.math
        if arm in ('sum','restore'):
            # Toggle the low bit of the AP sum slope and GP upper exponent.
            bad=bytearray(table)
            for offset in (14,31):
                i=37*(n-1)+offset
                bad[i//8]^=1<<(i%8)
            table=bytes(bad)
            if arm=='restore':
                for offset in (14,31):
                    i=37*(n-1)+offset
                    bad[i//8]^=1<<(i%8)
                require(bytes(bad)==self.sequence)
                table=bytes(bad)
        if arm in ('multiply','restore'):
            ops=edit(ops,'*',9,0)
            if arm=='restore':
                ops=edit(ops,'*',9,1)
                require(ops==self.math)
        page=Page(ops)
        def value(e):
            z=Program(page).numeric(e)
            require(z.denominator==1)
            return int(z)
        ap=value(f'{b}-{a}-({c}-{b})')==0
        gp=value(f'{b}*{b}-{a}*{c}')==0
        require(ap!=gp)
        rate=value(f'{b}-{a}' if ap else f'{b}/{a}')
        require(1<=rate<=32)
        lang='差' if ap else '比'
        base=f'等{lang}数列，首项为{a}，公{lang}为{rate}，求'
        answers=[Solver(table).answer(base+q) for q in (f'a_{n}',f'前{n}项和')]
        require(all(ans and re.fullmatch(r'[1-9][0-9]{0,3}',ans) for ans in answers))
        end,total=map(int,answers)
        require(end<=total<9999)
        short=max(0,value(f'{total}-{stock}'))
        return Plan(row,'AP' if ap else 'GP',rate,end,total,short)

    def infer(self,raw,lot):
        rows=self.raster(raw)
        require(lot in (1,2) and [x[0] for x in rows]==list(range(lot*10+1,lot*10+7)))
        return [self.solve(row) for row in rows]
