"""Input-side static projection only. Checks are resource bounds, not a hostile file security guarantee."""
from pathlib import Path
import hashlib,io,zipfile,sys,re,warnings,datetime,struct
import openpyxl as xl
from openpyxl.utils import get_column_letter,column_index_from_string
from xml.etree import ElementTree as ET
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from sheet_split import check
from sheet_store import literal,bounds

INPUT_MAX=850000
UNPACK_LIMIT=32000000
N_CELLS=90000
MAX_AREA=16000
def safe_zip(blob):
    check(type(blob)is bytes and 1<len(blob)<=INPUT_MAX,'compressed size')
    with zipfile.ZipFile(io.BytesIO(blob))as z:
        infos=z.infolist()
        check(len(infos)<=4096 and sum(q.file_size for q in infos)<=UNPACK_LIMIT,'expanded size')
        check(len(set(z.namelist()))==len(infos),'duplicate entries')
        seen=0
        for m in infos:
            low=m.filename.lower()
            check(not m.flag_bits&1,'encrypted')
            if low.endswith(('.xml','.rels')):
                b=z.read(m)
                check(b'<!ENTITY'not in b.upper()and b'<!DOCTYPE'not in b.upper(),'declaration')
                if low.startswith('xl/worksheets/')and low.endswith('.xml'):
                    seen+=len(re.findall(rb'<(?:[A-Za-z_]+:)?c(?:\s|>)',b))
                    check(seen<=N_CELLS,'cell cap')
def normalized_value(v):
    if type(v)is datetime.timedelta:v=v.total_seconds()/86400.
    if type(v)is str and v=='':return None
    if type(v)is float:v=float('%.16g'%v)
    if type(v)is int and abs(v)>=10**16:v=float('%.16g'%v)
    if type(v)in (datetime.time,datetime.datetime):v=v.replace(microsecond=(v.microsecond//1000)*1000)
    return literal(v)
def static(blob):
    safe_zip(blob)
    options=dict(keep_links=False,read_only=True,keep_vba=False)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        raw=xl.load_workbook(io.BytesIO(blob),data_only=False,**options)
        cache=xl.load_workbook(io.BytesIO(blob),data_only=True,**options)
        sheets={};missing=set();formulas=0;total=0
        try:
            check(1<=len(raw.worksheets)<=64 and len(raw.worksheets)==len(cache.worksheets),'sheet count')
            for s,r in zip(raw.worksheets,cache.worksheets):
                name=s.title
                check(name==r.title and name.isprintable()and 1<=len(name)<=31,'sheet identity')
                # Iterate only existing XML rows; do not honor potentially inflated grid dimensions.
                u={}
                from openpyxl.worksheet._reader import WorkSheetParser
                def iterator(ws):
                    with ws._get_source() as stream:
                        parser=WorkSheetParser(stream,ws._shared_strings,data_only=ws.parent.data_only,
                                     epoch=ws.parent.epoch,date_formats=ws.parent._date_formats,
                                     timedelta_formats=ws.parent._timedelta_formats)
                        for _,row in parser.parse():
                            for v in row:yield v
                import itertools
                for v,cached in itertools.zip_longest(iterator(s),iterator(r)):
                    check(v is not None and cached is not None and (v['row'],v['column'])==(cached['row'],cached['column']),'value alignment')
                    total+=1
                    check(total<=N_CELLS,'cell cap')
                    local=get_column_letter(v['column'])+str(v['row'])
                    bounds(local)
                    if v['data_type']=='f':
                        formulas+=1
                        if cached['value']is None:missing.add((name,local))
                    val=normalized_value(cached['value'])
                    if val is not None:u[local]=val
                sheets[name]=u
        finally:raw.close();cache.close()
    return sheets,missing,formulas
def allowed_addresses(sheets,address,worksheet=None):
    check(isinstance(address,str)and address.strip(),'empty address')
    book={k.lower():k for k in sheets}
    check(len(book)==len(sheets),'ambiguous sheet')
    positions=[]
    for part in address.split(','):
        u=part.strip()
        if '!'in u:
            sheet,cell=u.rsplit('!',1)
        else:
            sheet=worksheet if worksheet else next(iter(sheets))
            cell=u
        check(isinstance(sheet,str),'sheet format')
        sheet=sheet.strip().strip("'").replace("''","'")
        check(sheet.lower()in book,'missing sheet')
        name=book[sheet.lower()]
        z=cell.upper().replace('$','').strip("' ").split(':')
        check(len(z)in (1,2),'range syntax')
        a,b=bounds(z[0]);c,d=bounds(z[-1])
        check(a<=c and b<=d and (c-a+1)*(d-b+1)+len(positions)<=MAX_AREA,'large area')
        positions.extend((name,get_column_letter(j)+str(i))for i in range(a,c+1)for j in range(b,d+1))
    return list(dict.fromkeys(positions))
def task(row,initial):
    s,m,f=static(initial)
    addr=allowed_addresses(s,row['answer_position'],row.get('answer_sheet'))
    return dict(instruction=row['instruction'],kind=row['instruction_type'],targets=addr,sheets=s),m,f
def fixture():
    b=xl.Workbook();s=b.active;s.title='T'
    s['A1']='letter';s['B1']=3;s['A4']='=SUM(B1:B3)';s['C8']=datetime.date(2026,1,1)
    target=io.BytesIO();b.save(target);b.close()
    rows,m,k=static(target.getvalue())
    check(k==1 and m=={('T','A4')}and rows['T']['B1']==3 and 'A4'not in rows['T'],'cache')
    check(len(allowed_addresses(rows,"'T'!$B$2:$C$3,B2"))==4,'address')
    print('fixture OK')
if __name__=='__main__':fixture()