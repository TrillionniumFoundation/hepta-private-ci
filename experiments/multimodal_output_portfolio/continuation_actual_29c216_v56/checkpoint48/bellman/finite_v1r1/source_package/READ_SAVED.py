"""Fresh saved verification; no producer/fixture/control-kernel import.

H bodies remain complete original JSON strings. Lifecycle floats stay in
LIFECYCLE.json; the exact mathematical RESULT contains only its byte pin.
"""
import argparse
import io
import json
import math
from fractions import Fraction as F
from pathlib import Path, PurePosixPath
import struct
import sys
import traceback
import zipfile

PACKAGE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(PACKAGE/'source'),str(PACKAGE/'saved')]
from finite_runtime import ROOT,Budget,Writer,pin,plain,source_check,archive_read
from finite_io import dumps,loads,pairs
from verify_control import verify,exact
from reference_enumeration import enumerate_all
import saved_registry as registry


def need(condition,message):
    if condition is not True:raise ValueError(message)


def metadata(raw):
    def finite_number(token):
        value=float(token)
        if not math.isfinite(value):raise ValueError('Finite metadata float')
        return value
    def nonfinite(token):raise ValueError('Nonfinite metadata constant')
    need(type(raw) in (str,bytes) and len(raw)<=4<<20,'Bounded original JSON text')
    return json.loads(raw,object_pairs_hook=pairs,parse_float=finite_number,parse_constant=nonfinite)


def integer(value,low,high,label):
    need(type(value) is int and low<=value<=high,label)
    return value


def fields(value,names,label):
    need(type(value) is dict and set(value)==set(names),label)


def sha(value):
    need(type(value) is str and len(value)==64 and all(c in '0123456789abcdef' for c in value),'Whole SHA-256 literal')
    return value


def resources(value,closing):
    want={'CPU_limit':[90,120],'AS_limit':256<<20,'FSIZE_limit':4<<20,
          'NOFILE_limit':64,'CORE_limit':0,'total_write_limit':32<<20,'archive_limit':4<<20,
          'work_seconds':120,'close_seconds':60,'absolute_seconds':180,'closing':closing,
          'actual_runtime_host':'rog','cloud_runtime_attestation':None}
    fields(value,tuple(want)+('wall_seconds','cpu_seconds','affinity','nice'),'Complete resource record')
    need(exact({k:value[k] for k in want},want),'Exact typed registered resource contract')
    for key,limit in (('wall_seconds',180),('cpu_seconds',120)):
        need(type(value[key]) is float and math.isfinite(value[key]) and 0<=value[key]<=limit,
             'Finite measured elapsed resource '+key)
    affinity=value['affinity']
    need(type(affinity) is list and len(affinity)==1,'One actual affinity CPU')
    integer(affinity[0],0,1<<20,'Strict integer affinity ID')
    integer(value['nice'],15,19,'Strict actual nice level')
    return value


def source_bundle(raw,before):
    """Expand the archived source and join every byte to the installed tree."""
    need(type(raw) is bytes and 22<=len(raw)<=4<<20,'Complete bounded source ZIP')
    need(raw[-22:-18]==b'PK\x05\x06','Source ZIP ends at its ordinary no-comment EOCD')
    disk,cd_disk,n_disk,n_all,cd_size,cd_at,comment=struct.unpack('<4H2IH',raw[-18:])
    need(disk==cd_disk==comment==0 and n_disk==n_all and cd_at+cd_size==len(raw)-22,
         'Single source ZIP, no trailing archive')
    stored={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        need(not z.comment and len(infos)==len(set(names))==n_all and 2<=len(infos)<=33,
             'Complete unique bounded source member set')
        need(sum(i.file_size for i in infos)<=4<<20,'Source expanded bytes cap')
        position=0
        for info in infos:
            name=info.filename;path=PurePosixPath(name)
            need(type(name) is str and name==path.as_posix() and not path.is_absolute()
                 and all(p not in ('','.','..') for p in path.parts) and '\\' not in name
                 and len(name.encode())<=192 and len(path.parts)<=6 and not info.is_dir()
                 and (info.external_attr>>16)&0o170000 in (0,0o100000)
                 and info.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
                 and info.flag_bits&9==0 and not info.extra and not info.comment,
                 'Canonical regular source member without encrypted/descriptor/extra fields')
            need(info.header_offset==position and raw[position:position+4]==b'PK\x03\x04',
                 'Contiguous source local records')
            n,e=struct.unpack('<HH',raw[position+26:position+30])
            need(e==0 and raw[position+30:position+30+n]==name.encode(),
                 'Exact UTF-8 source name, no local extra')
            position+=30+n+e+info.compress_size
            integer(info.file_size,0,4<<20,'Bounded source member bytes')
            body=z.read(info)
            need(len(body)==info.file_size,'Source complete member EOF and CRC')
            stored[name]=body
        need(position==cd_at,'Source central directory follows every complete local member')
    need(set(stored)==set(before['files'])|{'SOURCE_MANIFEST.json'},'All installed source members, no omissions')
    manifest_raw=stored['SOURCE_MANIFEST.json'];manifest=metadata(manifest_raw)
    need(exact(pin(manifest_raw),before['manifest']) and exact(manifest['files'],before['files']),
         'Archived source manifest and installed before manifest are identical')
    for name,body in stored.items():
        need(body==(PACKAGE/name).read_bytes(),'Archived source bytes equal installed file '+name)
        if name!='SOURCE_MANIFEST.json':
            need(exact(pin(body),before['files'][name]),'Every archived source payload pin '+name)
    need(raw==(ROOT/'SOURCE_ORIGINALS.zip').read_bytes(),
         'The producer saved the exact installed original source ZIP')
    return {'archive':pin(raw),'manifest':pin(manifest_raw),'members':len(stored),
            'all_member_bytes_joined_to_installed_sources':True}


def lifecycle(raw,before,archive_pin):
    need(type(raw) is bytes and len(raw)<=256<<10,'Finite complete actual lifecycle input')
    data=metadata(raw)
    fields(data,('schema','normal','start','status','read_pages'),'Whole lifecycle input')
    need(data['schema']=='ndu.finite-bellman.saved-input.v1'
         and all(type(data[k]) is str for k in ('normal','start','status'))
         and type(data['read_pages']) is list and 1<=len(data['read_pages'])<=16
         and all(type(x) is str for x in data['read_pages']),'Original H JSON texts, not lossy projections')
    n,s,t=(metadata(data[k]) for k in ('normal','start','status'))
    expected={'host':'rog','executable':'/usr/bin/python3',
        'args':['-I','-B','-u',str(ROOT/'source_package/RUN_FINITE.py'),'--source-manifest-sha256',before['manifest']['sha256']],
        'cwd':str(ROOT),'timeout_seconds':210,'memory_max_bytes':536870912,
        'cpu_quota_percent':100,'nice':15,'idempotency_key':'ndu-bellman-gap-finite-29c21622-v1-run'}
    need(exact(n,expected),'Exact typed reviewed producer normal form')
    need(type(s) is dict and type(t) is dict and type(s.get('job')) is dict,'Complete H start/status objects')
    job=s['job']
    need(type(s.get('reused')) is bool and s.get('audit_recorded') is True
         and job.get('launch_state') in ('launched','launch_unknown')
         and job.get('host')=='rog' and job.get('execution_mode')=='operator'
         and exact(job.get('env_keys'),[])
         and all(exact(job.get(k),n[k]) for k in ('args','cwd','executable','idempotency_key')),
         'One exact operator H identity, including authoritative same-key reconciliation')
    need(type(job.get('id')) is str and 1<=len(job['id'])<=128,'Actual job ID')
    integer(job.get('request_fingerprint'),0,(1<<64)-1,'Whole exact u64 request fingerprint')
    integer(job.get('created_unix_ms'),0,(1<<63)-1,'Strict creation time integer')
    sha(job.get('request_digest'))
    integer(t.get('exit_code'),0,0,'Exit code zero is int, never bool')
    need(t.get('job_id')==job['id'] and t.get('state')=='succeeded'
         and t.get('output_complete') is True and t.get('output_durable') is True
         and t.get('timed_out') is False and t.get('cancelled') is False
         and t.get('automatic_retry') is False and t.get('terminal_publication_confirmed') is True,
         'Actual durable successful producer termination without automatic retry')
    integer(t.get('terminal_publication_protocol'),1,1,'Strict publication protocol integer')
    streams={'stdout':bytearray(),'stderr':bytearray()};ends={};page_pins=[]
    for original in data['read_pages']:
        page=metadata(original);need(type(page) is dict and page.get('job_id')==job['id'],'Every log page has the same job')
        page_pins.append(pin(original.encode()))
        for name,whole in streams.items():
            part=page[name]
            fields(part,('bytes_hex','eof','next_offset','offset','size','text'),'Whole public stream page')
            for key in ('offset','next_offset','size'):
                integer(part[key],0,256<<10,'Strict bounded stream integer '+key)
            need(type(part['eof']) is bool and type(part['text']) is str
                 and type(part['bytes_hex']) is str and len(part['bytes_hex'])%2==0
                 and all(c in '0123456789abcdef' for c in part['bytes_hex']),'Exact stream scalar types')
            chunk=bytes.fromhex(part['bytes_hex'])
            need(part['offset']==len(whole) and part['next_offset']==len(whole)+len(chunk)
                 and part['next_offset']<=part['size'] and part['text']==chunk.decode('utf-8')
                 and (not part['eof'] or part['next_offset']==part['size']),
                 'Lossless actual stream offsets, EOF and UTF-8')
            if name in ends and ends[name][1]:
                need(not chunk and part['size']==ends[name][0] and part['eof'] is True,
                     'A completed stream cannot resume')
            whole.extend(chunk);ends[name]=(part['size'],part['eof'])
    for name,whole in streams.items():
        counts=t['log_bytes'][name]
        fields(counts,('seen','stored'),'Whole stream byte accounting')
        for key in counts:integer(counts[key],0,256<<10,'Strict stream byte count')
        need(exact(ends.get(name),(len(whole),True))
             and exact(counts,{'seen':len(whole),'stored':len(whole)})
             and t['log_synced'][name] is True and t['log_truncated'][name] is False
             and t['log_errors'][name] is None,'Whole synchronized untruncated actual logs')
    need(not streams['stderr'],'Successful producer has empty stderr')
    receipt=metadata(bytes(streams['stdout']));local_raw=(ROOT/'run_v1/RECEIPT.json').read_bytes()
    local=metadata(local_raw)
    fields(receipt,('schema','passed','error','preservation_errors','archive','source_manifest','resources',
                    'actual_runtime_host','cloud_runtime_attestation'),'Complete producer receipt')
    need(exact(receipt,local) and receipt['schema']=='ndu.finite-bellman.receipt.v1'
         and receipt['passed'] is True and receipt['error'] is None
         and exact(receipt['preservation_errors'],[]) and exact(receipt['archive'],archive_pin)
         and exact(receipt['source_manifest'],before['manifest']) and receipt['actual_runtime_host']=='rog'
         and receipt['cloud_runtime_attestation'] is None,'Actual stdout, local receipt and both whole byte pins')
    resources(receipt['resources'],True)
    return {'job_id':job['id'],'normal':n,'normal_original':pin(data['normal'].encode()),
            'start_original':pin(data['start'].encode()),'status_original':pin(data['status'].encode()),
            'read_pages_original':page_pins,'receipt':receipt,'local_receipt_original':pin(local_raw),
            'stdout':pin(bytes(streams['stdout'])),'stderr':pin(bytes(streams['stderr'])),
            'request_fingerprint':job['request_fingerprint'],'reused':s['reused'],
            'automatic_retry':False,'global_first_run_assertion':None}


def qualification(graph,a,e):
    initial=a['initial_gap_interval'];name=graph['case'];flags={}
    need(type(name) is str and name in registry.CASES,'Only a registered semantic case')
    if name in ('equal_stops','reset_exact_tie'):
        flags['exact_zero_gap']=exact(initial,(F(0),F(0)))
        flags['ties_keep_original_policy']=exact(a['interval_safe_policy'],graph['policy'])
    if name=='all_action_own_children':
        flags['own_and_optimal_child_backups_differ']=not exact(a['own']['actions']['r0']['flow:U'],a['optimal']['actions']['r0']['flow:U'])
        flags['positive_initial_gap']=initial[0]>0
    if name=='alias_opposite_reset':
        flags['strict_local_alias_conflict']=any(exact(x['nodes'],('r0','r1')) and x['eta'][0]>0 for x in a['feature_aliases'])
        flags['strict_enumerated_feature_gap']=e['feature_gap'][0]>0
    if name=='shared_reset':flags['reset_error_coefficient_one']=a['node_error_bounds']['r0']==a['node_error_bounds']['r1']==a['node_error_bounds']['b0']>0
    if name=='unreachable_local_improvement':
        flags['strict_local_change']=bool(a['strict_local_changes'])
        flags['no_global_change']=exact(a['improved']['initial']['value'],a['own']['initial']['value'])
        flags['exact_global_optimality']=exact(initial,(F(0),F(0)))
    if name=='skew_probability':
        lp=a['continuation_bounds']['r0']['flow:U']['lp'];flags['probability_sensitive_bound_is_tighter']=lp['value']<max(lp['errors'])
    need(all(v is True for v in flags.values()),'All declared strict-Boolean semantic properties')
    need(e['optimal_initial'][0]<=a['optimal']['initial']['value'][1]
         and a['optimal']['initial']['value'][0]<=e['optimal_initial'][1],'Exhaustive optimum intersects verified enclosure')
    for policy in e['policies']:
        need(all(policy['values'][k][0]<=a['optimal']['values'][k][1] for k in graph['nodes']),
             'All policies below optimum upper bounds')
    current=[p for p in e['policies'] if exact(p['policy'],graph['policy'])]
    need(len(current)==1,'Exactly one enumerated current policy')
    need(current[0]['initial'][0]<=a['own']['initial']['value'][1]
         and a['own']['initial']['value'][0]<=current[0]['initial'][1],'Independent current-policy enclosure')
    return {'case':name,'checks':flags,'policies':e['complete_policy_count'],
            'all_enumerated_policies_checked':True,'initial_gap_interval':initial,'feature_gap':e['feature_gap']}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source-manifest-sha256',required=True)
    parser.add_argument('--archive-sha256',required=True);args=parser.parse_args()
    sha(args.source_manifest_sha256);sha(args.archive_sha256)
    budget=Budget();before=source_check(PACKAGE,args.source_manifest_sha256)
    need(PACKAGE==ROOT/'source_package','Exact installed source package')
    writer=Writer(ROOT/'saved_v1',budget);error=None;preservation=[];archive=None
    try:
        original=sys.stdin.buffer.read((256<<10)+1);writer.raw('INPUT.original.json',original)
        producer_path=ROOT/'run_v1/ORIGINALS.zip';producer_raw=producer_path.read_bytes()
        need(len(producer_raw)<=4<<20 and pin(producer_raw)['sha256']==args.archive_sha256,'Whole producer archive bytes')
        actual=lifecycle(original,before,pin(producer_raw))
        actual_descriptor=writer.raw('LIFECYCLE.json',plain(actual))
        files=archive_read(producer_path,args.archive_sha256)
        need(producer_path.read_bytes()==producer_raw,'Producer archive stable during complete read')
        writer.raw('PRODUCER_ORIGINALS.zip',producer_raw)
        source_before=metadata(files['SOURCE_BEFORE.json']);source_after=metadata(files['SOURCE_AFTER.json'])
        need(exact(source_before,before) and exact(source_after,before),'Complete typed matching before/after source set')
        source_archive=source_bundle(files['SOURCE_ORIGINALS.zip'],before)
        request=metadata(files['REQUEST.json'])
        need(exact(request,{'argv':actual['normal']['args'][3:],'source_manifest':before['manifest'],
                           'provider':'host','host':'rog','cloud_execution_claimed':False,'automatic_retry':False}),
             'Complete REQUEST joins actual normal argv, source, provider, host and no-retry scope')
        resource_before=resources(metadata(files['RESOURCE_BEFORE.json']),False)
        process=metadata(files['PROCESS.json'])
        fields(process,('passed','error','resources','source_manifest'),'Whole producer PROCESS')
        need(process['passed'] is True and process['error'] is None
             and exact(process['source_manifest'],before['manifest']),'Successful source-bound PROCESS')
        process_resource=resources(process['resources'],True)
        final_resource=actual['receipt']['resources']
        for name in ('wall_seconds','cpu_seconds'):
            need(resource_before[name]<=process_resource[name]<=final_resource[name],'Monotone measured resource '+name)
        need(exact(resource_before['affinity'],process_resource['affinity'])
             and exact(process_resource['affinity'],final_resource['affinity'])
             and resource_before['nice']==process_resource['nice']==final_resource['nice'],
             'Affinity and nice stable through bounded producer close')
        result=loads(files['RESULT.json'])
        positive=[];semantic=[];analyses={};graphs={};total_policies=0
        expected={'REQUEST.json','SOURCE_BEFORE.json','SOURCE_ORIGINALS.zip','RESOURCE_BEFORE.json',
                  'SOURCE_AFTER.json','RESULT.json','PROCESS.json','FILE_INDEX.json'}
        need(exact(registry.COUNTS,(36,36,4,8,8,4,36,36)) and sum(registry.COUNTS)==168,
             'Independent fixed per-case and total enumeration registry')
        for i,name in enumerate(registry.CASES):
            budget.check();stem='CASE%02d'%i
            for suffix in ('.INPUT.json','.ANALYSIS.json','.CHECKS.json','.ENUMERATION.json'):expected.add(stem+suffix)
            graph=loads(files[stem+'.INPUT.json']);analysis=loads(files[stem+'.ANALYSIS.json'])
            need(type(graph) is dict and type(graph.get('case')) is str and graph['case']==name
                 and name not in graphs,'Fixed unique case order and identity')
            checked=verify(graph,analysis)
            need(exact(checked,loads(files[stem+'.CHECKS.json'])),'Full typed saved math verification')
            enumeration=enumerate_all(graph)
            need(exact(enumeration,loads(files[stem+'.ENUMERATION.json'])),'All independent exhaustive originals')
            integer(enumeration['complete_policy_count'],registry.COUNTS[i],registry.COUNTS[i],
                    'Exact registered case policy count')
            need(type(enumeration['policies']) is list and len(enumeration['policies'])==registry.COUNTS[i]
                 and enumeration['case']==name,'Complete fixed enumeration rows')
            total_policies+=enumeration['complete_policy_count']
            positive.append(checked);semantic.append(qualification(graph,analysis,enumeration))
            analyses[name]=analysis;graphs[name]=graph
        need(tuple(graphs)==registry.CASES and len(set(graphs))==8 and total_policies==168,
             'Exactly all eight registered cases and 168 policies')
        negatives=[]
        need(len(registry.NEGATIVES)==18 and len(set(registry.NEGATIVES))==18,'Exactly eighteen registered negatives')
        for i,(case,kind) in enumerate(registry.NEGATIVES):
            budget.check();name='NEGATIVE%02d.json'%i;expected.add(name);record=loads(files[name])
            need(exact(registry.verify_negative_record(i,record,analyses[case]),case),
                 'Complete four-part negative identity and independently reconstructed mutation')
            # verify_negative_record independently invokes recreate(base,kind)
            # and exact() on the whole object; never RUN_FINITE.negative.
            reason=None
            try:verify(graphs[case],record['mutated_analysis'])
            except ValueError as ex:reason=str(ex)
            need(type(reason) is str and record['rejected'] is True and exact(reason,record['reason']),
                 'The complete registered negative is independently rejected with the saved reason')
            negatives.append({'kind':kind,'reason':reason})
        need(set(files)==expected and len(files)==58,'All and only complete registered producer originals')
        a,b=analyses['skew_probability'],analyses['skew_atom_permutation']
        permutation=all(exact(a[k],b[k]) for k in ('node_error_bounds','initial_gap_interval')) and all(
            exact(a[phase]['values'],b[phase]['values']) for phase in ('own','optimal','improved'))
        expected_result={'schema':'ndu.finite-bellman.result.v1','passed':True,'source_manifest':before['manifest'],
            'positive':positive,'semantic':semantic,'negative':negatives,'permutation_invariant':True,
            'graphs':8,'enumerated_policies':168,'new_model_or_codec_calls':0,'actual_runtime_host':'rog',
            'cloud_runtime_attestation':None,'real_DS_actual_qualified':False,'all_originals_retained':True}
        need(permutation is True and exact(result,expected_result),'Whole strict-typed producer result join')
        after=source_check(PACKAGE,args.source_manifest_sha256);need(exact(before,after),'Reader sources unchanged')
        checked={'schema':'ndu.finite-bellman.saved-result.v1','passed':True,'source_manifest':before['manifest'],
            'actual_lifecycle':actual_descriptor,'source_archive':source_archive,
            'positive':positive,'semantic':semantic,'negative':negatives,'permutation_invariant':True,
            'archive_members':len(files),'graphs':8,'policies':168,'registered_negatives':18,
            'per_case_policies':registry.COUNTS,'all_originals_read':True,
            'all_source_members_joined':True,'request_and_whole_receipt_pins_joined':True,
            'typed_negative_reconstruction_complete':True,'producer_kernel_imported':False,
            'real_DS_actual_qualified':False}
        writer.raw('RESULT.json',dumps(checked));writer.raw('SOURCE_AFTER.json',plain(after))
    except BaseException as ex:error={'type':type(ex).__name__,'message':str(ex),'traceback':traceback.format_exc()}
    finally:
        budget.close()
        try:writer.raw('PROCESS.json',plain({'passed':error is None,'error':error,'resources':budget.record()}))
        except BaseException as ex:preservation.append(repr(ex))
        try:archive=writer.archive()
        except BaseException as ex:preservation.append(repr(ex))
        receipt={'schema':'ndu.finite-bellman.saved-receipt.v1','passed':error is None and not preservation,
                 'error':error,'preservation_errors':preservation,'archive':archive,'resources':budget.record()}
        writer.raw('RECEIPT.json',plain(receipt));print(json.dumps(receipt,ensure_ascii=False,allow_nan=False),flush=True)
    return 0 if receipt['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
