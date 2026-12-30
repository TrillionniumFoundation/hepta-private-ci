"""Generate one-use numeric sheets. Verify Calc's disk artifacts with independent readers."""
from hashlib import sha256
from pathlib import Path
import json
import os
import random
import select
import subprocess
import zipfile
from xml.etree import ElementTree as ET
import openpyxl

HERE=Path(__file__).resolve().parent
BUILD='2c87e51eeaa2b413ff4ae097b2705eea1995d8e5'
HEADERS={'LibreOfficeKit.h':'f00a1db7fbf5b1accb5139f05451cc98bc0777566c2d4886058d4209bbbb2488',
         'LibreOfficeKitEnums.h':'e9051ce6f4cbe3650afe679d8a757894db798a78afe2c45133b506c35cc78d83',
         'LibreOfficeKitInit.h':'8c31a6d734081d7e55ce9b7de25bf65474b6e348c1f378331c68cde6c90067a2',
         'LibreOfficeKitTypes.h':'62534a5f692c327b0be1b6c0331ca160347e815f6f702cf3faf6a5cea44d6464'}
ROWS=('Maple','Cedar','Birch','Pine','Ash','Oak')
COLS=('Pens','Mugs','Bags')


def need(ok,message):
    if not ok:
        raise ValueError(message)


def compile_kit(folder,headers):
    for name,pin in HEADERS.items():
        need(sha256((headers/'LibreOfficeKit'/name).read_bytes()).hexdigest()==pin,'header mismatch')
    executable=folder/'calc-driver'
    subprocess.run(['g++','-std=c++17','-O2','-Wall','-I'+str(headers),str(HERE/'organ_loop_kit.cpp'),
                    '-o',str(executable),'-ldl','-l:libseccomp.so.2','-pthread'],check=True,timeout=60)
    return executable


class Kit:
    def __init__(self,exe,program,folder,role):
        need(role in ('editor','reader'),'role')
        home=folder/role
        home.mkdir(mode=0o700)
        env=dict(HOME=str(home),TMPDIR=str(home),LD_LIBRARY_PATH=str(program),PATH='/usr/bin:/bin',
                 SAL_USE_VCLPLUGIN='svp',SAL_DISABLE_OPENCL='1',SAL_DISABLE_CUPS='1',LANG='C.UTF-8')
        self.proc=subprocess.Popen([str(exe),str(program),role],cwd=folder,env=env,
                                    stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        self.done=False
        try:
            line=self.read()
            need(line.startswith('READY '),'missing Kit version')
            self.version=json.loads(bytes.fromhex(line[6:]))
            need(self.version['BuildId']==BUILD,'different Calc installation')
        except BaseException:
            self.finish(False)
            raise

    def read(self):
        signal,_,_=select.select([self.proc.stdout],[],[],60)
        need(signal,'Calc timed out')
        raw=self.proc.stdout.readline(16384)
        need(raw and raw.endswith(b'\n'),'Calc stopped')
        return raw.decode().strip()

    def command(self,op):
        self.proc.stdin.write((op+'\n').encode('ascii'))
        self.proc.stdin.flush()
        return self.read()

    def open(self,number,variant):
        line=self.command(f'open {number} {variant}')
        need(line.startswith('TABLE '),'missing table')
        cells=bytes.fromhex(line[6:]).decode().splitlines()
        mat=[r.split('\t') for r in cells]
        need(len(mat)==8 and all(len(r)==5 for r in mat),'wrong matrix')
        return [[int(v) if i and j else v for j,v in enumerate(row)] for i,row in enumerate(mat)]

    def close(self):
        need(self.command('close')=='CLOSED','Calc close')

    def finish(self,clean):
        if self.done:
            return
        self.done=True
        try:
            if clean:
                need(self.command('quit')=='DONE' and self.proc.wait(timeout=20)==0,'Calc shutdown')
        finally:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(timeout=10)
            self.proc.stdin.close()
            self.proc.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self,t,v,tb):
        self.finish(t is None)


def formulae():
    return {**{f'E{i}':f'SUM(B{i}:D{i})' for i in range(2,8)},
            **{f'{c}8':f'SUM({c}2:{c}7)' for c in 'BCDE'}}


def totals(matrix):
    m=[r[:] for r in matrix]
    for r in m[1:7]:
        r[4]=sum(r[1:4])
    m[7]=['Total']+[sum(row[col] for row in m[1:7]) for col in range(1,5)]
    return m


def fixture(folder,number,scenario,seed):
    rng=random.Random(seed+scenario*97)
    rows=list(ROWS)
    cols=list(COLS)
    rng.shuffle(rows)
    rng.shuffle(cols)
    wanted=ROWS[scenario%6]
    other=ROWS[(scenario+1)%6]
    column=COLS[scenario%3]
    value=120+7*scenario
    m=[['Station',*cols,'Total']]
    for name in rows:
        m.append([name,*[rng.randint(2,39) for _ in cols],0])
    m.append(['Total',0,0,0,0])
    r,s=rows.index(wanted)+1,rows.index(other)+1
    c=cols.index(column)+1
    m[s][c]=m[r][c] # A wrong row would still change the grand total by exactly the requested amount.
    m=totals(m)
    path=folder/f'sheet{number}.xlsx'
    need(not path.exists(),'existing fixture')
    book=openpyxl.Workbook()
    sheet=book.active
    sheet.title='Inventory'
    for row in m:
        sheet.append(row)
    for ref,formula in formulae().items():
        sheet[ref]='='+formula
    book.save(path)
    book.close()
    return m,(wanted,column,value),other


def update(matrix,request):
    name,kind,value=request
    i=[r[0] for r in matrix].index(name)
    j=matrix[0].index(kind)
    need(1<=i<=6 and 1<=j<=3 and 100<=value<=999,'unsupported edit')
    new=[r[:] for r in matrix]
    new[i][j]=value
    return totals(new),i,j


def verify_xml(path,m):
    # No calls into Calc or openpyxl. Validate every numeric value and formula in the ZIP itself.
    ns='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    with zipfile.ZipFile(path) as z:
        root=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
        raw=root.findall(f'{ns}sheetData/{ns}row/{ns}c')
        cells={v.attrib['r']:v for v in raw}
        need(len(cells)==len(raw)==40,'extra or missing cell')
        wanted=formulae()
        for i in range(1,9):
            for j,col in enumerate('ABCDE'):
                ref=f'{col}{i}'
                node=cells[ref]
                fn=node.findtext(ns+'f')
                need(fn==wanted.get(ref),'formula mismatch '+ref)
                if i>=2 and j>=1:
                    need(node.attrib.get('t','n')=='n' and float(node.findtext(ns+'v'))==m[i-1][j],
                         'wrong numeric value '+ref)
    return len(wanted)


def verify(reader,folder,n,revision,m):
    path=folder/('sheet'+str(n)+('.edited.xlsx' if revision==1 else '.undo.xlsx'))
    need(path.is_file() and not path.is_symlink() and path.stat().st_size>0,'no saved file')
    prior=sha256(path.read_bytes()).digest()
    grid=reader.open(n,revision)
    reader.close()
    need(prior==sha256(path.read_bytes()).digest(),'reader modified workbook')
    book=openpyxl.load_workbook(path,read_only=True,data_only=True)
    try:
        need(book.sheetnames==['Inventory'],'worksheet list')
        sheet=book.active
        values=[list(r) for r in sheet.values]
    finally:
        book.close()
    need(grid==values==m,'reopen or independent reader mismatch')
    need(verify_xml(path,m)==10,'formulas')
    return grid
