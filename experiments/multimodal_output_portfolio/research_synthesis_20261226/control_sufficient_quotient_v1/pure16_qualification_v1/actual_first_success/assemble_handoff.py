"""Bundle already audited originals without candidate or reference imports."""
from pathlib import Path
import base64
import hashlib
import json

ROOT=Path(__file__).resolve().parent
IDS=('K01','K02','H01','H02','D01','D02','C01','C02','W01','W02','F01','F02','R01','R02','R03','R04')

def pin(p):
    b=p.read_bytes()
    return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def put(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(raw)
    if path.read_bytes()!=raw:raise IOError('Exact local preservation failed')

def js(path,value):
    put(path,(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode())

def main():
    review=json.loads((ROOT/'INDEPENDENT_ACTUAL_REVIEW.json').read_bytes())
    if review['passed'] is not True:raise ValueError('Completed read-only audit required')
    lines=(ROOT/'originals/RETURNS.jsonl').read_bytes().splitlines(keepends=True)
    case_index=[]
    for case in IDS:
        selected=[line for line in lines if json.loads(line)['payload'].get('case')==case]
        if not selected:raise ValueError('Missing original case')
        path=ROOT/'case_outputs'/(case+'.original.jsonl')
        put(path,b''.join(selected))
        case_index.append({'case':case,'original_record_sequences':[json.loads(line)['seq'] for line in selected],
                           'raw_line_projection':True,'file':pin(path)})
    js(ROOT/'CASE_OUTPUT_INDEX.json',{'source':pin(ROOT/'originals/RETURNS.jsonl'),'cases':case_index,
        'scope':'Exact original lines selected by case; previous_sha256 refers to the complete original journal.'})
    exclude={'ACTUAL_PACKET.json','HANDOFF.json','PAYLOAD_MANIFEST.json'}
    paths=sorted(p for p in ROOT.rglob('*') if p.is_file() and p.name not in exclude)
    manifest={'schema':'ndu.quotient-pure16.actual-payload-manifest.v1',
        'members':[{'path':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size,
                    'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]}
    js(ROOT/'PAYLOAD_MANIFEST.json',manifest)
    files={};binaries={}
    for p in paths+[ROOT/'PAYLOAD_MANIFEST.json']:
        raw=p.read_bytes();rel=p.relative_to(ROOT).as_posix()
        if p.suffix=='.zip':binaries[rel]={'encoding':'base64','data':base64.b64encode(raw).decode(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
        else:files[rel]=raw.decode('utf-8')
    js(ROOT/'ACTUAL_PACKET.json',{'schema':'ndu.quotient-pure16.complete-actual-packet.v1',
        'source_commit':review['source_commit'],'source_manifest_sha256':review['source_manifest_sha256'],
        'normal_job':review['normal_job'],'status':'PASSED','files':files,'binary_files':binaries,
        'manifest':manifest,'new_candidate_or_scientific_calls':0})
    paired=ROOT.parents[1]/'ndu_learned8_pure8_evidence_review_20261226_v1'
    js(ROOT/'HANDOFF.json',{'schema':'ndu.quotient-pure16.complete-actual-handoff.v1','status':'PASSED',
        'source_commit':review['source_commit'],'source_manifest_sha256':review['source_manifest_sha256'],
        'normal_job':review['normal_job'],'normal_exit':0,'normal_complete_durable':True,
        'normal_stdout_stderr_bytes':[213,0],'actual_counts':review['actual_counts'],
        'packet':pin(ROOT/'ACTUAL_PACKET.json'),'payload_manifest':pin(ROOT/'PAYLOAD_MANIFEST.json'),
        'independent_review':pin(ROOT/'INDEPENDENT_ACTUAL_REVIEW.json'),
        'chinese_report':pin(ROOT/'ACTUAL_REVIEW_ZH.md'),'read_only_execution':pin(ROOT/'READONLY_EXECUTION.json'),
        'original_result':pin(ROOT/'originals/RESULT.json'),'original_archive':pin(ROOT/'first_qualification_q1.original.zip'),
        'original_index':pin(ROOT/'ORIGINAL_INDEX.json'),'six_reference_outputs':pin(ROOT/'SIX_REFERENCE_RETURNS.original.json'),
        'sixteen_case_outputs':pin(ROOT/'CASE_OUTPUT_INDEX.json'),'raw_journal':pin(ROOT/'originals/RETURNS.jsonl'),
        'exact_saved_arithmetic':pin(ROOT/'EXACT_SAVED_ARITHMETIC.json'),
        'reader_sources':[pin(ROOT/'read_actual_saved.py'),pin(ROOT/'assemble_handoff.py')],
        'Pure8_and_fixed_anchor_review':{'handoff':pin(paired/'HANDOFF.json'),'packet':pin(paired/'REVIEW_PACKET.json')},
        'readonly_archive_full_SHA_CRC_EOF':True,'source_originals_and_after_exact':True,
        'science_replay':0,'new_h_process_start':0,'git_changes':0,
        'scope':'Finite Fraction qualification only; Pure8 remains local readout evidence, not learned8 full NDU or hard-risk adoption.'})
    print(json.dumps({'handoff':pin(ROOT/'HANDOFF.json'),'packet':pin(ROOT/'ACTUAL_PACKET.json'),
                      'manifest_members':len(manifest['members']),'new_science':0},sort_keys=True))

if __name__=='__main__':main()
