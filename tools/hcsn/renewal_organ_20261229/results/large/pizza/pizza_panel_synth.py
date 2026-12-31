"""Synthetic spelling and request-role controls. Do not import from the media reader or application."""
from pathlib import Path
import json,hashlib,random,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pizza_autogram import POOL,NAME,surface
KNOWN={1:'three',2:'large',4:'olives',5:'thin',6:'extra',7:'water',8:'bottles',9:'one liter',10:'without'}
UI={1:'COUNT',2:'SIZE',4:'TOPPING',5:'STYLE',6:'AMOUNT',7:'DRINK',8:'PACK',9:'VOLUME',10:'OMIT'}
def rows():
    out=[]
    for k in sorted(KNOWN):
        for part in ('invented','rare','known'):
            names=POOL[part][k]if part!='known'else [KNOWN[k]]
            for j,name in enumerate(names):
                meaning=dict(KNOWN)
                meaning[k]=name
                if k in (7,8,9):
                    recipe=[1]+([9]if k==9 else [])+[8,'of',7]
                    role='DRINKORDER'
                else:
                    recipe=[1,2]+([5]if k==5 else [])+['pizzas']
                    if k==10:recipe.extend([10,('NOT',[4])])
                    elif k==6:recipe.extend(['with',('COMPLEX_TOPPING',[6,4])])
                    else:recipe.extend(['with',4])
                    role='PIZZAORDER'
                head=['please bring','kindly deliver','please send','please get'][j%4]
                body=('ORDER',[head,(role,recipe),'for pickup'])
                def flatten(node):
                    if isinstance(node,int):yield node
                    if isinstance(node,tuple):
                        for t in node[1]:yield from flatten(t)
                text,ref,_,_=surface(body,[(meaning[p],'')for p in flatten(body)])
                focus=name.split()[-1]
                if text.split().count(focus)!=1:raise ValueError('focus collision')
                out.append((dict(text=text,focus=focus),dict(part=part,action=UI[k],top=ref,word=focus.upper())))
    random.Random(146284782).shuffle(out)
    return out
def data(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
if __name__=='__main__':
    d=Path(sys.argv[1])
    b=data([x for x,y in rows()])
    with (d/'pizza_panel_input.json').open('xb')as f:f.write(b)
    print(len(b),hashlib.sha256(b).hexdigest())
