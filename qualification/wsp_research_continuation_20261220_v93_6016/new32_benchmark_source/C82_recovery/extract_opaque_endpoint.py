"""Allowlisted C82 recovery, not a quality audit. No RESULT, scores, generations or TEACHER reads."""
import hashlib, json, os, pathlib, struct, zipfile

ROOT = pathlib.Path(__file__).resolve().parent
ARCHIVE_SHA = '604289be365bdf64373d878c4a9e5d5f54b09b652881080dc417ecd15c92e6ee'
ORIGINAL_SHA = '28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28'
ALLOWED = ('EDIT_SLICES.bin','TRAINING_STATE.bin','MODEL_BEFORE.json','MODEL_CANDIDATE.json','MODEL_RESTORED.json','MODEL_FINAL.json')
REQUIRED = ('EDIT_SLICES.bin','TRAINING_STATE.bin','MODEL_CANDIDATE.json')

def sha(b): return hashlib.sha256(b).hexdigest()
def write_new(p,b):
    with p.open('xb') as f: f.write(b); f.flush(); os.fsync(f.fileno())

def main():
    ap=ROOT/'C82_COMPLETE_EVIDENCE.private.zip'
    raw=ap.read_bytes()
    if len(raw)!=3210826 or sha(raw)!=ARCHIVE_SHA: raise ValueError('archive pin')
    out=ROOT/'endpoint_only'; out.mkdir(exist_ok=False)
    members=[]; selected={}; outputs=[]
    with zipfile.ZipFile(ap) as z:
        infos=z.infolist()
        if len(infos)!=35 or len({i.filename for i in infos})!=35: raise ValueError('central directory count/uniqueness')
        for info in infos:
            name=info.filename; pp=pathlib.PurePosixPath(name)
            if pp.is_absolute() or '..' in pp.parts or '\\' in name or info.flag_bits & 1:
                raise ValueError('invalid/encrypted member')
            members.append(dict(name=name, bytes=info.file_size, compressed_bytes=info.compress_size, crc32=info.CRC))
            if pp.name in ALLOWED:
                if pp.name in selected or info.is_dir() or not 0<info.file_size<=8*1024*1024:
                    raise ValueError('allowlisted identity/size')
                selected[pp.name]=info
        if not set(REQUIRED)<=set(selected) or sum(x.file_size for x in selected.values())>8*1024*1024:
            raise ValueError('missing required endpoint or aggregate cap')
        extracted={}
        for name,info in selected.items():
            b=z.read(info) # the sole archive-content read; never a testzip/extractall
            if len(b)!=info.file_size: raise ValueError('decompression size')
            extracted[name]=b; write_new(out/name,b)
            outputs.append(dict(archive_member=info.filename, name=name, bytes=len(b), sha256=sha(b)))
    edit=extracted['EDIT_SLICES.bin']
    if len(edit)!=3*10752: raise ValueError('expected before/candidate/restored support saves')
    before,candidate,restored=edit[:10752],edit[10752:21504],edit[21504:]
    if sha(before)!=ORIGINAL_SHA or restored!=before: raise ValueError('support parent or restoration')
    words=struct.unpack('<2688I',candidate)
    if any(((w>>23)&255)==255 for w in words): raise ValueError('nonfinite candidate')
    write_new(out/'ADAM_C82_2688.f32le',candidate)
    # Identity JSON is read as identity only; no loss/accuracy/perplexity fields are consumed.
    identity=json.loads(extracted['MODEL_CANDIDATE.json'])
    if not isinstance(identity,dict) or 'canonical_parameter_manifest_sha256' not in identity:
        raise ValueError('candidate model manifest schema')
    result=dict(schema='c82-opaque-endpoint-recovery-v1', archive_bytes=len(raw), archive_sha256=sha(raw),
        central_directory=members, allowed_member_basename_policy=list(ALLOWED), extracted=outputs,
        forbidden_quality_members_read=[], teacher_records_read=0, model_calls=0,
        edit_layout={'before':[0,10752],'candidate':[10752,21504],'restored':[21504,32256]},
        parent_support_sha256=sha(before), candidate_bytes=10752,candidate_sha256=sha(candidate),
        restored_support_sha256=sha(restored), all_candidate_words_finite=True,
        candidate_parameter_manifest_sha256=identity['canonical_parameter_manifest_sha256'],
        training_state_consumption='opaque bytes and hash only; no numeric training diagnostics read')
    write_new(ROOT/'ENDPOINT_RECOVERY.private.json',(json.dumps(result,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps({k:result[k] for k in ['schema','archive_sha256','candidate_bytes','candidate_sha256','parent_support_sha256','candidate_parameter_manifest_sha256','teacher_records_read','model_calls']}))

if __name__=='__main__': main()
