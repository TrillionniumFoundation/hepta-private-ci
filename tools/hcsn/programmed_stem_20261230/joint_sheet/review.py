"""Independent synthetic trial scorer. No spreadsheet writer, signal or mathematical head imports."""
from hashlib import sha256
from io import BytesIO
from xml.etree import ElementTree as ET
import json
import zipfile
import numpy as np
from PIL import Image
from cards import source_digit


def need(condition):
    if not condition:
        raise ValueError('check failed')


def read_pixels(raw):
    a=np.asarray(Image.open(BytesIO(raw)))[:,:,1]<128
    bank={source_digit(i).tobytes():str(i) for i in range(10)}
    out=[]
    for y in (77,114,151,188,225,262):
        fields=[]
        for x,n in zip((30,104,204,304,406,480),(2,3,3,3,1,4)):
            value=''
            for j in range(n):
                tile=a[y:y+21,x+19*j:x+19*j+15]
                pixels=np.stack([tile[r::3,c::3] for r in range(3) for c in range(3)])
                key=(np.count_nonzero(pixels,axis=0)>4).tobytes()
                value+=bank[key]
            fields.append(int(value))
        out.append(tuple(fields))
    return tuple(out)


def rolled(row):
    _,a,b,c,n,stock=row
    difference=b-a
    if c-b==difference:
        rule,step='AP',difference
        fn=lambda x:x+difference
    else:
        need(b%a==0 and c==b*(b//a))
        rule,step='GP',b//a
        fn=lambda x:x*step
    terms=[a]
    for _ in range(1,n):
        terms.append(fn(terms[-1]))
    need(terms[:3]==[a,b,c])
    return rule,step,terms[-1],sum(terms),max(0,sum(terms)-stock)


def expected(rows,revision):
    answer={}
    for j,row in enumerate(rows,5):
        active=row if j!=5 or revision is None else (*row[:5],revision)
        tag,rate,end,total,short=rolled(active)
        fields=(*active,tag,rate,end,total,total,short,'ADD' if short else 'READY')
        for col,v in zip('ABCDEFGHIJKLM',fields,strict=True):
            answer[f'{col}{j}']=v
    for col in 'JKL':
        answer[col+'11']=sum(answer[col+str(i)] for i in range(5,11))
    return answer


def grid(raw):
    table='{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
    office='{urn:oasis:names:tc:opendocument:xmlns:office:1.0}'
    with zipfile.ZipFile(BytesIO(raw)) as z:
        need(z.read('mimetype')==b'application/vnd.oasis.opendocument.spreadsheet')
        xml=ET.fromstring(z.read('content.xml'))
    sheets=xml.findall('.//'+table+'table')
    need(len(sheets)==1)
    records={}
    formulas={}
    for r,row in enumerate(sheets[0].findall(table+'table-row'),1):
        if r>11:break
        need(row.get(table+'number-rows-repeated','1')=='1')
        x=0
        for el in row:
            copies=int(el.get(table+'number-columns-repeated','1'))
            for _ in range(min(copies,13-x)):
                ref=chr(65+x)+str(r)
                x+=1
                if el.tag!=table+'table-cell':
                    continue
                if table+'formula' in el.attrib:
                    formulas[ref]=el.attrib[table+'formula']
                if el.get(office+'value-type')=='float':
                    v=float(el.attrib[office+'value'])
                    need(v.is_integer())
                    records[ref]=int(v)
                else:
                    records[ref]=el.get(office+'string-value',''.join(el.itertext()))
            if x==13:break
    need(set(formulas)=={c+str(i) for c in 'KLM' for i in range(5,11)}|{'J11','K11','L11'})
    return records,formulas


def verify(raw,raw_card,revision,formulas):
    vals,f=grid(raw)
    need(f==formulas)
    truth=expected(read_pixels(raw_card),revision)
    for k,v in truth.items():
        if vals.get(k)!=v:
            raise ValueError('wrong field '+k)
    return truth


def identity(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()
