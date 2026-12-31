"""Generate a permission-free instrument. Only public questions and two projected fields are packaged."""
import hashlib,sys,tempfile,subprocess,json,importlib.util,zipfile,struct
from pathlib import Path
D=Path(__file__).resolve().parent
C=D.parent/'joint_cross'
def sha(x):return hashlib.sha256(x).hexdigest()
def check(x):
    if not x:raise ValueError('device fixture')
def change(src,pattern,replacement):
    check(src.count(pattern)==1)
    return src.replace(pattern,replacement)
def fields(folder):
    sys.path.insert(0,str(D.parent/'joint_emit'))
    from tasks import physical,CLOCK,FIELDS,np
    a=physical(folder/'34.f32',34,CLOCK)
    b=physical(folder/'6.f32',37,FIELDS['versions'][1])
    A,B=(np.packbits(np.frombuffer(x,'u1'),bitorder='little').tobytes() for x in (a,b))
    payload=A[4092:4480]+B[4864:4864+565]
    check(len(payload)==953 and sha(payload)=='65b3fb44b3f50ea3aa8d3977f55ae37d61ac9b30df73fd87c13922fa45e5a77c')
    return payload
def reference(work,folder,questions,body):
    from tasks import native,reader,FIELDS,Session
    from verify import reference as literal,suite
    with tempfile.TemporaryDirectory() as tmp:
        model=reader(folder,6)
        library,pins=native(work,Path(tmp),model)
        q=Session(model,library)
        prim=hashlib.sha256()
        for i in range(6):
            for j in range(256):
                for k in range(256):
                    v=literal(i,j,k)
                    check(v==library[i](j,k))
                    prim.update(struct.pack('<Q',v))
        net=suite(q,6)
        check(net['count']==66048 and net['compositions']==258)
        proof='_'.join((sha(body),FIELDS['versions'][1]['weight'],prim.hexdigest(),net['answers']))
        digits=''
        answers=[]
        aliases=set()
        for i,line in enumerate(questions.decode('utf8').splitlines()):
            v=q.answer(line)
            bits=line.split(' | ')
            x=int(bits[0])
            for t in bits[1:]:
                op,n=t.split()
                aliases.add(op)
                x=literal(q.route[op],x,int(n))
            check(0<=v<343 and v==x)
            answers.append(v)
            a,b,c=v//49,v//7%7,v%7
            digits+=''.join(map(str,[a,b,c,(a+3*b+5*c+i)%7]))
        check(len(answers)==16 and len(aliases)==24)
        return dict(proof=proof,digits=digits,answers=answers,primitive=393216,suite=net,aliases=len(aliases))
def build(work,folder,out):
    check(out.is_dir() and not list(out.iterdir()))
    payload=fields(folder)
    inputs=(D/'inputs.txt').read_bytes()
    ref=reference(work,folder,inputs,payload)
    sources=json.loads((C/'BUILD.json').read_bytes())['sources']
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        p=Path(tmp)
        for name,pin in sources.items():
            data=(C/name).read_bytes()
            check(sha(data)==pin)
            (p/name).write_bytes(data)
        (p/'Epc.java').write_bytes((D/'Epc.java').read_bytes())
        (p/'epc.dat').write_bytes(payload)
        (p/'inputs.txt').write_bytes(inputs)
        a=p/'PixelProbe.java'
        hook="point=\"epc\";\n      try(java.io.InputStream field=getTargetContext().getAssets().open(\"epc.dat\");\n          java.io.InputStream inputs=getTargetContext().getAssets().open(\"inputs.txt\");\n          java.util.Scanner scanner=new java.util.Scanner(inputs,\"UTF-8\")){\n        Epc core=new Epc(field);\n        point=\"audit\";core.audit();\n        out.putString(\"proof\",core.field+\"_\"+core.stats);\n        point=\"solve\";\n        digits=core.solve(scanner.useDelimiter(\"\\\\A\").next());\n      }\n      point=\"weights\";"
        a.write_text(change(change(a.read_text(),'digits=args.getString("digits");',''),'point="weights";',hook))
        check('getString("digits")' not in a.read_text())
        b=p/'pixel_build.py'
        source=change(b.read_text(),"HERE/'PixelProbe.java')","HERE/'PixelProbe.java',HERE/'Epc.java')")
        patch="z.write(tmp/'dex/classes.dex','classes.dex')"
        source=change(source,patch,patch+"\n            for n in ('epc.dat','inputs.txt'):z.write(HERE/n,'assets/'+n)")
        source=change(source,"'AndroidManifest.xml','pixel_build.py'","'AndroidManifest.xml','pixel_build.py','Epc.java','epc.dat','inputs.txt'")
        b.write_text(source)
        subprocess.run(['javac','-Xlint:-options','--release','8','-encoding','UTF-8','-d',tmp,'Epc.java'],cwd=tmp,check=True)
        test=subprocess.check_output(['java','-classpath',tmp,'org.hepta.pixels.Epc','epc.dat','inputs.txt'],cwd=tmp)
        check(test.decode().splitlines()==[ref['proof'],ref['digits']])
        spec=importlib.util.spec_from_file_location('fixture',b)
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        apk=out/'lab.apk'
        receipt=mod.build(apk)
        with zipfile.ZipFile(apk) as z:
            check(z.read('assets/epc.dat')==payload and z.read('assets/inputs.txt')==inputs)
            check(sorted(n for n in z.namelist() if n.startswith('assets/'))==['assets/epc.dat','assets/inputs.txt'])
            check(ref['digits'].encode() not in z.read('classes.dex'))
    for name,value in [('build',receipt),('reference',ref)]:
        with (out/(name+'.json')).open('x') as f:json.dump(value,f,sort_keys=True,indent=1)
    print(json.dumps(dict(bytes=receipt['bytes'],sha256=receipt['sha256'],cpu=ref),sort_keys=True))
if __name__=='__main__':build(*map(Path,sys.argv[1:]))
