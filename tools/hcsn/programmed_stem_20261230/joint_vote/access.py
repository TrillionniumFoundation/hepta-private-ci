"""Three bounded encodings of a signed pair with a numeric order ID. Synthetic input only."""
from pathlib import Path
import sys,io,struct,random,re
import numpy as np
from PIL import Image
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_signal'))
from observer import TABLE
from organ import open_layer

# Only the generator sees the independently transcribed reference font.
SHAPES=np.array([np.unpackbits(np.frombuffer(bytes.fromhex(TABLE[str(i)]),'u1')[:,None],axis=1)[:,3:] for i in range(10)])

def text_form(i,a,d):
    return f'{i:04d} {a:+04d} {d:+04d}'.encode('ascii')
def image_form(i,a,d):
    fields=f'{i:04d}{a+999:04d}{d+999:04d}'
    digit=np.asarray([int(t) for t in fields])
    mask=np.concatenate(SHAPES[digit],axis=1)
    # Black ink, white ground. Invert one of nine pixels in every cell.
    tiles=np.repeat(mask[:,:,None],9,axis=2)
    idx=(np.arange(mask.size).reshape(mask.shape)+i)%9
    row,col=np.indices(mask.shape)
    tiles[row,col,idx]^=1
    array=(255-255*tiles.reshape(7,60,3,3).transpose(0,2,1,3).reshape(21,180)).astype('u1')
    stream=io.BytesIO()
    Image.fromarray(array).save(stream,format='PNG',compress_level=1)
    return stream.getvalue()
def bundle(i,a,b,c):
    return struct.pack('<Hhh',i,*a),image_form(i,*b),text_form(i,*c)

class Readers:
    def __init__(self,field,router,scores):
        self.gate=router
        self.score=router.test(scores)
        head=open_layer(field.reshape(2560,28))
        self.alphabet={head.letters[d][::6,::6].tobytes():d for d in '0123456789'}
        assert len(self.alphabet)==10
    def picture(self,data):
        if len(data)>8192 or not data.startswith(b'\x89PNG'):raise ValueError('PNG')
        with Image.open(io.BytesIO(data)) as im:
            if im.size!=(180,21) or im.mode!='L':raise ValueError('shape')
            mask=np.asarray(im)<128
        votes=mask.reshape(7,3,60,3).sum((1,3))
        if not np.all((votes<=1)|(votes>=8)):raise ValueError('damaged cell')
        digits=''.join(self.alphabet[(votes[:,j:j+5]>=8).tobytes()] for j in range(0,60,5))
        return (int(digits[:4]),int(digits[4:8])-999,int(digits[8:])-999)
    @staticmethod
    def message(data):
        if not re.fullmatch(rb'[0-9]{4} [+-][0-9]{3} [+-][0-9]{3}',data):raise ValueError('text')
        return tuple(map(int,data.split(b' ')))
    def select(self,i,payload):
        keys=[]
        for parser,b in zip((lambda raw:struct.unpack('<Hhh',raw),self.picture,self.message),payload,strict=True):
            try:
                j,a,d=parser(b)
                if j!=i or abs(a)>999 or abs(d)>999:raise ValueError('id or bounds')
                keys.append(1+1999*(a+999)+d+999)
            except (ValueError,struct.error,KeyError,OSError):
                keys.append(0)
        which=self.gate.feature(*keys)
        choose=self.gate.winner(which,self.score,len(self.score))
        key=(0,keys[0],keys[1])[choose]
        return key,which,choose
    @staticmethod
    def expand(k):
        if not 1<=k<=1999**2:raise ValueError('no quorum')
        a,d=divmod(k-1,1999)
        return (a-999,d-999)
