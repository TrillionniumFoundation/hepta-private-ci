"""Publish only a projection of already-saved diagnostic results; byte archive."""
from pathlib import Path
import hashlib,json,zipfile
R=Path(__file__).resolve().parent
E=R/'execution_v1';O=E/'recovered'
def digest(b):return hashlib.sha256(b).hexdigest()
def rawpin(p):
    b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=digest(b))
def write(p,x):p.write_text(json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2)+'\n')
result=json.loads((O/'RESULT.private.json').read_text());assert result['complete'] is True
rows=[]
for c in result['cases']:
    snapshots=[]
    for s in c['root_and_saved_first_hit_snapshots']:
        snapshots.append(dict(state_index=s['state_index'],tick=s['state']['tick'],legal_mask=s['legal_mask'],
            arms={arm:{k:v[k] for k in ('action','Q','belief','logit','saved_occupancy')} for arm,v in s['arms'].items()}))
    rows.append(dict(ordinal=c['ordinal'],case_id=c['case_id'],split=c['split'],
        selection_reason_posthoc=c['selection_reason_posthoc'],changed_state_count=len(c['all_changed_state_indices']),
        snapshots=snapshots,laws=c['laws']))
summary=dict(schema='hepta.fresh512-four-cases-public-saved-projection.v1',complete=True,
    raw_result=rawpin(O/'RESULT.private.json'),source_protocol=rawpin(R/'PROTOCOL_FROZEN.json'),
    original_science_job='1a29f129b97-d253-c263',diagnostic_job='1a29f2874ff-d253-c3b3',
    posthoc_exposed_cases=True,no_new_confirmation=True,no_new_model_DP_PMF_BFS=True,
    candidate_selection_or_tuning=False,primary_fresh512_risk_gate_passed=False,
    comparisons=['exact_active versus parent; all other original arms retained in main confirmation archive'],
    counts=result['counts'],cases=rows)
write(R/'PUBLIC_SUMMARY.json',summary)
readback=json.loads((E/'OUTPUT_READBACK_ORIGINAL.json').read_text());files=json.loads(readback['content'][0]['text'])['files']
for f in files:
    b=(O/Path(f['path']).name).read_bytes();assert b==f['text'].encode() and digest(b)==f['sha256'] and len(b)==f['size']
write(R/'FULL_BYTE_READBACK.json',dict(complete=True,files=[{k:f[k] for k in ('path','size','sha256','version')} for f in files],
    original_job='1a29f2874ff-d253-c3b3',original_stdout_bytes=379,original_stderr_bytes=0,science_reruns=0))
private=R/'private_delivery';private.mkdir(exist_ok=True)
selected=[R/n for n in ('README.zh.md','diagnose_saved.py','prepare_delivery.py','PROTOCOL_FROZEN.json',
    'INPUT_INDEX_FROZEN.json','H_REQUEST_FROZEN.json','PUBLIC_SUMMARY.json','FULL_BYTE_READBACK.json')]
selected+=sorted(p for p in E.rglob('*') if p.is_file())
entries=[]
for p in selected:
    b=p.read_bytes();entries.append(dict(name=str(p.relative_to(R)),bytes=len(b),sha256=digest(b)))
manifest=dict(schema='hepta.fresh512-posthoc-private-archive.v1',files=entries,original_four_case_payloads_external=True,
    main_archive_sha256='5d1979dbe29f0cde037139caa7b1ef203a8beb65c92b3dbe290721c65b89dae5')
mb=(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n').encode()
zp=private/'Hepta_B49_Fresh512_Four_Posthoc_Cases_20261222_0b80.private.zip'
with zipfile.ZipFile(zp,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p,row in zip(selected,entries):z.writestr(row['name'],p.read_bytes())
    z.writestr('ARCHIVE_MANIFEST.private.json',mb)
with zipfile.ZipFile(zp) as z:
    assert len(z.infolist())==len(entries)+1
    for row in entries:
        b=z.read(row['name']);assert len(b)==row['bytes'] and digest(b)==row['sha256']
    assert z.read('ARCHIVE_MANIFEST.private.json')==mb
receipt=dict(complete=True,archive=rawpin(zp),members_CRC_verified=len(entries)+1,
    member_contents_SHA_verified=len(entries),external_original_case_payloads=True,science_reruns=0,
    remote_upload='pending',library='not uploaded; existing quota limit')
write(private/'ARCHIVE_RECEIPT.json',receipt)
print(json.dumps(receipt,separators=(',',':')))
