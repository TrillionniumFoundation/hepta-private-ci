"""Restore only frozen saved bytes; never import archived source or contact a host."""
import base64, hashlib, io, json, lzma, pathlib, stat, zipfile, zlib
BASE = pathlib.Path('/workspace/scratch/722d298732ac/.audit_tmp/shared_audio_fixed55_f32_v1')
OUT = BASE / 'full_reception'
DEST = BASE / 'actual_reception_complete'
checks = 0
def need(ok, label):
    global checks
    if not ok:
        raise ValueError(label)
    checks += 1
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def git(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        need(path.read_bytes() == raw, 'preexisting exact '+str(path))
    else:
        with path.open('xb') as stream:
            stream.write(raw)
        path.chmod(0o600)
meta = json.loads((OUT/'XZ_CHUNKS_COMPLETE.json').read_bytes())
need(len(meta['chunks']) == 70 and len({x['index'] for x in meta['chunks']}) == 70, '70 unique chunks')
whole = bytearray()
for i, row in enumerate(meta['chunks']):
    need(row['index'] == i and row['offset'] == i*65535, 'ordered offset')
    raw = base64.b64decode((OUT/'chunks'/f'{i:04d}.b64').read_bytes().strip(), validate=True)
    size = min(65535, 4556460-i*65535)
    need(len(raw) == size and row['next_offset'] == (i*65535+size) and row['eof'] == (i==69), 'chunk extent')
    need(sha(raw) == row['chunk_sha256'], 'chunk SHA')
    need(row['path'] == meta['file']['path'] and row['version'] == meta['file']['version'] and row['size'] == 4556460, 'same fixed remote version')
    whole.extend(raw)
xz = bytes(whole)
need(len(xz)==4556460 and sha(xz)=='1eb4ac1d1fba621b91c274d7657b885df11f9091fb51f6856fde4956114270a5', 'whole XZ identity')
need(git(xz)=='a62b9844d669113253ed92c348dbe88fde10cd63', 'whole XZ Git byte identity')
put(OUT/'missing57.zip.xz', xz)
decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64*1024*1024)
rawzip = decoder.decompress(xz, max_length=20022720)
need(decoder.eof and not decoder.unused_data and decoder.check==lzma.CHECK_CRC64, 'single XZ CRC64 stream no tail')
need(len(rawzip)==20022719 and sha(rawzip)=='3f26e860c0258b86c2defe3865900490bd9f52b040b77d1c3613a7265fe4fd47', 'raw ZIP identity')
need(git(rawzip)=='f5ee0f898fd4824315eaa38ebd7c27bd94032048', 'raw ZIP Git byte identity')
put(OUT/'missing57.zip', rawzip)
index_raw = (OUT/'RECEPTION_INDEX.expected.json').read_bytes()
need(len(index_raw)==19640 and sha(index_raw)=='c7c02a34125afe9699d37d609085ba8a72d39652fb068211b5b4e5c6b25daaae', 'exact prepared reception index')
index = json.loads(index_raw)
receipt = json.loads((OUT/'PACK.actual.receipt.json').read_bytes())
need(receipt['complete'] is True and receipt['missing_count']==60 and receipt['unique_count']==57, 'actual pack completion')
need(receipt['missing_bytes']==23304967 and receipt['unique_bytes']==19994715 and receipt['original_file_count']==105 and receipt['original_bytes']==35181602, 'actual receipt byte counts')
need(receipt['archive']['sha256']==sha(rawzip) and receipt['xz']['sha256']==sha(xz), 'actual receipt raw archive identities')
need(receipt['input_sha256']==index['input_sha256'] and receipt['source_sha256']==index['source_sha256'], 'source input identity')
pins = {r['name']:{'bytes':r['bytes'],'sha256':r['sha256']} for r in index['missing']}
normal = {r['name']:{'bytes':r['bytes'],'sha256':r['sha256']} for r in receipt['files']}
need(len(pins)==60 and pins==normal and len(receipt['files'])==60, 'all60 remote pack identity records')
need(all(all(type(n) is int for n in r['stat']) and len(r['stat'])==7 for r in receipt['files']), 'original integer stat records preserved')
objects = {r['name']:r for r in index['objects']}
need(len(objects)==57 and sum(o['bytes'] for o in objects.values())==19994715, '57 exact unique objects')
names = set(objects)|{'RECEPTION_INDEX.json'}
members = []
with zipfile.ZipFile(io.BytesIO(rawzip)) as archive:
    infos = archive.infolist()
    need(len(infos)==58 and len({i.filename for i in infos})==58 and {i.filename for i in infos}==names and not archive.comment, 'exact58 ZIP namespace')
    for info in infos:
        need(not info.is_dir() and info.compress_type==zipfile.ZIP_STORED and info.flag_bits&1==0 and not info.extra and not info.comment and stat.S_ISREG(info.external_attr>>16), 'safe stored regular member')
        parts = pathlib.PurePosixPath(info.filename).parts
        need(not info.filename.startswith('/') and '..' not in parts and '\\' not in info.filename, 'relative member path')
        raw = archive.read(info)
        need(len(raw)==info.file_size==info.compress_size and zlib.crc32(raw)&0xffffffff==info.CRC, 'full CRC and member size')
        if info.filename=='RECEPTION_INDEX.json':
            need(raw==index_raw, 'raw index equality')
        else:
            row=objects[info.filename]
            need(len(raw)==row['bytes'] and sha(raw)==row['sha256'], 'object SHA')
            for name in row['aliases']:
                need(name in pins and pins[name]=={'bytes':len(raw),'sha256':sha(raw)}, 'full alias relation')
                put(DEST/name, raw)
        members.append({'name':info.filename,'bytes':len(raw),'sha256':sha(raw),'crc32':f'{info.CRC:08x}','git_blob':git(raw)})
aliases=[n for r in objects.values() for n in r['aliases']]
need(len(aliases)==60 and len(set(aliases))==60 and set(aliases)==set(pins), 'exact60 alias coverage')
plan=json.loads((BASE/'reception_pack_preparation/RECEPTION_DIFF.json').read_bytes())
allrows=plan['received_primary']+plan['old_bytes_available_but_current_remote_identity_pending']+plan['missing']
allpins={r['name']:{'bytes':r['bytes'],'sha256':r['sha256']} for r in allrows}
need(len(allpins)==105 and {p.relative_to(DEST).as_posix() for p in DEST.rglob('*') if p.is_file()}==set(allpins), 'complete105 local namespace')
for name, pin in allpins.items():
    raw=(DEST/name).read_bytes()
    need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'], 'all105 complete original identity')
need(sum(p['bytes'] for p in allpins.values())==35181602, 'all105 exact original bytes')
result={'schema':'hepta.fixed55.missing57-local-byte-restoration.v1','passed':True,'checks':checks,
    'chunk_count':70,'read_attempts':len(meta['attempts']),'read_failures_preserved':sum('chunk_sha256' not in a['response'] for a in meta['attempts']),
    'host':'desktop','remote_version':meta['file']['version'],'XZ':receipt['xz'],'raw_ZIP':receipt['archive'],
    'ZIP_members':members,'restored_original_paths':60,'complete_local_original_paths':105,'complete_local_original_bytes':35181602,
    'original_receipt_integer_ns_preserved':True,'current_reuse_file_info_status':'separate pending/complete reception ledger; not inferred by this byte restorer',
    'archived_code_imports':0,'model_codec_solver_exp_log_calls':0}
out=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
put(OUT/'BYTE_RESTORATION.json',out)
print(json.dumps({'passed':True,'checks':checks,'files':105,'bytes':35181602,'report_bytes':len(out),'report_sha256':sha(out)}))
