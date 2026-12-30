from pathlib import Path
import ast,base64,gzip,hashlib,json,zipfile
B=Path('/workspace/library-files/hepta_private_ci_29c21622_work')
S=B/'runtime_hia/four_modal_joint_dual_volume_source_v1/source_package'
D=B/'runtime_hia/four_modal_joint_dual_volume_source_v1_delivery'
O=Path(__file__).resolve().parent
checks=0
def need(ok,msg):
    global checks
    if not ok:raise ValueError(msg)
    checks+=1
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def parse(b):
    def pairs(xs):
        d={}
        for k,v in xs:
            need(k not in d,'Duplicate JSON');d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pairs)
mfraw=(S/'SOURCE_MANIFEST.json').read_bytes();mf=parse(mfraw)
need(pin(mfraw)==dict(bytes=107912,sha256='984a737d378d7591331c9c9e9f049fb2d148266062a5e47282b344882130d1da'),'MF')
zraw=(D/'SOURCE_ORIGINALS.zip').read_bytes()
need(pin(zraw)==dict(bytes=6207213,sha256='bd008cc0693cefd9406d4166653095eed3bff69c6ad06768b298e42a4e56ffc5'),'ZIP')
need((D/'SOURCE_MANIFEST.json').read_bytes()==mfraw,'Delivery MF')
need(zraw[-22:-18]==b'PK\x05\x06' and zraw[-2:]==b'\0\0','ZIP EOF')
asts=0
with zipfile.ZipFile(D/'SOURCE_ORIGINALS.zip') as z:
    need(len(z.infolist())==len(set(z.namelist()))==590,'Whole ZIP count')
    need(set(z.namelist())==set(mf['files'])|{'SOURCE_MANIFEST.json'},'Membership')
    for i in z.infolist():
        b=z.read(i)
        need(i.compress_type==zipfile.ZIP_STORED and not i.flag_bits&1 and not i.is_dir(),'Regular stored member')
        need(b==(S/i.filename).read_bytes(),'Whole source/ZIP '+i.filename)
        need(pin(b)==(pin(mfraw) if i.filename=='SOURCE_MANIFEST.json' else mf['files'][i.filename]),'Whole MF pin')
        if i.filename.endswith('.py'):ast.parse(b,filename=i.filename);asts+=1
need(asts==206,'206 AST')
need(set(p.relative_to(S).as_posix() for p in S.rglob('*') if p.is_file())==set(mf['files'])|{'SOURCE_MANIFEST.json'},'Directory membership')
installer=(S/'controls/INSTALL_SOURCE.py').read_bytes()
need((D/'INSTALL_SOURCE.py').read_bytes()==installer,'Installer original')
contract=parse((D/'INSTALL_CONTRACT.json').read_bytes())
need(contract['source_manifest']==pin(mfraw) and contract['source_zip']==pin(zraw),'Source contract')
parts=[];normals=[]
for i in range(4):
    raw=(D/f'transport/{i:02d}.part').read_bytes();parts.append(raw)
    need(len(raw)<=512<<10 and pin(raw)==contract['parts'][i],'Part original')
transport=b''.join(parts)
need(transport==(D/'SOURCE_TRANSPORT.zip.gz').read_bytes() and pin(transport)==contract['transport'],'Whole transport')
need(gzip.decompress(transport)==zraw,'Whole expansion')
for i,name in enumerate(['INSTALL_STAGE0','INSTALL_STAGE1','INSTALL_STAGE2','INSTALL_STAGE3','INSTALL_INSTALL']):
    p=D/'normals'/f'{name}.normal.json';raw=p.read_bytes();n=parse(raw)
    need(n['host']=='desktop' and n['executable']=='/usr/bin/python3','Host/executable')
    need(n['args']==['-I','-B','-u','-c',installer.decode()],'Exact inline source')
    need(n['cpu_quota_percent']==100 and n['nice']==15 and n['memory_max_bytes']==(768<<20) and n['timeout_seconds']==300,'Normal resources')
    need(n['cwd']=='/home/qian-qi/HeptaRuntimeTasks' and n['env']=={},'cwd/env')
    packet=parse(n['stdin'])
    need(len(n['stdin'].encode())<=1<<20 and packet['contract']==contract,'Bounded packet')
    need(packet['mode']==('stage'+str(i) if i<4 else 'install'),'Mode')
    if i<4:need(packet['part']['index']==i and base64.b64decode(packet['part']['base64'],validate=True)==parts[i],'Part bytes')
    else:need(packet['part'] is None,'Install has no part')
    normals.append({'name':p.name,**pin(raw)})
result={'schema':'ndu.dual-volume.root.source-install-review.v1','passed':True,'checks':checks,'payloads':589,'zip_members':590,'AST':asts,'source_manifest':pin(mfraw),'source_zip':pin(zraw),'installer':pin(installer),'normal_reads':normals,'source_only_installer_authorized':True,'scientific_producer_authorized':False,'source_modules_imported':False,'scientific_functions_called':False,'new_remote_execution':None}
(O/'ROOT_SOURCE_INSTALL_REVIEW.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
