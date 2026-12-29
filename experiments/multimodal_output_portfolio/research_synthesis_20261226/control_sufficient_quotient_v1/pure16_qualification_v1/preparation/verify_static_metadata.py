"""Read only saved metadata/ZIP bytes; no candidate imports or evaluations."""
from pathlib import Path
import base64
import hashlib
import io
import json
import zipfile

ROOT = Path(__file__).resolve().parent.parent
PREP = ROOT / 'preparation'
REMOTE = '/home/qian-qi/work/ndu-control-quotient-fraction-29c21622-20261226-v1'


def sha(raw): return hashlib.sha256(raw).hexdigest()


def mcp(name):
    data = json.loads((PREP / name).read_bytes())
    if data.get('isError'): raise ValueError('original tool error')
    blocks = [b['text'] for b in data['content'] if b['type'] == 'text']
    if len(blocks) != 1: raise ValueError('one original text result')
    return json.loads(blocks[0])


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f: f.write(raw)
    if path.read_bytes() != raw: raise ValueError('readback')
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}


def main():
    packet_raw = (ROOT / 'SOURCE_PACKET.json').read_bytes()
    if sha(packet_raw) != '4497ec969f8720002d8e2e2a419ee8b89e38bdf8ba1172a87a45f2d1e9483049':
        raise ValueError('original frozen packet')
    packet = json.loads(packet_raw)
    normal = mcp('ROG_STATIC_STATUS.original.json')
    if (normal['job_id'] != '1a2b4f765e3-d253-370ca' or normal['state'] != 'succeeded'
            or normal['exit_code'] != 0 or not normal['output_complete']
            or not normal['output_durable'] or normal['timed_out']
            or any(normal['log_truncated'].values())):
        raise ValueError('actual normal final gate')
    logs = mcp('ROG_STATIC_LOGS.original.json')
    streams = {}
    for name in ('stdout','stderr'):
        item=logs[name]; raw=bytes.fromhex(item['bytes_hex'])
        if (not item['eof'] or item['offset'] != 0 or item['next_offset'] != len(raw)
                or item['size'] != len(raw) or raw.decode() != item['text']
                or normal['log_bytes'][name]['stored'] != len(raw)
                or normal['log_bytes'][name]['seen'] != len(raw)):
            raise ValueError('actual complete stream')
        streams[name] = save(PREP / ('normal.'+name+'.original.txt'),raw)
    if streams['stdout']['bytes'] != 376 or streams['stderr']['bytes'] != 0:
        raise ValueError('fixed observed stream sizes')
    rows = mcp('ROG_STATIC_READBACK.original.json')['files']
    by_path = {r['path']:r for r in rows}
    if len(rows) != 16 or len(by_path) != 16: raise ValueError('all16 readback members')
    exact = []
    for name, value in packet['files'].items():
        row = by_path[REMOTE+'/'+name]; raw=row['text'].encode()
        if raw != value.encode() or sha(raw) != row['sha256'] or len(raw) != row['size']:
            raise ValueError('actual original source bytes differ')
        exact.append({'path':name,'bytes':len(raw),'sha256':sha(raw),'remote_version':row['version']})
    for name in ('preparation/STATIC_REPORT.json','STATIC_HANDOFF.json'):
        row=by_path[REMOTE+'/'+name];raw=row['text'].encode()
        if sha(raw)!=row['sha256'] or len(raw)!=row['size']: raise ValueError('new metadata identity')
        save(PREP / 'rog_readback' / name,raw)
    report=json.loads(by_path[REMOTE+'/preparation/STATIC_REPORT.json']['text'])
    handoff=json.loads(by_path[REMOTE+'/STATIC_HANDOFF.json']['text'])
    if (report['status']!='PASSED' or report['materialized_original_members']!=14
            or report['AST_compile_count']!=6 or report['candidate_imports']!=0
            or report['case_evaluations']!=0 or report['scientific_runs']!=0):
        raise ValueError('actual AST-only report')
    archive=mcp('ROG_STATIC_ARCHIVE_READ.original.json')
    raw=base64.b64decode(archive['data_base64'],validate=True)
    if (not archive['eof'] or archive['offset']!=0 or archive['size']!=59593
            or archive['next_offset']!=59593 or len(raw)!=59593
            or sha(raw)!=archive['chunk_sha256']
            or sha(raw)!='c1fcdb50b4976349e02b0f0462d4f4e75ee8b6e845ae808e5e2a4a53367f40a1'):
        raise ValueError('full archive identity')
    archive_info=save(PREP/'preparation.original.zip',raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len({x.filename for x in infos})!=len(infos) or sum(x.file_size for x in infos)>1024*1024:
            raise ValueError('bounded duplicate-free archive')
        if z.testzip() is not None: raise ValueError('archive CRC')
        manifest=json.loads(z.read('preparation/FILE_MANIFEST.json'))
        expected={r['path'] for r in manifest['files']}|{'preparation/FILE_MANIFEST.json'}
        if expected!=set(z.namelist()): raise ValueError('complete archive membership')
        for row in manifest['files']:
            b=z.read(row['path'])
            if len(b)!=row['bytes'] or sha(b)!=row['sha256']: raise ValueError('archive member SHA')
        if z.read('SOURCE_PACKET.original.json')!=packet_raw: raise ValueError('original packet archive')
        for name,value in packet['files'].items():
            if z.read(name)!=value.encode(): raise ValueError('archive source bytes')
        before=json.loads(z.read('preparation/SOURCE_EXPECTED.json'))
        after=json.loads(z.read('preparation/SOURCE_AFTER.json'))
        want=[{k:r[k] for k in ('path','bytes','sha256')} for r in before['files']]
        if after['files']!=want: raise ValueError('source before/after exact metadata')
        if z.read('preparation/PREPARE_SOURCE.original.py')!=(PREP/'prepare_rog_source_only.py').read_bytes():
            raise ValueError('actual original preparer source')
        for name in ('preparation/FILE_MANIFEST.json','preparation/SOURCE_EXPECTED.json',
                     'preparation/SOURCE_AFTER.json','preparation/INPUT_IDENTITY.json'):
            save(PREP/'rog_readback'/name,z.read(name))
        member_count=len(infos)
    controls=[]
    for name in ('ROG_STATIC_REQUEST.original.json','ROG_STATIC_START.original.json',
                 'ROG_STATIC_STATUS.original.json','ROG_STATIC_LOGS.original.json',
                 'ROG_STATIC_READBACK.original.json','ROG_STATIC_ARCHIVE_READ.original.json',
                 'prepare_rog_source_only.py','ROG_STATIC_PREPARER_WRITE_REQUEST.json',
                 'ROG_STATIC_PREPARER_WRITE_RETURN.original.json'):
        p=PREP/name;b=p.read_bytes();controls.append({'path':str(p),'bytes':len(b),'sha256':sha(b)})
    result={'schema':'ndu.quotient-fraction.actual-static-handoff.v1',
        'status':'SOURCE_MATERIALIZED_AST_ONLY_NORMAL_SUCCEEDED',
        'job_id':normal['job_id'],'host':'rog','normal':normal,'streams':streams,
        'source_directory':REMOTE+'/source','source_originals':exact,
        'actual_report':{'path':REMOTE+'/preparation/STATIC_REPORT.json',
          'bytes':by_path[REMOTE+'/preparation/STATIC_REPORT.json']['size'],
          'sha256':by_path[REMOTE+'/preparation/STATIC_REPORT.json']['sha256']},
        'actual_handoff':{'path':REMOTE+'/STATIC_HANDOFF.json',
          'bytes':by_path[REMOTE+'/STATIC_HANDOFF.json']['size'],
          'sha256':by_path[REMOTE+'/STATIC_HANDOFF.json']['sha256']},
        'archive':dict(handoff['archive'],local_copy=archive_info['path'],members=member_count,
                       all_crc_sha_and_original_bytes_independently_verified=True),
        'source_manifest_sha256':packet['source_manifest_sha256'],
        'original_packet_sha256':sha(packet_raw),'controls':controls,
        'AST_compile_count':6,'candidate_imports':0,'case_evaluations':0,
        'scientific_runs':0,'actual_publication_written':False,
        'qualification_start_performed':False,'frozen_source_or_plan_changed':False,
        'next_action':'Root review/publication and actual one-run binding; no execution by this preparation'}
    info=save(ROOT/'ACTUAL_STATIC_HANDOFF.json',(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps({'handoff':info,'job':normal['job_id'],'exit_code':normal['exit_code'],
        'streams':[streams[k]['bytes'] for k in ('stdout','stderr')],
        'archive':result['archive'],'source_members':14,'AST':6,'science':0},sort_keys=True))


if __name__=='__main__': main()
