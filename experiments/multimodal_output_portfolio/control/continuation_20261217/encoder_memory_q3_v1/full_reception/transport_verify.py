import base64, hashlib, io, json, lzma, pathlib, stat, zipfile
BASE=pathlib.Path('/tmp/hepta_ndu_20261217')
HAND=json.loads((BASE/'Q3_XZ_RECEPTION_HANDOFF.json').read_text())
PART=BASE/'q3_xz_chunks'
checks=[]
def ident(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}
def ck(name, actual, expected):
    good=actual==expected
    checks.append({'name':name,'passed':good,'actual':ident(actual) if isinstance(actual,bytes) else actual,'expected':ident(expected) if isinstance(expected,bytes) else expected})
    if not good: raise ValueError(name)
def write_exact(path, raw):
    if path.exists(): ck('existing:'+str(path),path.read_bytes(),raw)
    else:
        with path.open('xb') as out: out.write(raw)
parts=[]
for i in range(78):
    tag=f'{i:04d}'
    m=json.loads((PART/(tag+'.json')).read_text())
    h=json.loads((PART/(tag+'.hraw.json')).read_text())
    ck(tag+':normal_error',h.get('isError'),False)
    v=h.get('structuredContent')
    if v is None: v=json.loads(h['content'][0]['text'])
    raw=base64.b64decode((PART/(tag+'.b64')).read_text().strip(),validate=True)
    ck(tag+':normal_bytes',base64.b64decode(v['data_base64'],validate=True),raw)
    off=i*65535; size=min(65535,5067224-off)
    for key,want in [('path',HAND['path']),('version',HAND['version']),('size',5067224),('offset',off),('next_offset',off+size),('eof',i==77)]:
        ck(tag+':'+key,v[key],want)
    ck(tag+':length',len(raw),size)
    ck(tag+':chunk_sha',hashlib.sha256(raw).hexdigest(),v['chunk_sha256'])
    ck(tag+':metadata',m,{'index':i,'offset':off,'length':size,'sha256':v['chunk_sha256'],'next_offset':off+size,'eof':i==77,'version':HAND['version']})
    parts.append(raw)
xz=b''.join(parts); xi=ident(xz)
ck('xz_identity',xi,{'bytes':5067224,'sha256':'7bbe3158d7ef2ed9173c2d025a266be1a08fd312c6d6b8de736401661dcd4623','git_blob':'e8b3b606563e45d1c9df7b1927dc58323a26dc62'})
xz_path=BASE/'q3_encoder_memory_originals_124.received.zip.xz'; write_exact(xz_path,xz)
dec=lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=64*1024*1024)
rawzip=dec.decompress(xz,max_length=28672409)
ck('xz_eof',dec.eof,True); ck('xz_no_trailing',dec.unused_data,b'')
zi=ident(rawzip)
ck('zip_bytes',zi['bytes'],28672408)
ck('zip_sha256',zi['sha256'],'2a06e048ebf102e8e2687eff79dee5c80e7cab041aff2fa475ff2b02b4c9f4ac')
zip_path=BASE/'q3_encoder_memory_originals_124.received.zip'; write_exact(zip_path,rawzip)
outdir=BASE/'q3_encoder_memory_originals_124'; outdir.mkdir(exist_ok=True)
members=[]
with zipfile.ZipFile(io.BytesIO(rawzip)) as z:
    entries=z.infolist()
    ck('member_count',len(entries),124)
    ck('unique_names',len({x.filename for x in entries}),124)
    for entry in entries:
        name=entry.filename; p=pathlib.PurePosixPath(name)
        good=(not name.startswith(('/', '\\')) and '\\' not in name and p.as_posix()==name and all(x not in ('','..','.') for x in p.parts) and not entry.is_dir())
        ck('canonical:'+name,good,True)
        ck('stored:'+name,entry.compress_type,zipfile.ZIP_STORED)
        ck('not_encrypted:'+name,bool(entry.flag_bits & 1),False)
        ck('regular:'+name,stat.S_IFMT(entry.external_attr>>16) in (0,stat.S_IFREG),True)
        body=z.read(entry); ck('size:'+name,len(body),entry.file_size)
        members.append({'name':name,**ident(body)})
        dest=outdir.joinpath(*p.parts); dest.parent.mkdir(parents=True,exist_ok=True)
        write_exact(dest,body)
ck('expanded_bytes',sum(x['bytes'] for x in members),28652308)
report={'schema':'hepta.audit.q3-xz-raw-reception.v1','complete':True,'xz':{'path':str(xz_path),**xi},'raw_zip':{'path':str(zip_path),**zi},'directory':str(outdir),'normal_chunks':78,'xz_single_stream':True,'lzma_memory_limit_bytes':64*1024*1024,'members':members,'expanded_bytes':sum(x['bytes'] for x in members),'native_errors':[],'candidate_execution':False,'crc_all_passed':True}
(BASE/'Q3_XZ_ARCHIVE_INDEX.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
(BASE/'Q3_XZ_TRANSPORT_CHECKS.json').write_text(json.dumps({'checks':checks,'passed':all(c['passed'] for c in checks)},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='members'},ensure_ascii=False))
for row in members:
    if row['name'].endswith(('manifest.json','payload_index.json')):
        d=json.loads(outdir.joinpath(*pathlib.PurePosixPath(row['name']).parts).read_text())
        print('JSON',row['name'],row['bytes'],list(d),json.dumps(d,ensure_ascii=False)[:700])
print('first_names',json.dumps([x['name'] for x in members[:12]],ensure_ascii=False))
