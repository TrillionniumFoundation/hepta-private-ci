"""Synthetic controls. Invalid files are rejected statically and never opened by Calc."""
import json,sys,os,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import sheet_calc as calc
from sheet_demo import Worker,need

def negative(folder):
    hits=0
    inert=['=1+2','+2','-2','@x','https://example.invalid','甲\n乙',r'\n',' x ','\t','  ','\r','a\rb']
    for v in inert:
        need(calc.recover(calc.display(v))==v,'reversible')
    for k in range(3):
        p=folder/('invalid%d.xlsx'%k)
        with calc.xlsxwriter.Workbook(p)as book:
            out=book.add_worksheet('Selected')
            source=book.add_worksheet('Grid')
            if k==0:source.write_formula(0,0,'=1+2',None,'')
            if k==1:out.write_formula(0,0,'=1+2',None,'')
            if k==2:out.write_url(0,0,'https://example.invalid')
        try:calc.xlsx_guard(p,{},True)
        except ValueError:hits+=1
    need(hits==3,'untrusted workbook')
    w=Worker(folder)
    g=[['A','B'],['same','same'],['same','']]
    need(w('create',[g,g])==2,'db')
    w('steps',[[0,0,'APPLY',[[0,0]],'test'],[1,0,'APPLY',[[1,1]],'test']])
    a=[['0','1','1','APPLY','test','0','0','A','same'],['1','1','1','APPLY','test','1','1','B','']]
    b=[x[:] for x in a]
    b[0][5]='1'
    w('ack',b,65)
    w('ack',list(reversed(a)),65)
    w('ack',a[:1],65)
    w('ack',a+[a[0]],65)
    w('review',a,65)
    need(w('ack',a)==2 and w('review',a)==2,'empty selected cell')
    # Wrong process epoch after one in-transaction success must roll back both.
    w('steps',[[0,1,'BLANK',[],'next'],[1,0,'BLANK',[],'next']],65)
    need(w('review',a)==2,'atomic commit')
    w('steps',[[0,1,'BLANK',[],'next'],[1,1,'BLANK',[],'next']])
    w('ack',a,65)
    b=[[str(i),'2','2','BLANK','next','','','','']for i in (0,1)]
    z=[r[:]for r in b];z[0][-1]='same'
    w('ack',z,65)
    w('ack',b)
    need(w('review',b)==2,'visible stale')
    return dict(noncanonical_workbooks_refused_without_calc=hits,escape_roundtrips=len(inert),
        wrong_row_same_text_refused=True,record_swap_refused=True,missing_and_extra_refused=True,
        no_read_before_ack=True,empty_cell_distinguishable_from_abstention=True,
        second_error_rolls_back_first=True,stale_result_refused=True,only_declined_blanks_accepted=True)
def legacy(folder):
    # Reproduce the Calc cache defect without including original corpus values.
    folder.mkdir()
    src=folder/'lines.xlsx'
    v='abc\nx'
    with calc.xlsxwriter.Workbook(src,{'strings_to_formulas':False,'strings_to_urls':False})as book:
        out=book.add_worksheet('Selected')
        grid=book.add_worksheet('Grid')
        for i,s in enumerate([v,calc.display(v)]):
            grid.write_string(i,0,s)
            y='Grid!A'+str(i+1)
            out.write_formula(i,0,'=IF(LEN('+y+')=0,"",'+y+')',None,'')
    refs={'A1':'A1','A2':'A2'}
    calc.xlsx_guard(src,refs,True)
    dest=calc.calc(src,folder/'first','ods')
    calc.ods_guard(dest,refs)
    rd=calc.calc(dest,folder/'second','xlsx')
    calc.xlsx_guard(rd,refs,False)
    book=calc.openpyxl.load_workbook(rd,data_only=True,read_only=True)
    try:
        a,b=book['Selected']['A1'].value,book['Selected']['A2'].value
        need(calc.recover(b)==v,'escaped form')
        return dict(native_formula_multiline_unchanged=a==v,lf_dropped=a==v.replace('\n',''),
            reversible_form_survived=True)
    finally:book.close()

if __name__=='__main__':
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='sqa-synthetic-')as d:
        p=Path(d).resolve()
        x=negative(p)
        x.update(legacy(p/'probe'))
    print(json.dumps(x,sort_keys=True,separators=(',',':')))
