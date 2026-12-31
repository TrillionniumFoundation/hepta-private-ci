"""Local synthetic integrity checks. This is not a benchmark score."""
from pathlib import Path
import sys,tempfile,os,json,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
import sheet_control as ctl
import sheet_store as st
import sheet_run as run
import sheet_judge as judge
from sheet_math import propose
from sheet_split import check
def run_tests(folder,deps):
    engine=ctl.Native(deps)
    matrix=ctl.weights()
    text=['Do not sum anything. Instead count these cells.','combine strings, do not sort.','please never combine. sort these rows.']
    for q in text:
        for mode in ('main','reset','reverse'):
            a=ctl.calculate(q,mode,engine,matrix);b=ctl.calculate(q,mode)
            check(a==b,'numeric host')
    neg=ctl.calculate(text[0],engine=engine,matrix=matrix)
    check(neg['count']>0 and neg['sum']<0,'scope')
    for s in range(32):
        for e in range(16):
            x=engine('address',s,e)
            check(x==s*16+e,'table')
            packet=ctl.packets()[x]
            inc=(packet>>2)&31
            delta=inc*65536 if packet&2 else inc
            for h in [0,5,65536,2**32-65536]:
                check(engine('append',h,packet)==h+delta,'word')
    rows={'Grid':{'A1':'Score','A2':10,'A3':15,'A4':21}}
    tests=[('Sum A2:A4 into A5.',46),('Average A2:A4 into A5.',46/3),('Count A2:A4 into A5.',3),('Maximum of A2:A4 into A5.',21)]
    wins=0
    for msg,expected in tests:
        result,trace=propose({'sheets':rows,'targets':[('Grid','A5')],'kind':'Cell','instruction':msg},engine,matrix)
        got=result['main'].get(('Grid','A5'))
        wins+=int(type(got)in(int,float)and math.isclose(got,expected))
    with tempfile.TemporaryDirectory(dir=folder,prefix='selftest-')as tmp:
        root=Path(tmp)
        probe=st.smoke(root)
        a=root/'date.xlsx';b=root/'literal.xlsx';c=root/'restored.xlsx'
        import datetime
        old={'Example':{'B3':datetime.datetime(2000,1,1)}}
        st.build(a,old);patch={('Example','B3'):27182818}
        changed,_,undo=st.revise(a,b,patch,patch)
        back,_,_=st.revise(b,c,undo,patch)
        check(changed['Example']['B3']==27182818 and back==old,'value type')
        probe['date_number_restore']=True
    rejected=0
    for entry in [
        dict(status='saved',edits=[]),dict(status='noop',edits=[[0,['number',4]]]),
        dict(status='saved',edits=[[2,['number',3]]]),dict(status='saved',edits=[[0,['number',0]],[0,['number',5]]]),
        dict(status='saved',edits=[[0,['number',1]]])]:
        try:judge.unpack(entry,[1])
        except ValueError:rejected+=1
    check(rejected==5,'negative')
    check(judge.sign(0,0)==1 and judge.sign(3,0)==0.25,'sign')
    return dict(program=engine.details(),exhausted_addresses=512,accumulations=2048,integrity=probe,
        negatives=rejected,synthetic_arithmetic=dict(n=len(tests),correct=wins))
if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(run_tests(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True))