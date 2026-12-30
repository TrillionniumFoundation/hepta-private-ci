"""Own private Calc workbooks only. No macros, remote endpoints, user profiles or screen access."""
import os,sys,time,json,secrets,subprocess,tempfile,re,hashlib
from pathlib import Path
import openpyxl,xlsxwriter
def need(x,n):
    if not x:raise ValueError(n)
def fingerprint(b):return hashlib.sha256(b).hexdigest()
def dump(p,x):
    with p.open('xb') as f:
        f.write(json.dumps(x,ensure_ascii=True,separators=(',',':')).encode('ascii'))
        f.flush()
        os.fsync(f.fileno())

def calc(path,work,fmt):
    work.mkdir(mode=0o700)
    profile=work/'profile'
    profile.mkdir(mode=0o700)
    env=dict(os.environ,HOME=str(work),XDG_CONFIG_HOME=str(work),XDG_CACHE_HOME=str(work),
        XDG_DATA_HOME=str(work),SAL_USE_VCLPLUGIN='svp',TMPDIR=str(work))
    env.pop('DISPLAY',None)
    env.pop('WAYLAND_DISPLAY',None)
    cmd=['soffice','-env:UserInstallation='+profile.as_uri(),'--headless','--nologo','--norestore',
         '--nodefault','--nofirststartwizard','--convert-to',fmt,'--outdir',str(work),str(path)]
    p=subprocess.run(cmd,cwd=work,env=env,capture_output=True,timeout=45)
    dest=work/(path.stem+'.'+fmt)
    need(p.returncode==0 and dest.is_file(),'conversion '+fmt)
    return dest

def table(data,folder):
    os.umask(0o077)
    started=time.monotonic()
    rows=json.loads(data.read_bytes())
    need(len(rows)==264 and all(len(x)==7 for x in rows),'bound')
    fields=['Case','Subject','Round','Mode','Current reply','Requested history','Source round','Instruction',
        'Accepted','Stored','Origin','Version','Requested']
    expected=[];live_values=[]
    for i,(a,b,c,d,e,h,requested) in enumerate(rows):
        t=i%11
        need(a=='C%03d'%(1+i//11) and c=='T'+str(t),'order')
        need(re.fullmatch("[a-z ]{1,40}",b) and re.fullmatch("[a-z0-9 '-]{0,121}",e),'text')
        need(re.fullmatch('[ -~]{1,256}',h),'sentence')
        need(d in (('SET','ASK'),('VIEW','ASK'),('SET','ASK'),('ASK',),('ASK',),('ASK',),('READ',),('UNDO',),('READ',),('UNDO',),('READ',))[t],'mode')
        need(bool(e)==(d in ('SET','VIEW')),'guard')
        if t==0:
            old=live=e
            origin='T0' if e else ''
            version='R0'
        if d=='SET' and t==2:
            live,origin,version=e,'T2','R1'
        if d=='UNDO' and version==requested=='R1':
            live,origin,version=old,('T0' if old else ''),'R2'
        need(requested==(version if t in (6,10) else 'R1' if 7<=t<=9 else '-'),'epoch')
        history=live if d=='READ' and version==requested else ''
        marker=origin if history else ''
        expected.append([a,b,c,d,e,e,history,marker,requested])
        live_values.append([live,origin,version])
    folder=folder.resolve()
    folder.mkdir(mode=0o700)
    src=folder/'state.xlsx'
    with xlsxwriter.Workbook(src,{'strings_to_urls':False,'strings_to_formulas':False}) as doc:
        sheet=doc.add_worksheet('State')
        style=doc.add_format(dict(bold=True,bg_color='#153953',font_color='white'))
        sheet.write_row(0,0,fields,style)
        sheet.set_column(0,3,14)
        sheet.set_column(4,6,24)
        sheet.set_column(7,7,90)
        sheet.set_column(8,12,18,None,dict(hidden=True))
        sheet.freeze_panes(1,2)
        for i,r in enumerate(rows):
            sheet.write_row(i+1,0,r[:4])
            for k,v in [(7,r[5]),(8,r[4]),(12,r[6])]:sheet.write_string(i+1,k,v)
            n=i+2
            root=n-i%11
            prior='J'+str(n-1) if i%11 else '""'
            tag='K'+str(n-1) if i%11 else '""'
            ordinal='L'+str(n-1) if i%11 else '"R0"'
            undo=f'AND(D{n}="UNDO";M{n}="R1";{ordinal}="R1")'
            formulas={
                4:f'=IF(OR(D{n}="SET";D{n}="VIEW");I{n};"")',
                5:f'=IF(AND(D{n}="READ";M{n}=L{n});J{n};"")',
                6:f'=IF(F{n}="";"";K{n})',
                9:f'=IF(D{n}="SET";I{n};{prior})' if i%11==0 else f'=IF({undo};J{root};IF(D{n}="SET";I{n};{prior}))',
               10:f'=IF(D{n}="SET";C{n};{tag})' if i%11==0 else f'=IF({undo};K{root};IF(D{n}="SET";C{n};{tag}))',
               11:f'=IF({undo};"R2";IF(AND(D{n}="SET";C{n}="T2");"R1";{ordinal}))'}
    
            for k,v in formulas.items():sheet.write_formula(i+1,k,v.replace(';',','),None,'')
    # Embedded results are intentionally blank. Reopening must evaluate the formulas.
    blank=openpyxl.load_workbook(src,data_only=True)['State']
    need(all(blank.cell(i+2,12).value is None for i in range(len(rows))),'no cached answers')
    path=calc(src,folder/'writer','ods')
    first=fingerprint(path.read_bytes())
    dest=calc(path,folder/'reader','xlsx')
    need(first==fingerprint(path.read_bytes()),'no input change')
    sheet=openpyxl.load_workbook(dest,data_only=True)['State']
    reader=openpyxl.load_workbook(dest,data_only=False)['State']
    hidden=set()
    for x in reader.column_dimensions.values():
        if x.hidden:hidden.update(range(x.min,x.max+1))
    need(set(range(9,14))<=hidden and not set(range(1,9))&hidden,'visibility')
    out=[]
    for i,r in enumerate(rows):
        got=[]
        for k in range(13):
            cell=sheet.cell(i+2,k+1)
            need(cell.data_type!='e','formula error')
            if k in (4,5,6,9,10,11):need(reader.cell(i+2,k+1).data_type=='f','formula survives')
            got.append(cell.value or '')
        row=got[:4]+[got[8]]+got[4:7]+[got[12]]
        need(row==expected[i] and got[7]==r[5] and got[9:12]==live_values[i],'readback '+str(i))
        out.append(row)
    dump(folder/'readback.json',out)
    # Only a subject, control fields and accepted location text reach the test application.
    wire=''.join('\t'.join(x)+'\n' for x in out).encode('ascii')
    with (folder/'wire.bin').open('xb') as f:f.write(wire)
    def state(t):return fingerprint(''.join('\t'.join(out[i][:2]+live_values[i])+'\n' for i in range(t,len(out),11)).encode('ascii'))
    receipt=dict(episodes=len(rows)//11,rows=len(out),formulas=6*len(out),independent_profiles=2,
        source_hash_unchanged=True,uncached_formula_inputs=True,exact=True,wire=fingerprint(wire),baseline=state(0),edited=state(2),
        after_rejections=state(5),undo=state(10),revisions=sum(a[0]!=b[0] for a,b in zip(live_values[::11],live_values[2::11])),
        ask_blank=sum(x[3]=='ASK' and not any(x[4:8]) for x in out),
        stale_blank=sum(not any(x[4:8]) for x in out[8::11]),hidden_internal_columns=5,
        history_reads=sum(bool(x[6]) for x in out),history_tagged=sum(bool(x[7]) for x in out),
        declines=sum(x[3]=='ASK' for x in out),seconds=round(time.monotonic()-started,3))
    need(state(2)==state(5) and state(7)==state(10) and state(2)!=state(0) and all(a[:2]==b[:2] for a,b in zip(live_values[::11],live_values[10::11])),'snapshots')
    dump(folder/'handoff.json',receipt)
    return receipt
if __name__=='__main__':
    print(json.dumps(table(*map(Path,sys.argv[1:])),sort_keys=True))
