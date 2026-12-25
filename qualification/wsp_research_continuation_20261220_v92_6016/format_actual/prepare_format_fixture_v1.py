"""Build the exact V92 overlay with unchanged baseline formatting support."""
from pathlib import Path
import hashlib
import json
import zipfile

H = Path(__file__).resolve().parent
OLD = H.parent/'root_wsp_v91_continuation'
OUT = H/'format_actual'
OUT.mkdir(exist_ok=False)
source = (OLD/'format_publication_once.py').read_text()
assert hashlib.sha256(source.encode()).hexdigest() == '16f0fc127ae7c53967b5cef0506cc45cfd8b7006deae3872ee2399bc92746287'
new = source.replace('wsp601614-v91-publication-format-20261220','wsp601614-v92-publication-format-20261220').replace('wsp-v91-actual-just-fmt-v1','wsp-v92-actual-just-fmt-v1')
assert new.count('wsp601614-v92-publication-format-20261220') == 1
(H/'format_publication_once.py').write_text(new)
old_index = json.loads((OLD/'format_actual/FORMAT_INPUT_MANIFEST.json').read_text())
mapping = json.loads((H/'PUBLICATION_MAP.private.json').read_text())
canonical = old_index['canonical_report_path']
members = {}
items = []
with zipfile.ZipFile(OLD/'format_actual/FORMAT_INPUTS.zip') as z:
    for e in old_index['files']:
        if e['role'] != 'baseline':continue
        raw = z.read(e['member'])
        assert (len(raw),hashlib.sha256(raw).hexdigest()) == (e['bytes'],e['sha256'])
        if e['path'] == canonical:
            raw = (OLD/'publication_document'/Path(canonical).name).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == '8604935bfab9f9033ded30a9b73f32c72c7900e72c485628356b4d1def168416'
        members[e['member']] = raw
        items.append({**e,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
for e in mapping:
    raw = (H/'publication_tree'/e['path']).read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest()) == (e['bytes'],e['sha256'])
    member = 'publication/'+e['path']
    assert member not in members
    members[member] = raw
    items.append({'member':member,'path':e['path'],'role':'publication','bytes':len(raw),'sha256':e['sha256']})
index = {'schema':'wsp-v92-format-fixture-v1','canonical_report_path':canonical,
         'base_commit':'0165888e00d3cd32848626a44a520ab24be93874','files':items}
index_raw = (json.dumps(index,sort_keys=True,indent=2)+'\n').encode()
(OUT/'FORMAT_INPUT_MANIFEST.json').write_bytes(index_raw)
members['FORMAT_INPUT_MANIFEST.json'] = index_raw
assert len(members)<250 and sum(map(len,members.values()))<16777216
with zipfile.ZipFile(OUT/'FORMAT_INPUTS.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,raw in sorted(members.items()):
        zi=zipfile.ZipInfo(name,date_time=(2026,12,20,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED
        zi.external_attr=0o100600<<16;z.writestr(zi,raw)
raw=(OUT/'FORMAT_INPUTS.zip').read_bytes()
assert len(raw)<=8388608
freeze={'bundle_bytes':len(raw),'bundle_sha256':hashlib.sha256(raw).hexdigest(),
        'source_bytes':len(new.encode()),'source_sha256':hashlib.sha256(new.encode()).hexdigest(),
        'members':len(members),'publication_files':len(mapping),'unpacked_bytes':sum(map(len,members.values())),
        'only_source_changes':['owned output root V91 to V92','result schema label V91 to V92'],
        'resource_and_validation_limits_unchanged':True,'new_scientific_calls':0}
(OUT/'FORMAT_FREEZE.json').write_text(json.dumps(freeze,indent=2)+'\n')
print(json.dumps(freeze))
