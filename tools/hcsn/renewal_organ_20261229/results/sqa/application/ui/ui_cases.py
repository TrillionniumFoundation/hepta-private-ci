"""Frozen SQA training-only selection. The selector never reads the key."""
from pathlib import Path
import json,hashlib,random,re,zipfile
from xml.etree import ElementTree as ET
import xlsxwriter
INPUT='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2'
A='650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e'
B='dc5ebf22e3fc60f5931369fc0d946fc71c7f1a8804c2773cf42d92ed910ac144'
SALT=b'sqa-visible-select-v1\0'
ORDER=b'sqa-calc-ui-2026-12-v1\0'
def need(ok,name):
    if not ok:raise ValueError(name)
def serial(v):return (json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def load(path,digest):
    b=Path(path).read_bytes();need(hashlib.sha256(b).hexdigest()==digest,'identity')
    return [json.loads(k)for k in b.split(b'\n')[:-1]]
def draw(inputs,g6,typed):
    data,a,b=(load(p,h)for p,h in zip([inputs,g6,typed],[INPUT,A,B]))
    need(len(data)==len(a)==len(b)==4257,'dialogue length')
    ranks=set();by=[]
    for j,((tab,q),x,y)in enumerate(zip(data,a,b)):
        stamp=hashlib.sha256(SALT+serial(tab)).digest()
        ranks.add(stamp)
        need(len(x)==len(y)==len(q),'question alignment')
        for k,(u,v)in enumerate(zip(x,y)):
            rank=hashlib.sha256(ORDER+stamp+serial(q[:k+1])).digest()
            choices=[sorted(set(map(tuple,m)))for m in [u,v]]
            for pairs in choices:
                need(all(type(i)is int and type(l)is int and 0<=i<len(tab)-1 and 0<=l<len(tab[0])for i,l in pairs),'coordinate')
            by.append((rank,stamp,j,k,choices))
    need(len(ranks)==692,'unique table count')
    ranks=sorted(ranks)
    out=[]
    extra=[('draw',8,lambda x,y:True),('changed',3,lambda x,y:x!=y and x and y),
           ('blank',1,lambda x,y:bool(x)!=bool(y))]
    for side,keys in [('A',set(ranks[:346])),('B',set(ranks[346:]))]:
        seen=set()
        for group,count,ok in extra:
            for rank,stamp,j,k,choices in sorted(by):
                if stamp in seen or stamp not in keys or not ok(*choices):continue
                seen.add(stamp)
                table,questions=data[j]
                out.append((side,group,j,k,table,questions[k],choices,int.from_bytes(rank[:8],'big')))
                count-=1
                if not count:break
            need(not count,'not enough controls')
    return out
def text(v):
    return re.sub(r' +$|^ +|  +',lambda m:'\\s'*len(m[0]),v.replace('\\','\\\\').replace('\r','\\r').replace('\n','\\n').replace('\t','\\t'))
def build(path,tab,seed):
    rng=random.Random(seed)
    n,m=len(tab)-1,len(tab[0]);base=1+rng.randrange(3)
    scheme=rng.choice(['#97EACA','#FBD495'])
    with xlsxwriter.Workbook(path,{'strings_to_formulas':False,'strings_to_urls':False,'strings_to_numbers':False,'tmpdir':str(path.parent)})as x:
        sheet=x.add_worksheet('Picks')
        style=x.add_format(dict(bg_color='#193854',font_color='#FFFFFF',bold=True,align='center',valign='vcenter',font_size=10))
        data=x.add_format(dict(bg_color='#F2F6FA',font_color='#0B304A',font_size=10,align='left',valign='vcenter'))
        flag=x.add_format(dict(bg_color=scheme,font_color='#161622',font_size=13,bold=True,border=1,border_color='#FFFFFF',align='center',valign='vcenter',num_format='0;-0;;@'))
        sheet.set_column_pixels(0,0,rng.randint(12,55))
        for i in range(base):sheet.set_row_pixels(i,rng.randint(9,17))
        for j in range(m):
            sheet.set_column_pixels(2*j+1,2*j+1,rng.randint(22,29))
            sheet.set_column_pixels(2*j+2,2*j+2,rng.randint(75,94))
        for r,row in enumerate(tab):
            sheet.set_row_pixels(r+base,rng.randint(23,28)if r else 29)
            for j,val in enumerate(row):
                if r:sheet.write_number(r+base,j*2+1,0,flag)
                else:sheet.write_string(r+base,j*2+1,'+',style)
                need(sheet.write_string(r+base,j*2+2,text(val),data if r else style)==0,'text length')
        sheet.hide_gridlines(2)
    check_package(path)
    return base
def check_package(path):
    with zipfile.ZipFile(path)as z:
        for n in z.namelist():
            need(not n.startswith(('xl/externalLinks','xl/embeddings','xl/activeX'))and not n.endswith('.bin'),'active')
            if n.endswith('.rels'):
                need(all(x.attrib.get('TargetMode')!='External'for x in ET.fromstring(z.read(n))),'external')
            if n.startswith('xl/worksheets/')and n.endswith('.xml'):
                need(all(x.tag.rsplit('}',1)[-1]not in ('f','hyperlink','oleObject')for x in ET.fromstring(z.read(n)).iter()),'formula or link')
