#!/usr/bin/env python3
"""Independent saved-byte/record audit of the one frozen shared-audio CI run.

This program never imports or executes any archive member or original science
source. It has no exp/log, model, codec, solver, network, subprocess or candidate
generator. Quadratic arithmetic below verifies already recorded observations,
grid records and query vectors; it makes no additional objective queries.
"""
import collections
import hashlib
import io
import json
import lzma
import math
import os
from pathlib import Path, PurePosixPath
import stat
import struct
import sys
import traceback
import zipfile
import zlib
from fractions import Fraction as F

OUTER_BYTES = 3710303
OUTER_SHA = 'e035c1757cb048adcffbba279ad98b3836d4ca529d180b457b3b1dfb9b97d42f'
EVENT = 'dbc6afd4c4e85ff8fa9b5f51512f8da4f3a73672'
DATA = 'fe66932432d7967e2e50e3b19487f3f2a215a502'
K = 16000 * 65535**2
GRID = 1 << 192
TRAIN = ['P06_02', 'P09_01', 'P14_03', 'P08_25', 'P15_11', 'P16_02', 'P12_05', 'P22_105']
CAPS = {'source.original.py':65536, 'input.original.json':262144,
        'interval_core.original.py':16384, 'ADMISSION.json':131072,
        'PROBLEM.json':1048576, 'BRANCH.json':262144, 'BASELINE.json':131072,
        'SEARCH.jsonl':2097152, 'LINES.json':262144, 'COEFFICIENTS.json':32768,
        'RESIDUAL.i16le':32000, 'CANDIDATE.json':262144, 'GAP.json':262144,
        'RESULT.json':131072, 'RECEIPT.json':131072, 'ARTIFACT_MANIFEST.json':65536}
PINS = {
 'shared_audio_global_ce.py':(64913,'899d9846f08d4567555041645998d637cca4c1b46c9163321528f1174f8d13e5','20f6af48c18023a217e21295a8c2afdf7fb49d98'),
 'INPUT.json':(108962,'f1bfe225d0865208cd74af501bf087e623a6c54b5fc7efaa6864f014bb416390','b64842a68329ca3e812ad7af015af834c085955c'),
 'PROCESS_CI.json':(2489,'5ad5d14dba0cf63fbc0ce3f630459a516aed4617080904b7c1f8177f8663534e','4a94188aeab43919fc0e1f6e261c0026ae367253'),
 'RUN_ACTIONS.json':(6028,'cf5e4902eefa2fceb228c800f097e2020eab3605e7de6b45d6fcac8c67aa4b35','75ad04fb7aab424a5d38419fe36392200ad92e79'),
 'publish_saved_outputs.py':(14548,'cf5bcd6f4e5411d2555af6bf4361c1b351d055d9da2b92c0966cebe522797825','0f32ae530a445cb6eeb96fb15da87df8f864c7a7'),
 'workflow.yml':(14516,'bdd7e937b12fd7ebc5f90a78b061a312693cbc88e339093ac910b74acabf2f88','73a11f5068362e974639d43b16f2ada082e3fe77')}
COUNTS = collections.Counter()
SECTIONS = []


def ck(ok, section, label):
    COUNTS[section] += 1
    if not ok:
        raise AssertionError(section + ': ' + label)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def identity(b):
    return {'bytes':len(b), 'sha256':digest(b),
            'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}


def obj_pairs(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError('duplicate JSON key: '+k)
        d[k] = v
    return d


def json_data(b):
    return json.loads(b, object_pairs_hook=obj_pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def qp(v):
    ck(type(v) is list and len(v)==2 and all(type(x) is str for x in v), 'rational', 'pair schema')
    n, d = map(int, v)
    ck(d>0 and math.gcd(n,d)==1, 'rational', 'canonical reduced pair')
    return F(n,d)


def endpoint(v):
    ck(type(v) is dict and set(v)=={'numerator','denominator'}, 'rational', 'CE object endpoint')
    n,d=int(v['numerator']),int(v['denominator'])
    ck(d>0 and math.gcd(n,d)==1, 'rational', 'canonical CE endpoint')
    return F(n,d)


def qr(x):
    return [str(x.numerator),str(x.denominator)]


def pin_match(b, p, section, label):
    i=identity(b)
    ck(i['bytes']==p['bytes'] and i['sha256']==p['sha256'],section,label+' size/SHA')
    if p.get('git_blob') is not None:
        ck(i['git_blob']==p['git_blob'],section,label+' Git blob')


def zip_stored(raw, names, total, section):
    # Both actual archives are small single-disk, unencrypted STORED containers.
    ck(len(raw)>=22 and raw[-22:-18]==b'PK\x05\x06',section,'terminal EOCD/no trailing bytes')
    e=struct.unpack('<4s4H2LH',raw[-22:])
    _, disk, cddisk, localn, n, cdsize, cdoff, comment=e
    ck(disk==cddisk==0 and localn==n==len(names) and comment==0,section,'EOCD exact member count')
    ck(cdoff+cdsize==len(raw)-22,section,'central directory spans exact suffix')
    members={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        ck(len(infos)==len(names) and set(z.namelist())==set(names),section,'exact unique namespace')
        ck(sum(i.file_size for i in infos)==total,section,'expanded total')
        cursor=0
        for i in sorted(infos,key=lambda x:x.header_offset):
            p=PurePosixPath(i.filename)
            ck(not p.is_absolute() and all(x not in ('','.','..') for x in i.filename.split('/')) and '\\' not in i.filename,section,'safe member '+i.filename)
            ck(not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16),section,'regular member '+i.filename)
            ck(i.header_offset==cursor,section,'contiguous local records '+i.filename)
            h=struct.unpack_from('<4s5H3L2H',raw,cursor)
            _,ver,flag,method,tim,dat,crc,cs,us,nl,xl=h
            ck(h[0]==b'PK\x03\x04' and method==i.compress_type==0 and flag&1==0,section,'STORED/no encryption')
            if flag&8:
                ck(crc==cs==us==0,section,'streamed local header placeholders')
                cs=us=i.file_size;crc=i.CRC
            ck(crc==i.CRC and cs==us==i.file_size==i.compress_size,section,'local sizes/CRC')
            name=raw[cursor+30:cursor+30+nl]
            ck(name.decode('utf-8' if flag&2048 else 'cp437')==i.filename,section,'local name')
            start=cursor+30+nl+xl
            data=z.read(i)
            ck(raw[start:start+cs]==data and zlib.crc32(data)&0xffffffff==crc,section,'complete CRC and literal body '+i.filename)
            members[i.filename]=data
            cursor=start+cs
            if flag&8:
                descriptor=struct.unpack_from('<4s3L',raw,cursor)
                ck(descriptor==(b'PK\x07\x08',crc,cs,us),section,'exact streamed data descriptor')
                cursor+=16
        ck(cursor==cdoff,section,'no hidden local records or gaps')
        pos=cdoff
        for i in infos:
            h=struct.unpack_from('<4s6H3L5H2L',raw,pos)
            ck(h[0]==b'PK\x01\x02',section,'central signature')
            nl,xl,cl=h[10:13]
            name=raw[pos+46:pos+46+nl]
            ck(name.decode('utf-8' if h[3]&2048 else 'cp437')==i.filename and h[16]==i.header_offset,section,'central name/offset')
            ck(h[4]==0 and h[7]==i.CRC and h[8]==h[9]==i.file_size,section,'central CRC/size')
            pos+=46+nl+xl+cl
        ck(pos==cdoff+cdsize,section,'no hidden central entries')
    return members


def vli(b,p):
    value=0
    for k in range(9):
        c=b[p];p+=1;value|=(c&127)<<(7*k)
        if c<128:return value,p
    raise ValueError('invalid XZ VLI')


def xz_exact(b, expected):
    d=lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=64<<20)
    raw=d.decompress(b,max_length=len(expected)+1)
    ck(d.eof and not d.unused_data and raw==expected,'xz','one bounded stream roundtrip')
    ck(d.check==lzma.CHECK_CRC64,'xz','actual CRC64')
    ck(b[:6]==b'\xfd7zXZ\x00' and b[6:8]==b'\x00\x04','xz','header flags')
    ck(zlib.crc32(b[6:8])&0xffffffff==struct.unpack('<L',b[8:12])[0],'xz','stream-header CRC')
    hs=(b[12]+1)*4;header=b[12:12+hs]
    ck(zlib.crc32(header[:-4])&0xffffffff==struct.unpack('<L',header[-4:])[0],'xz','block-header CRC')
    flags=header[1];pos=2
    ck(flags&3==0 and flags&0x3c==0,'xz','one LZMA2 filter')
    if flags&64:_,pos=vli(header,pos)
    if flags&128:_,pos=vli(header,pos)
    fid,pos=vli(header,pos);pn,pos=vli(header,pos)
    ck(fid==33 and pn==1 and header[pos]==24,'xz','actual 16MiB LZMA2 dictionary')
    footer=b[-12:]
    ck(footer[-2:]==b'YZ' and footer[8:10]==b[6:8],'xz','footer flags')
    ck(zlib.crc32(footer[4:10])&0xffffffff==struct.unpack('<L',footer[:4])[0],'xz','footer CRC')
    ni=(struct.unpack('<L',footer[4:8])[0]+1)*4
    index=b[-12-ni:-12]
    ck(index[0]==0 and zlib.crc32(index[:-4])&0xffffffff==struct.unpack('<L',index[-4:])[0],'xz','index CRC')
    n,pos=vli(index,1);unpadded,pos=vli(index,pos);uncompressed,pos=vli(index,pos)
    ck(n==1 and uncompressed==len(expected),'xz','one indexed block and size')
    ck(12+((unpadded+3)//4)*4==len(b)-12-ni,'xz','exact block/index extent')


def run(artifact, output):
    report={'schema':'independent-shared-audio-saved-data-audit.v1',
            'run_id':50551487672,'job_id':155981375364,'event':EVENT,
            'passed':False,'scientific_execution':False,'adoption':False,
            'new_objective_queries':0,'model_calls':0,'exp_log_calls':0,
            'source_imports':0,'source_AST_calls':0,'network_calls':0}
    output.mkdir(parents=False,exist_ok=False)
    try:
        raw=artifact.read_bytes()
        ck(len(raw)==OUTER_BYTES and digest(raw)==OUTER_SHA,'outer','fixed artifact size/SHA')
        science_names=set(CAPS)
        engineering_names={'engineering_originals/'+x for x in PINS}
        outer_names={'run_01/'+x for x in science_names}|engineering_names|{
            'ENGINEERING_IDENTITY.json','exit_code.txt','publication/PACK_RECEIPT.json',
            'publication/originals.zip','publication/originals.zip.xz','worker.stderr',
            'workflow_context.txt','worker.stdout','workflow_metadata.sha256','workflow_steps.json'}
        allfiles=zip_stored(raw,outer_names,3705763,'outer')
        sci={n:allfiles['run_01/'+n] for n in science_names}
        pack=json_data(allfiles['publication/PACK_RECEIPT.json'])
        iz=allfiles['publication/originals.zip'];xz=allfiles['publication/originals.zip.xz']
        pin_match(iz,pack['zip'],'publication','inner ZIP')
        pin_match(xz,pack['xz'],'publication','inner XZ')
        ck(len(iz)==1641486 and len(xz)==199040,'publication','actual two transport sizes')
        xz_exact(xz,iz)
        inside=zip_stored(iz,science_names,1639784,'inner')
        for n in sorted(science_names):
            ck(inside[n]==sci[n],'publication','outer/inner full bytes '+n)
            ck(len(sci[n])<=CAPS[n],'caps',n)
            pin_match(sci[n],pack['originals'][n],'publication','original '+n)
        ck(sum(CAPS.values())==5192960 and sum(map(len,sci.values()))==1639784,'caps','aggregate success bound')
        ck(pack['actual_files']==16 and pack['original_bytes']==1639784 and pack['zip_log_chunks']==201,'publication','pack counts')
        for k in ['all16_scientific_outputs_complete','transport_complete','zip_roundtrip_complete','zip_log_emission_complete']:
            ck(pack[k] is True,'publication',k)
        for k in ['adoption','partial_scientific_prefix','scientific_execution','log_reception_authenticated_here']:
            ck(pack[k] is False,'publication',k)
        ck(pack['source_exit']==0 and pack['chunk_bytes']==8192 and len(pack['chunks'])==25,'publication','XZ chunk inventory')
        for c in pack['chunks']:
            chunk=xz[c['offset']:c['offset']+c['bytes']]
            ck(len(chunk)==c['bytes'] and digest(chunk)==c['sha256'],'publication','XZ chunk hash')
        ck([c['offset'] for c in pack['chunks']]==list(range(0,len(xz),8192)),'publication','XZ complete offsets')
        ck(sum(c['bytes'] for c in pack['chunks'])==len(xz),'publication','XZ complete lengths')
        docs={n:json_data(b) for n,b in sci.items() if n.endswith('.json')}
        manifest=docs['ARTIFACT_MANIFEST.json']
        ck(manifest['complete'] is True and manifest['manifest_excludes_itself'] is True and manifest['adoption'] is False,'manifest','successful status')
        ck(manifest['expected_success_file_count_including_manifest']==16 and manifest['unbound_partial_output_names']==[],'manifest','exact closed namespace')
        rows=manifest['files']
        ck(len(rows)==15 and {r['name'] for r in rows}==science_names-{'ARTIFACT_MANIFEST.json'},'manifest','15 plus itself')
        for row in rows:
            pin_match(sci[row['name']],row,'manifest',row['name'])
            ck(row['version'][2]==row['bytes'],'manifest','reported stat size '+row['name'])
        ck(sum(r['bytes'] for r in rows)==manifest['total_before_manifest']==1636682,'manifest','sum without self')
        for n,(size,sha,git) in PINS.items():
            pin_match(allfiles['engineering_originals/'+n],{'bytes':size,'sha256':sha,'git_blob':git},'engineering',n)
        ck(sci['source.original.py']==allfiles['engineering_originals/shared_audio_global_ce.py'],'engineering','source saved verbatim')
        ck(sci['input.original.json']==allfiles['engineering_originals/INPUT.json'],'engineering','INPUT saved verbatim')
        eng=json_data(allfiles['ENGINEERING_IDENTITY.json'])
        proc=json_data(allfiles['engineering_originals/PROCESS_CI.json'])
        run_doc=json_data(allfiles['engineering_originals/RUN_ACTIONS.json'])
        steps=json_data(allfiles['workflow_steps.json'])
        ck(eng['source_event_commit']==EVENT and eng['data_commit']==DATA and eng['run_id']=='50551487672' and eng['run_attempt']=='1','engineering','fixed event/data/run')
        for path,pin in eng['files'].items():
            name='workflow.yml' if path.startswith('.github/') else path.rsplit('/',1)[1]
            pin_match(allfiles['engineering_originals/'+name],pin,'engineering','engineering record '+name)
            ck(run_doc['files'][path]==pin,'engineering','RUN identity '+name)
        pin_match(allfiles['engineering_originals/RUN_ACTIONS.json'],eng['run_file'],'engineering','RUN raw identity')
        pin_match(allfiles['engineering_originals/publish_saved_outputs.py'],pack['source_identity'],'engineering','publisher receipt identity')
        ck(allfiles['exit_code.txt']==b'0\n' and allfiles['worker.stderr']==b'','runtime','exit zero and empty stderr')
        stdout=json_data(allfiles['worker.stdout'])
        result=docs['RESULT.json'];receipt=docs['RECEIPT.json'];ad=docs['ADMISSION.json'];inp=docs['input.original.json']
        ck(stdout['exit_code']==receipt['exit_code']==0 and stdout['complete'] is True and result['complete'] is True,'runtime','terminal/result/receipt complete')
        ck(stdout['status']==result['status']=='INTEGER_RESIDUAL_PROPOSED','runtime','actual scientific status')
        ck(result['candidate_available'] and result['physical_inputs_after_verified'] and receipt['complete_search_report'],'runtime','candidate and completed source reads')
        ck(result['runtime']==receipt['runtime'],'runtime','same recorded runtime')
        rt=result['runtime'];limits=proc['limits']
        ck(rt['python'].startswith('3.12.16 ') and rt['byteorder']=='little' and rt['nice']>=15,'runtime','actual Python/byteorder/nice')
        ck(rt['limits']=={'0':[550,551],'1':[4194304,4194304],'4':[0,0],'7':[64,64],'9':[1073741824,1073741824]},'runtime','recorded process hard limits')
        ck(rt['cgroup_cpu_or_memory_claimed'] is False and rt['single_process_stdlib'] is True,'runtime','no cgroup equivalence claim')
        ck(0<result['cpu_seconds']<=receipt['cpu_seconds']<limits['work_CPU_seconds'],'runtime','CPU below work budget')
        ck(0<result['wall_seconds']<=receipt['wall_seconds']<limits['work_wall_seconds']<limits['external_wall_seconds'],'runtime','wall below budgets')
        ck(0<result['observed_maxrss_bytes']<limits['RLIMIT_AS_bytes'],'runtime','observed RSS size only')
        ck(receipt['source_sha256']==PINS['shared_audio_global_ce.py'][1] and receipt['input_sha256']==PINS['INPUT.json'][1],'runtime','receipt source/input identity')
        for k in ['adoption','accepted_state_changed','natural_population_guarantee','full103_acceptance_authenticated_here']:
            ck(result[k] is False,'scope',k)
        for k in ['model_calls','encoder_calls','head_calls','actor_calls','codec_calls','autograd_calls','bias_realization_calls','development_payload_reads']:
            ck(result[k]==0,'scope','reported '+k)
        ck(result['actual_model_32_floor'] is None and result['actual_new_Q32_interval'] is None,'scope','actual model gates null')
        # Metadata step success is not a substitute for original scientific records.
        ck(set(steps)=={'admission','engineering','data','python','preflight','science','publication'},'runtime','workflow step namespace')
        ck(all(v['outcome']==v['conclusion']=='success' for v in steps.values()),'runtime','recorded workflow step conclusions')
        ck(steps['engineering']['outputs']['commit']==EVENT and steps['data']['outputs']['commit']==DATA and steps['python']['outputs']['python-version']=='3.12.16','runtime','step output identities')
        for line in allfiles['workflow_metadata.sha256'].decode().splitlines():
            h,path=line.split(None,1);name=path.strip().rsplit('/',1)[-1]
            ck(name in allfiles and digest(allfiles[name])==h,'engineering','workflow metadata digest '+name)
        ck(inp['data_commit']==eng['data_commit']==run_doc['data_source']==ad['data_commit']==DATA,'admission','one immutable data ref')
        roles=inp['roles']
        ck(len(roles)==43 and ad['logical_originals']==roles and docs['PROBLEM.json']['roles']==roles,'admission','all logical identities')
        ck(sum(r['bytes'] for r in roles.values())==ad['logical_bytes']==receipt['logical_original_bytes']==12002377,'admission','logical byte sum')
        ck(ad['physical_reads']==receipt['physical_reads'] and len(ad['physical_reads'])==10,'admission','ten same before/after identities')
        for path,pin in run_doc['physical_data'].items():
            a=ad['physical_reads'][path];b=eng['physical_data'][path]
            ck(a['bytes']==pin['bytes']==b['bytes'] and a['sha256']==pin['sha256']==b['sha256'],'admission','physical metadata '+path)
            ck(a['version'][2]==a['bytes'],'admission','physical reported size')
        embedded={}
        for name,body in inp['embedded_originals'].items():
            pin_match(body.encode(),roles[name],'admission','embedded '+name)
            embedded[name]=json_data(body)
        ck(len(embedded)==6,'admission','six exact embedded originals')
        ck(digest(inp['recovery_terminal_original_utf8'].encode())==ad['recovery_terminal_sha256'],'admission','original recovery terminal bytes')
        pin_match(sci['interval_core.original.py'],roles['interval_source'],'admission','inert interval core copy')
        p=docs['PROBLEM.json'];base=docs['BASELINE.json'];branch=docs['BRANCH.json'];cand=docs['CANDIDATE.json'];coef=docs['COEFFICIENTS.json']
        observations=p['observations'];contexts=p['contexts'];leaves=p['leaves'];pairs=p['pairs']
        ck(len(observations)==152 and len(contexts)==8 and len(leaves)==584 and len(pairs)==64,'problem','finite dimensions')
        ck(p['quality_denominator']==K and p['sample_count']==16000 and p['box']==[[-1024,1024]]*64,'problem','domain and denominator')
        ck(pairs==embedded['selector_search']['normalized_pairs'],'problem','predeclared 64 pair support/order')
        used=set()
        for pair in pairs:
            i,j=pair['i'],pair['j'];ck(0<=i<j<16000 and i not in used and j not in used,'problem','disjoint pair coordinates')
            used.update((i,j))
            ck(any(16000*k//15<=i<j<16000*(k+1)//15 for k in range(15)),'problem','pair is within one feedback bin')
        old_floor=embedded['recovery_quality']['fixed_floors']
        accepted=embedded['recovery_quality']['candidate']['contexts']
        ck(p['baseline_checkpoint']==base['checkpoint_sha256']==ad['baseline']['checkpoint_sha256']==roles['checkpoint']['sha256'],'problem','current 677d checkpoint')
        ck(p['baseline_functional_identity']==base['functional_identity']==ad['baseline']['identity_sha256']==embedded['recovery_functional']['retained']['identity_sha256'],'problem','current functional identity')
        ck(p['original_floor_checkpoint']==base['original_floor_checkpoint']==old_floor['checkpoint_sha256'],'problem','older floor checkpoint distinct')
        ck(p['original_floor_identity']==old_floor['accepted_functional_identity'] and p['baseline_checkpoint']!=p['original_floor_checkpoint'],'problem','floor provenance distinct from current')
        for s,o in enumerate(observations):
            c=s//19
            ck(o['context']==c and o['video_id']==TRAIN[c] and len(o['G'])==64,'observations','index and feature row')
            ck(all(type(g) is int and abs(g)<=2*65535 for g in o['G']),'observations','saved G bounds')
            ck(o['target_sha256']==roles['target_%02d'%c]['sha256'],'observations','training target binding')
            ck(qp(o['quality0'])==1-F(o['SSE0'],K) and 0<=o['SSE0']<=K,'observations','saved SSE/quality identity')
            idx=[k for k,l in enumerate(leaves) if l['audio_occurrence']==s]
            ck(idx==o['leaf_indices'] and o['count']==sum(leaves[k]['count'] for k in idx),'observations','complete canonical support/count')
            ck(qp(o['bmax'])==max(qp(leaves[k]['b']) for k in idx),'observations','complete branch maximum')
        for k,l in enumerate(leaves):
            c=k//73;obs=observations[l['audio_occurrence']];q=list(map(qp,l['quality0']))
            ck(l['context']==c and l['leaf']==k%73 and obs['context']==c,'leaves','canonical ordering')
            ck(0<=l['count']<=1024 and l['payload_ids'][2]==obs['payload_id'],'leaves','count/audio occurrence mapping')
            ck(q[2]==qp(obs['quality0']) and all(0<=x<=1 for x in q),'leaves','four saved qualities')
            a=sum(q[m] for m in (0,1,3))/8;b=min(q[m] for m in (0,1,3));fee=qp(l['fee'])
            ck(qp(l['A'])==a and qp(l['b'])==b and qp(l['C'])==a+b/2-fee,'leaves','uniform branch constants')
            ck(qp(l['reward0'])==sum(q)/8+min(q)/2-fee==qp(l['C'])+q[2]/8,'leaves','original reward algebra')
        for c,ctx in enumerate(contexts):
            ii=list(range(c*19,(c+1)*19));ll=leaves[c*73:(c+1)*73]
            ck(ctx['indices']==ii and ctx['video_id']==TRAIN[c],'contexts','fixed context/occurrences')
            ck(sum(l['count'] for l in ll)==1024 and sum(observations[s]['count'] for s in ii)==1024,'contexts','complete probability mass')
            ck(ctx['Gbar_integer']==[sum(observations[s]['count']*observations[s]['G'][j] for s in ii) for j in range(64)],'contexts','count-weighted G')
            ck(ctx['weighted_SSE0']==sum(observations[s]['count']*observations[s]['SSE0'] for s in ii),'contexts','count-weighted SSE')
            means=[sum(l['count']*qp(l['quality0'][m]) for l in ll)/1024 for m in range(4)]
            mu=[sum(qp(l['quality0'][m]) for l in ll)/73 for m in range(4)]
            ck(list(map(qp,ctx['means']))==means==list(map(qp,accepted[c]['policy_weighted_quality'])),'contexts','current law means and recovery original')
            ck(list(map(qp,ctx['mu']))==mu==list(map(qp,accepted[c]['fixed_mu_quality'])),'contexts','uniform means separate')
            ck(ctx['thresholds']==old_floor['rows'][c]['policy_law_quality_floor'],'contexts','exact original 32 floors')
            ck(F(ctx['SSE_budget'])==1024*K*(1-qp(ctx['thresholds'][2])),'contexts','audio-floor SSE budget')
            ck(qp(ctx['fee'])==sum(l['count']*qp(l['fee']) for l in ll)/1024,'contexts','expected fee')
            ck(qp(ctx['reward'])==sum(l['count']*qp(l['reward0']) for l in ll)/1024,'contexts','expected reward')
        ck(base['exact_current_means']==[c['means'] for c in contexts] and base['fixed_uniform_means']==[c['mu'] for c in contexts],'baseline','both quality measures')
        ck(len(branch['rows'])==152 and branch['uniform_audio_nonminimum'] is True and branch['fallback_enabled'] is False,'branch','actual branch status')
        branch_slacks=[]
        for s,(o,r) in enumerate(zip(observations,branch['rows'])):
            terms=[max(2*lo*lo-2*g*lo,2*hi*hi-2*g*hi) for g,(lo,hi) in zip(o['G'],p['box'])]
            sm=o['SSE0']+sum(terms);margin=1-F(sm,K)-qp(o['bmax'])
            ck(r['occurrence']==s and r['leaf_indices']==o['leaf_indices'],'branch','occurrence support')
            ck(r['endpoint_terms']==terms and r['SSE_max']==sm,'branch','exact whole-box SSE maximum')
            ck(qp(r['bmax'])==qp(o['bmax']) and qp(r['quality_minus_bmax'])==margin and r['passed'] is (margin>=0),'branch','exact >= branch boundary')
            ck(margin>=0,'branch','whole-box uniform branch')
            branch_slacks.append(margin)
        d=coef['d'];norm=sum(x*x for x in d)
        ck(len(d)==64 and d==cand['d']==result['completed_incumbent_d'] and coef['box']==p['box'],'candidate','one recorded final d')
        ck(all(type(x) is int and lo<=x<=hi for x,(lo,hi) in zip(d,p['box'])),'candidate','integer box')
        residual=[0]*16000;normalized=[]
        for x,pair in zip(d,pairs):
            residual[pair['i']]=x;residual[pair['j']]=-x
            if x:normalized.append({'i':pair['i'],'j':pair['j'],'sign':1 if x>0 else -1,'d':abs(x)})
        ck(struct.pack('<16000h',*residual)==sci['RESIDUAL.i16le'],'candidate','complete 16000-word residual')
        ck(coef['normalized_pairs']==cand['normalized_pairs']==normalized,'candidate','normalized selected residual')
        ck(cand['PCM_residual_norm_squared']==2*norm==sum(x*x for x in residual),'candidate','exact PCM norm')
        ck(cand['PCM_residual_sha256']==digest(sci['RESIDUAL.i16le']),'candidate','residual hash')
        ck(cand['all15_bin_sums']==[sum(residual[16000*k//15:16000*(k+1)//15]) for k in range(15)]==[0]*15,'candidate','all exact integer bin sums')
        final_sse=[o['SSE0']-2*sum(g*x for g,x in zip(o['G'],d))+2*norm for o in observations]
        gains=[];negative=[]
        ck(len(cand['occurrences'])==152 and len(cand['same_law32_floors'])==32,'candidate','complete occurrences/floors')
        for s,(o,r,S) in enumerate(zip(observations,cand['occurrences'],final_sse)):
            gain=o['SSE0']-S;gains.append(gain)
            ck(0<=S<=K and r['occurrence']==s and r['video_id']==o['video_id'] and r['payload_id']==o['payload_id'],'candidate','occurrence identity and SSE domain')
            ck(r['SSE_before']==o['SSE0'] and r['SSE_after']==S and r['SSE_gain']==gain,'candidate','exact recorded quadratic change')
            ck(qp(r['quality_before'])==1-F(o['SSE0'],K) and qp(r['quality_after'])==1-F(S,K),'candidate','quality change from saved SSE')
            if gain<0:negative.append({'occurrence':s,'video_id':o['video_id'],'payload_id':o['payload_id'],'SSE_gain':gain,'count':o['count']})
        ck(cand['D_min']==min(gains)==-1897038 and cand['occurrences_with_negative_gain']==len(negative)==19,'candidate','negative occurrences retained')
        context_report=[]
        for c,ctx in enumerate(contexts):
            weighted=sum(observations[s]['count']*final_sse[s] for s in ctx['indices'])
            means=list(map(qp,ctx['means']));means[2]=1-F(weighted,1024*K)
            threshold=list(map(qp,ctx['thresholds']))
            for m in range(4):
                row=cand['same_law32_floors'][4*c+m];slack=means[m]-threshold[m]
                ck(row['video_id']==TRAIN[c] and row['modality']==m,'floors','row identity')
                ck(qp(row['mean'])==means[m] and qp(row['original_floor'])==threshold[m] and qp(row['slack'])==slack,'floors','exact own-law quality/slack')
                ck(row['passed'] is (slack>=0) and slack>=0,'floors','no tolerance original floor')
            audio_uniform=sum(1-F(final_sse[l['audio_occurrence']],K) for l in leaves[c*73:(c+1)*73])/73
            delta=means[2]-qp(ctx['means'][2])
            context_report.append({'video_id':TRAIN[c], 'audio_mean':qr(means[2]),
                'original_audio_floor_slack':qr(means[2]-threshold[2]),
                'audio_mean_change_vs_current_677d':qr(delta),'audio_mean_change_decimal':float(delta),
                'audio_uniform_change_vs_current_677d':qr(audio_uniform-qp(ctx['mu'][2])),
                'negative_occurrences':[x['occurrence'] for x in negative if x['video_id']==TRAIN[c]],
                'unchanged_expected_fee':ctx['fee']})
        for key in ['actual_bias_realization','actual_full_tree_acceptance','actual_new_Q32_width','head_bias_norm_squared','sufficient_actual_width_preflight']:
            ck(cand[key] is None,'scope','candidate '+key)
        ck(cand['adoption'] is False and cand['every_occurrence_improvement_required'] is False and cand['historical_uniform_strict_B'] is False,'scope','old gates not relabeled')
        ck(cand['future_actual_Q32_gate_still_required'] is True,'scope','future exact model gate remains')
        # Replay only the existing log's points and decisions, using its saved
        # interval endpoints. No exponential/logarithm or new partition query.
        lograw=sci['SEARCH.jsonl']
        ck(lograw.endswith(b'\n') and len(lograw)==result['complete_query_bytes'],'search','full JSONL bytes')
        log=[json_data(x) for x in lograw.splitlines()]
        events=collections.Counter(x['event'] for x in log)
        ck(len(log)==result['complete_query_rows']==2502 and events=={'partition_enter':950,'partition_complete':950,'adjacent_comparison':474,'feasible_line':64,'line_complete':64},'search','complete exact event counts')
        calls={};call_order=[]
        for pos,row in enumerate(log):
            if row['event']!='partition_enter':continue
            end=log[pos+1]
            ck(end['event']=='partition_complete' and end['call']==row['call'] and end['tag']==row['tag'],'search','paired enter/complete')
            ck(row['call']==len(calls)+1 and len(row['d'])==64,'search','monotonic call IDs')
            dd=row['d'];ss=[o['SSE0']-2*sum(g*x for g,x in zip(o['G'],dd))+2*sum(x*x for x in dd) for o in observations]
            ck(end['SSE_sha256']==digest(struct.pack('<152q',*ss)),'search','saved query SSE hash')
            box=list(map(int,end['grid']))
            ck(0<box[0]<=box[1]<=GRID,'search','positive saved partition interval')
            ck(all(lo<=x<=hi for x,(lo,hi) in zip(dd,p['box'])),'search','recorded query box')
            ck(all(sum(observations[s]['count']*ss[s] for s in c['indices'])<=c['SSE_budget'] for c in contexts),'search','every recorded query respects eight floors')
            calls[row['call']]={'d':dd,'box':box,'tag':row['tag'],'sse':ss};call_order.append(row['call'])
        lines=docs['LINES.json']
        ck(lines['complete'] is True and lines['completed']==64 and lines['coordinate_order']==list(range(64)) and len(lines['lines'])==64,'lines','one complete fixed sweep')
        cursor=2;current=1;total_grid=0;comparison_total=0
        ck(calls[1]['d']==[0]*64 and calls[1]['tag']=='baseline','search','zero starting residual')
        for j,line in enumerate(lines['lines']):
            enter=log[cursor];cursor+=1
            ck(enter['event']=='feasible_line' and enter['coordinate']==j,'lines','fixed next coordinate event')
            start=calls[current];old=start['d'][j]
            ck(line['coordinate']==j and line['current']==old and line['box']==p['box'][j],'lines','fixed incumbent and box')
            weighted=[sum(observations[s]['count']*start['sse'][s] for s in c['indices']) for c in contexts]
            sha=hashlib.sha256();bitmap=bytearray(257);feasible=[]
            for value in range(-1024,1025):
                diffs=[c['SSE_budget']-weighted[k]+2*c['Gbar_integer'][j]*(value-old)-2048*(value*value-old*old) for k,c in enumerate(contexts)]
                sha.update(struct.pack('<9q',value,*diffs))
                ok=p['box'][j][0]<=value<=p['box'][j][1] and all(v>=0 for v in diffs)
                if ok:feasible.append(value);bitmap[(value+1024)//8]|=1<<((value+1024)%8)
                total_grid+=1
            ck(feasible and feasible==list(range(feasible[0],feasible[-1]+1)) and old in feasible,'lines','recorded grid nonempty/contiguous/current feasible')
            expected={'coordinate':j,'current':old,'box':p['box'][j], 'feasible':[feasible[0],feasible[-1]],
                'feasible_count':len(feasible),'all2049_eight_floor_rows_sha256':sha.hexdigest(),'feasible_bitset_le_hex':bitmap.hex()}
            ck(enter=={'event':'feasible_line',**expected},'lines','all2049 original row hashes and bitset')
            ck(all(line[k]==v for k,v in expected.items()),'lines','LINES same feasibility record')
            left,right=expected['feasible'];best=current
            for k,r in enumerate(line['comparisons']):
                ck(k<12 and left<right,'lines','declared comparison cap and remaining domain')
                a=log[cursor];b=log[cursor+2];logcomp=log[cursor+4];cursor+=5
                mid=(left+right)//2
                ck(a['event']==b['event']=='partition_enter' and a['tag']==f'line{j}/comparison{k}/left' and b['tag']==f'line{j}/comparison{k}/right','lines','query tags fixed before decision')
                da=list(start['d']);db=list(start['d']);da[j]=mid;db[j]=mid+1
                ck(a['d']==da and b['d']==db,'lines','recorded neighboring query vectors only')
                ac,bc=a['call'],b['call'];A=calls[ac]['box'];B=calls[bc]['box']
                for cc in (ac,bc):
                    if calls[cc]['box'][1]<calls[best]['box'][0]:best=cc
                if A[1]<B[0]:direction='positive_adjacent_difference';right=mid
                elif B[1]<A[0]:direction='negative_adjacent_difference';left=mid+1
                else:direction='unresolved_overlap'
                expected_comp={'comparison':k,'mid':mid,'left_call':ac,'right_call':bc,'direction':direction,'remaining':[left,right]}
                ck(r==expected_comp and logcomp=={'event':'adjacent_comparison','coordinate':j,**r},'lines','exact strict interval sign and bracket')
                if direction=='unresolved_overlap':ck(k==len(line['comparisons'])-1,'lines','overlap stops without tie selection')
                comparison_total+=1
            reason=('OVERLAP_STOP' if line['comparisons'] and line['comparisons'][-1]['direction']=='unresolved_overlap'
                    else 'ADJACENT_SIGNS_RESOLVED' if left==right and len(line['comparisons'])<12 and line['comparisons']
                    else 'SINGLETON' if expected['feasible'][0]==expected['feasible'][1]
                    else 'COMPARISON_CAP')
            ck(line['remaining']==[left,right] and line['stop_reason']==reason,'lines','finite stop reason')
            ck(line['selected_call']==best and line['selected']==calls[best]['d'][j],'lines','stable best among actually recorded intervals')
            ck(line['strictly_improved']==(calls[best]['d']!=start['d']),'lines','recorded strict improvement flag')
            ck(best==current or calls[best]['box'][1]<start['box'][0],'lines','strict incumbent replacement only')
            ck(log[cursor]=={'event':'line_complete','coordinate':j,'selected':line['selected'],'call':best,'reason':reason},'lines','complete line event');cursor+=1
            current=best
        ck(cursor==len(log)-2 and log[cursor]['tag']=='final_full_residual','search','one final full residual verification')
        final=calls[950]
        ck(final['d']==d==calls[current]['d'] and final['sse']==final_sse and final['box']==calls[current]['box'],'search','final full saved point equals last incumbent')
        ck(final['box'][1]<calls[1]['box'][0] and cand['strict_unquantized_descent_by_partition'] is True,'search','actual strict saved partition improvement')
        ck(base['scaled_partition_grid']==[str(x) for x in calls[1]['box']] and cand['final_scaled_partition_grid']==[str(x) for x in final['box']],'search','baseline/final record bindings')
        terms=[[int(x) for x in row] for row in cand['final152_weighted_terms_grid']]
        ck(len(terms)==152 and all(0<a<=b for a,b in terms) and [sum(t[k] for t in terms) for k in range(2)]==final['box'],'search','final grouped positive terms sum')
        oldJ=list(map(qp,base['analytic_J_interval']));newJ=list(map(qp,cand['analytic_J_interval']))
        gain=[newJ[0]-oldJ[1],newJ[1]-oldJ[0]]
        ck(oldJ[0]<=oldJ[1] and newJ[0]<=newJ[1] and gain[0]>0,'intervals','saved unquantized bounds ordered and separated')
        ck(list(map(qp,cand['analytic_CE_gain_interval']))==gain,'intervals','exact gain interval subtraction')
        oldQ=base['original_Q32_interval']['ce_interval']
        oldQlo,oldQhi=endpoint(oldQ['lower']),endpoint(oldQ['upper'])
        ck(oldQlo-F(1,2**33)<=oldJ[1] and oldJ[0]<=oldQhi+F(1,2**33),'intervals','old Q32 error intervals overlap')
        ck(qp(cand['future_new_Q32_width_upper_budget'])==gain[0]-F(1,2**31)-(oldQhi-oldQlo),'intervals','conservative future new-width budget')
        ck(cand['ideal_zero_width_preflight'] is (gain[0]>F(1,2**31)),'intervals','ideal preflight only')
        w=result['work']
        expected_work={'adjacent_comparisons':comparison_total,'completed_lines':64,'complete_grid_points':total_grid,
            'floor_tests':total_grid*8,'partition_calls':len(calls),'group_exp_calls':len(calls)*152,
            'query_SSE_updates':(len(calls)-2)*152,'full_partition_dot_terms':2*152*64,
            'gap_weighted_terms':152*64,'gap_coordinate_bounds':128,'beta_exp_calls':584,
            'exp_terms':(584+len(calls)*152)*40,'exp_squares':1168,'leaf_rows':584,
            'coefficient_entries':152*64,'box_terms':152*64,'SSE_sample_words':152*16000,'log_terms':480}
        ck(set(w)==set(expected_work),'work','complete work field namespace')
        for name,n in expected_work.items():ck(w[name]==n,'work','record/count reconciliation '+name)
        gap=docs['GAP.json']
        ck(gap['additional_exp_calls']==0 and gap['lambda']==['0']*8 and gap['global_optimum_claimed'] is False and gap['actual_F32_realizability_proved'] is False,'scope','conditional continuous gap scope')
        report.update(passed=True, artifact=identity(raw),inner_zip=identity(iz),inner_xz=identity(xz),
            outer_members={n:identity(b) for n,b in sorted(allfiles.items())},
            original_scientific_files={n:identity(b) for n,b in sorted(sci.items())},
            original_scientific_bytes=sum(map(len,sci.values())),
            status=result['status'],scientific_RUNTIME_record=rt,reported_work=w,
            reported_cpu_seconds=receipt['cpu_seconds'],reported_wall_seconds=receipt['wall_seconds'],
            reported_maxrss_bytes=result['observed_maxrss_bytes'],
            branch_minimum_margin=qr(min(branch_slacks)),candidate_d=d,PCM_norm_squared=2*norm,
            contexts=context_report,negative_occurrences=negative,minimum_occurrence_SSE_gain=min(gains),
            analytic_gain_interval=list(map(qr,gain)),analytic_gain_decimal=[float(x) for x in gain],
            continuous_gap_reported=gap['J_star_minus_J_current_upper'],
            future_new_Q32_width_budget=cand['future_new_Q32_width_upper_budget'],
            search={'lines':64,'comparisons':comparison_total,'saved_partition_calls':len(calls),
                'recorded_grid_rows_rechecked':total_grid,'recorded_floor_differences_rechecked':8*total_grid,
                'strictly_improved_lines':sum(x['strictly_improved'] for x in lines['lines']),
                'stop_reasons':dict(collections.Counter(x['stop_reason'] for x in lines['lines']))},
            limitations=[
                'No original source executed/imported, AST, exp/log, solver or model/codec calls.',
                'SSE/G origin is a saved scientific result. The raw 152 WAV bodies and eight target WAVs are not in this output artifact, so this audit does not independently re-score those 2432000 original samples.',
                'Saved 950 interval endpoints are checked for ordering, arithmetic consistency and decisions; exponential/logarithm envelopes are not recomputed.',
                'Complete metadata bindings are verified. Input physical-file version records do not independently authenticate remote before/after stat observations.',
                'Publication chunk identities are checked against artifact bytes; this artifact audit does not claim reception of the job-log chunk streams.',
                'Thirty-two floors use the fixed older 95899 thresholds. They do not assert per-occurrence gain or improvement in every current 677d context mean.',
                'The proposed 64-coordinate integer residual has no actual bias implementation or full new floating-point tree acceptance. Actual F32/32-floor/new-Q32 result fields remain null.',
                'Continuous box gap uses the fixed uniform branch and drops the eight balls only for an upper bound; it is neither whole-neural-class optimality nor a claim the bound is attained.',
                'Actual runtime has recorded RLIMITs and nice but makes no cgroup or previous Torch environment equivalence claim.'
            ],reader_development_notes=[
                'One exploratory schema print before this verifier treated PROBLEM.roles as a list and raised KeyError:0. It was corrected to the actual object; no scientific data or source changed.',
                'Audit pass_01 incorrectly required no ZIP data descriptors. The outer normal artifact uses standard flag-8 STORED records with exact signed 16-byte descriptors. The reader now validates those descriptors and contiguous record extents; pass_01 and the original reader are retained.',
                'Audit pass_02 expected workflow_steps.steps, but the actual seven-step mapping is top-level. This reader schema assumption is corrected with an exact seven-name check; the unsuccessful audit and reader version are retained.'
            ])
        # Save only verified original copies, all with create-only writes.
        originals=output/'verified_originals';originals.mkdir()
        for n,b in sci.items():
            with (originals/n).open('xb') as f:f.write(b)
        for n,b in [('originals.zip',iz),('originals.zip.xz',xz)]:
            with (output/n).open('xb') as f:f.write(b)
        return report
    except BaseException as exc:
        report['failure']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        raise
    finally:
        report['assertions_by_section']=dict(COUNTS)
        report['assertions']=sum(COUNTS.values())
        report['auditor_source']=identity(Path(__file__).read_bytes())
        with (output/'AUDIT.json').open('x') as f:
            json.dump(report,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('usage: audit_saved_shared_audio.py FIXED_ARTIFACT_ZIP NEW_OUTPUT_DIRECTORY')
    result=run(Path(sys.argv[1]),Path(sys.argv[2]))
    print(json.dumps({k:result[k] for k in ['passed','assertions','status','analytic_gain_decimal','search']},sort_keys=True))
