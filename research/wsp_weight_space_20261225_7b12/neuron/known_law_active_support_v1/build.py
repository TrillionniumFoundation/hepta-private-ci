"""Byte-only preparation and AST closure check. No scientific module import."""
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parent
MATH = ROOT.parent
BASE = MATH.parent


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def write_json(path, data):
    raw=(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return pin(raw)


def main():
    inputs, reused = ROOT/'inputs', ROOT/'reused'
    inputs.mkdir();reused.mkdir()
    references={}
    full=MATH/'joint_law_full_horizon_v2'
    for name in ('CLOSURE_LAYOUT.private.json','AUGMENTED_KEYS.private.json','PROGRAM.private.json','world.json.gz'):
        references[name]=full/'inputs'/name
    for i in range(4):
        references['CLOSURE_PART%d.private.bin'%i]=full/'inputs'/('CLOSURE_PART%d.private.bin'%i)
    bundle=BASE/'runtime/root_lottery_v1/bundle'
    for label in ('safe','global','e6'):
        references[label+'.policy']=bundle/(label+'.policy')
        for law in ('learned_exact','archived_independent'):
            name=law+'_'+label+'.pmf.bin';references[name]=bundle/name
    references['BUNDLE_MANIFEST.json']=bundle/'MANIFEST.json'
    work=MATH/'known_law_budget_lp_v1/run_local_v1/work'
    references['LP_RESULT.json']=work/'RESULT.json'
    for name in ['DUALS.private.bin','QUALIFICATION.json']+['ETA_PART%02d.json'%i for i in range(16)]:
        references['LP_'+name]=work/name
    references['LP_SAVED_AUDIT.json']=MATH/'known_law_budget_lp_saved_audit_v1/run/RESULT.json'
    input_pins={}
    for name, source in references.items():
        raw=source.read_bytes()
        assert len(raw)<=4*1024**2 and not source.is_symlink()
        with (inputs/name).open('xb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.chmod(inputs/name,0o600)
        input_pins[name]=pin(raw)
    write_json(ROOT/'INPUT_PINS.json',{'schema':'hepta-active-support-input-pins-v1','files':input_pins})
    write_json(ROOT/'INPUT_REFERENCES.json',{'schema':'hepta-active-support-input-origins-v1',
        'files':{name:{'source':str(path),**input_pins[name]} for name,path in references.items()},
        'new_original_numeric_decodes_during_preparation':0})
    source_pins={}
    for name in ('input_contract.py','evidence.py','evidence_decode.py','io_tools.py','quantize.py'):
        source=full/'code'/name;raw=source.read_bytes();ast.parse(raw,filename=name)
        with (reused/name).open('xb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        source_pins[name]={'source':str(source),**pin(raw),'byte_equal_original':True}
    write_json(ROOT/'REUSED_SOURCE_PINS.json',{'files':source_pins,'new_probability_DP':0})
    code=('graph_core.py','risk_core.py','evidence_io.py','input_loader.py','qualification.py','driver.py')
    members={name:(ROOT/name).read_bytes() for name in code}
    members.update({'reused/'+name:(reused/name).read_bytes() for name in source_pins})
    members.update({'inputs/'+name:(inputs/name).read_bytes() for name in input_pins})
    for name in ('PROTOCOL.json','INPUT_PINS.json'):
        members[name]=(ROOT/name).read_bytes()
    for name,raw in members.items():
        if name.endswith('.py'):ast.parse(raw,filename=name)
    inner=(json.dumps({'schema':'hepta-active-support-inner-manifest-v1',
        'files':{name:pin(raw) for name,raw in sorted(members.items())}},sort_keys=True,separators=(',',':'))+'\n').encode()
    members['INNER_MANIFEST.json']=inner
    assert len(members)<=96 and sum(map(len,members.values()))<=8*1024**2
    archive=ROOT/'ACTIVE_INPUTS.private.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in sorted(members.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,25,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o100600<<16;z.writestr(info,raw)
    archive_pin=pin(archive.read_bytes());assert archive_pin['bytes']<=4*1024**2
    source=(ROOT/'source_template.py.in').read_text().replace('__ARCHIVE_SHA256__',archive_pin['sha256'])
    source=source.replace('__ARCHIVE_BYTES__',str(archive_pin['bytes'])).replace('__INNER_SHA256__',hashlib.sha256(inner).hexdigest())
    ast.parse(source,filename='SOURCE.py');(ROOT/'SOURCE.py').write_text(source)
    maximum_scientific_bytes=(2*3245834+8*4127216+8*2322480+65536+131072+2*396+2*1024**2+1060000)
    maximum_with_pending=maximum_scientific_bytes+4127216
    assert maximum_with_pending+4*65536<64*1024**2
    write_json(ROOT/'BUILD_RECEIPT.json',{'schema':'hepta-active-support-build-v1','archive':archive_pin,
        'inner_manifest':pin(inner),'members':len(members),'uncompressed_bytes':sum(map(len,members.values())),
        'original_input_files':len(input_pins),'original_input_bytes':sum(x['bytes'] for x in input_pins.values()),
        'source_entry':pin(source.encode()),'fixed_science_artifacts':25,
        'worst_scientific_artifact_bytes':maximum_scientific_bytes,
        'worst_with_one_pending_and_4_64KiB_router_files':maximum_with_pending+4*65536,
        'all_artifacts_below_4MiB':True,'new_synthetic_or_actual_calls':0,
        'prior_schema_metadata_read':{'maximum_edges_per_action':3,'maximum_tick':6,'new_DP':0}})
    files=list(code)+['MATHEMATICS.zh.md','PROTOCOL.json','build.py','run_once.py','source_template.py.in',
        'INPUT_PINS.json','INPUT_REFERENCES.json','REUSED_SOURCE_PINS.json','BUILD_RECEIPT.json','SOURCE.py',
        'ACTIVE_INPUTS.private.zip']+['reused/'+name for name in source_pins]
    freeze={'schema':'hepta-active-support-source-freeze-v1','request_id':'wsp25-7b12-known-law-active-support-v1',
        'status_at_freeze':'NOT_EXECUTED','new_qualification_DP_PMF_model_before_freeze':0,
        'files':[{'file':name,**pin((ROOT/name).read_bytes())} for name in sorted(files)]}
    freeze_pin=write_json(ROOT/'SOURCE_FREEZE.json',freeze)
    for folder in (inputs,reused,ROOT):
        fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    print(json.dumps({'freeze':freeze_pin,'archive':archive_pin,'members':len(members),
                      'new_scientific_calls':0},sort_keys=True))


if __name__=='__main__':main()
