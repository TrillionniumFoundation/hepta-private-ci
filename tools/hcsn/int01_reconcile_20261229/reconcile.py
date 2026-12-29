"""Join the exact HIA arithmetic, Rust gate and recorded CJ03 runs at byte level."""
import argparse
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'int01_fresh_20261229'),str(HERE.parent/'int01_freshwide_20261229')]
import edge_job as edge
import aliases
import chain_job
import equivalence as eq
import witness
import check_fresh as small
import large_check as wide
import make_job as owner
from edge_job import OUT,S,F,need,sha,trunc
from check_cold import read

INSTALLED='66627264ad6495ebf2911eece21d41f571d40be7471e51151429787662c303b2'
SCRIPT='a279ba9784048e4e8833b9105742e9708c5fef4878fde7390837db5827a9546e'
CHAIN='03851bdad2af05ddfa6a0c93ba16030f381a937add5955d619868447dbcab418'


def pinned(path,digest):
    buf=path.read_bytes()
    need(sha(buf)==digest,path.name)
    return json.loads(buf)


def tallies(groups,n,claims):
    need(len(groups)==n and sum(g['claims'] for g in groups.values())==claims and
         all(g['premise']=='sat' and g['counterexample']=='unsat' and g['claims']>0 and
             len(bytes.fromhex(g['smt2']))==32 for g in groups.values()),'conditional proof')
    return dict(groups=n,claims=claims,premises_sat=n,counterexamples_unsat=n)


def source_identity(repo,later):
    attempts=(repo/'tools/hcsn/int01_owner_20261229/attempts.rs').read_bytes()
    need(sha(attempts)=='be55c8d4ca67b7aa64a3811e8c734f187ff93efafd5a4ce6a31dfe64bca9af08',
         'live byte offsets')
    gate=(repo/'tools/hcsn/int01_owner_20261229/vm_gate.rs').read_bytes()
    need(sha(gate)==edge.GATE,'one-shot gate')
    if later:
        constants,fn,_=edge.source(repo,later)
        raw=(later/'codex-rs'/owner.KERNEL).read_text()
        code=owner.core.dispatch(raw)
        code=owner.once(code,owner.SOURCE,owner.BEFORE+owner.SOURCE)
        target='        let trace_q61 = match previous {'
        code=owner.once(code,target,owner.AFTER+target)
        code+='\n#[cfg(test)]\npub(crate) mod vm_gate {\n'+gate.decode()+'}\n'
        need(sha(code.encode())==INSTALLED and code.count(fn)==1 and code.count(constants)==1
             and sha(fn.encode())==eq.INTEGRAL,'post-instrumentation source')
    for name,base in [('SMALL',small.OUT),('HALF',wide.OUT),('ONE',wide.OUT)]:
        tree=read(base/f'{name}_TREE.json')
        need(tree['files'][owner.KERNEL]['sha256']==INSTALLED,'physical tree')
    return dict(rust=eq.UPSTREAM,instrumented=INSTALLED,gate=edge.GATE,integration=eq.INTEGRAL)


def proof_context(repo,later):
    records=repo/'research'
    source=records/'hcsn_int01_proof_20261229'
    check=pinned(source/'CHECK.json','e1b1e2310ddf9ef0ba13c57ebe4b25bc5fdf9f06cf52dff0df32128523ee714a')
    need(check==read(source/'RUN.json')['result'],'source audit')
    native=pinned(records/'hcsn_int01_xproof_20261229/CHECK.json',
                  '16d052f343fee71e75195f02eb7becf6b66bf6b2c6d0a2a8c7f8b9f8027eaf03')
    for name,digest in native['source_records'].items():
        need(sha((records/name).read_bytes())==digest,'linked record')
    replay=read(records/'hcsn_int01_hiaexec_20261229/REPLAY.json')
    identity=wide.sources(repo)
    src=repo/'tools/hcsn/temporal_hia_20261229/temporal.hepta'
    need(replay['source']==native['profile']['source']==check['program']==sha(src.read_bytes()) and
         identity['core']==replay['core']==native['profile']['core'] and
         identity['native']==native['profile']['elf']==edge.core.LIBRARY,'HIA identity')
    identity_sha=sha(edge.job.canonical(identity))
    need(read(OUT/'EDGE.json')['identity']==identity_sha,'endpoint identity')
    current=read(OUT/'EQUIVALENCE.json')
    need(current==eq.prove(repo,later),'repeat signed quotient proof')
    return dict(hia_source=tallies(read(source/'VC.json'),178,2703),
                fixed_native=tallies(native['vc'],299,798),
                rust_math=tallies(current['groups'],12,52),solver=current['solver'],
                source=replay['source'],core=replay['core'],adapter=replay['adapter_core'],
                identity=identity_sha,native=edge.core.LIBRARY,**source_identity(repo,later))


def transcript(log,job,groups,counts,script):
    text=b''.join(x+y for x,y in groups)
    committed=b''.join(y for _,y in groups)
    need(len(text)==len(groups)*512 and len(committed)==len(groups)*192,'frame widths')
    need(log['compiler']=='rustc 1.95.0 (59807616e 2026-04-14)' and log['status']==0
         and log['counts']==counts and log['received_bytes']==len(text)
         and log['returned_bytes']==len(committed) and log['frames_sha256']==sha(text)
         and log['committed_sha256']==sha(committed) and log['integrate_sha256']==eq.INTEGRAL
         and log['gate_sha256']==edge.GATE,'Rust transcript')
    need(job['script']==script and all(log[k]==job[k] for k in ('committed_sha256','frames_sha256',
              'rust_sha256','gate_sha256','integrate_sha256')),'source metadata')
    return dict(script=script,frames=sha(text),accepted=sha(committed),counts=counts)


def swaps(rows):
    need(rows==list(witness.branches()),'reachable trajectories')
    results={}
    for tau in [edge.T,witness.P]:
        branch=[r for r in rows if r['tau']==tau]
        prev,end=branch[-2:]
        need((prev['next0']^prev['next1'])==1 and prev['q0']==prev['q1']==1
             and (prev['next0'],prev['next1'])==(end['old0'],end['old1'])
             and (end['next0'],end['next1'])==(F-1,F) and (end['q0'],end['q1'])==(0,1),'future split')
        results[str(tau)]=dict(initial=[branch[0]['old0']//F,branch[0]['old1']//F],
            same_q24_at=[prev['next0'],prev['next1']],last_dt=end['dt'],last_drive=end['drive0'],
            split_q61=[F-1,F],split_q24=[0,1],final_clock=end['clock'])
    return results


def gate_results(repo,later,original,extra):
    meta=read(OUT/'JOB.json')
    branch=read(OUT/'CHAIN_JOB.json')
    if later:
        for module,expected in [(edge,meta),(chain_job,branch)]:
            script,got=module.package(repo,later)
            need(got==expected and sha(script)==got['script'],'reconstructed Rust trial')
    full=original+extra
    need(meta['physical']==edge.inspect(original) and meta['endpoints']==edge.inspect(extra)
         and meta['all']==edge.inspect(full),'denial schedule')
    counts=meta['all']['counts']
    first=transcript(read(OUT/'RUST.log'),meta,full,counts,SCRIPT)
    rows=read(OUT/'WITNESS.json')
    examples=swaps(rows)
    packets=[(bytes.fromhex(r['request']),bytes.fromhex(r['response'])) for r in rows]
    need(branch['counts']==[32,16,16,8,7,2],'trajectory schedule')
    final=transcript(read(OUT/'CHAIN.log'),branch,packets,branch['counts'],CHAIN)
    reachable_dt=[(a,b) for a,b in extra if int.from_bytes(a[32:40],'big')!=S-1]
    return dict(corpus=first,trajectories=final,rejections=sum(counts[1:8]),swaps_rejected=48,
                examples=examples,endpoint_rows=len(extra)*8,host_dt_endpoint_rows=len(reachable_dt)*8,
                unsafe_direct_products=counts[9],unsafe_even_with_host_dt=edge.inspect(reachable_dt)['counts'][9],
                sign_corrections=counts[10],host_frame_process_trials=False)


def sensitivity(groups):
    stat=edge.inspect(groups)
    hidden=0
    discarded=0
    for _,out in groups:
        for i in range(0,192,24):
            x=int.from_bytes(out[i:i+16],'big',signed=True)
            q=int.from_bytes(out[i+16:i+24],'big',signed=True)
            discarded+=int(x!=q*F)
            hidden+=sum(abs(x^(1<<bit))<=S and trunc(x^(1<<bit),F)==q for bit in range(37))
    return dict(rows=stat['rows'],low_one_bit_invisible=stat['counts'][8],
                low_37_bits_single_flips_invisible=hidden,nonzero_discarded_fraction=discarded,
                direct_overflows=stat['counts'][9],sign_corrections=stat['counts'][10],
                positive=stat['positive_adjustments'],negative=stat['negative_adjustments'])


def bind(obs,size,lookup):
    expected={(i,p) for i in [2,3] for p in [1,2]}
    selected={}
    for record in obs['vm']:
        gen,index,part=record['generation'],record['step'],record['part']
        need(gen==2 and (index,part) in expected and (index,part) not in selected,'provider location')
        src,reply=lookup[size,gen,index,part]
        need(record['wire']['request']==sha(src),'provider request')
        # The original live driver changed source[295] and reply[183], both low bits of lane 7.
        changed=dict(length=2,projection=1,request=4,state=1)
        if (index,part)==(3,1):
            changed['exit']=15
        need(record['denials']==changed,'live failures')
        for frame,offset in [(src,295),(reply,183)]:
            x=int.from_bytes(frame[offset-15:offset+1],'big',signed=True)
            visible=offset==295 and index==2
            need(abs(x^1)<=S and (trunc(x^1,F)!=trunc(x,F))==visible,'low bit projected')
            if visible:
                need(x<0 and x%F==0 and int((x^1)/F)==trunc(x,F),'negative cold boundary')
        selected[index,part]=record['wire']
    need(set(selected)==expected,'complete provider positions')
    owners={}
    for child in obs['cold']:
        index,part=child['step'],child['part']
        need(index==3 and part in (1,2) and str(part) not in owners and child['code']==73 and
             child['evidence']['wire']==selected[index,part],'writer evidence')
        prev=lookup[size,2,2,part][1]
        src,reply=lookup[size,2,3,part]
        need(all(src[i*40:i*40+16]==prev[i*24:i*24+16] for i in range(8)),'previous state bytes')
        owners[str(part)]=dict(frame=sha(src+reply),previous_output=sha(prev),answer=sha(reply),
                          request=sha(src),record=child['evidence']['record'],wire=selected[index,part]['wire'])
    need(len(owners)==2,'both owners')
    return owners


def physical(repo,original):
    first=small.verify(repo)
    more=wide.verify(repo)
    need(first==pinned(small.OUT/'RESULT.json','79966fd7ee929f5437bdb3d490f1931e5262e3cd171f9cdd827dfff2d55c38ac')
         and more==pinned(wide.OUT/'RESULT.json','3c17b5bf03408e5deebeb200a8e53ba66120480ee00f67ce60f1615859e784ef')
         and more['joint_abi_with_smaller']==edge.ABI,'CJ03 replay')
    rows=list(map(json.loads,(repo/'research/hcsn_int01_native_20261229/ABI.jsonl').read_bytes().splitlines()))
    lookup={}
    for j,packet in enumerate(original):
        chunk=rows[8*j:8*j+8]
        key=lambda x:(x['size'],x['generation'],x['index'],x['partition'])
        k=key(chunk[0])
        need(k not in lookup and [r['lane'] for r in chunk]==list(range(8))
             and all(key(r)==k for r in chunk),'batch identity')
        lookup[k]=packet
    owners={}
    for label,size in [('SMALL','0.1B'),('HALF','0.5B'),('ONE','1B')]:
        root=small.OUT if label=='SMALL' else wide.OUT
        report=(root/f'{label}.log').read_bytes().split(b'RESULT ')
        need(len(report)==2,'single report')
        obs=json.loads(report[1].splitlines()[0])['diagnostics']['observed']
        owners[size]=bind(obs,size,lookup)
    direct=[v for (s,g,i,p),v in lookup.items() if g==2 and i in [2,3]]
    files=[v for (s,g,i,p),v in lookup.items() if g==2 and i==3]
    need(len(direct)==12 and len(files)==6,'subset')
    keys=['forwards','commits','replays','readbacks','owner_exits','recovered_from_files',
          'negative_readbacks','main_rejected','main_actual_exits','main_altered']
    totals={k:first[k]+more['total'][k] for k in keys}
    totals['native_calls']=first['native']['calls']+more['total']['native_calls']
    totals['vm_calls']=first['coupled']['vm_calls']+more['total']['vm_calls']
    aliases_seen=read(OUT/'ALIASES.json')
    need(aliases_seen==aliases.records(repo),'prior-state replies')
    linked=[]
    for item in aliases_seen['matches']:
        if item['generation']==2 and item['index']==3:
            packet=owners[item['size']]['2']
            need(packet['request']==item['original'] and packet['answer']==sha(bytes.fromhex(item['reply'])),
                 'writer alias')
            linked.append(dict(size=item['size'],lane=item['lane'],original=item['original'],
                               alternate=sha(bytes.fromhex(item['source'])),unchanged=packet['answer']))
    need(len(linked)==1 and linked[0]['size']=='1B' and linked[0]['lane']==5,'specific Prediction recovery')
    return dict(all=sensitivity(original),prior_input_low37_flips=aliases_seen['counts'],file_aliases=linked,live_subset=sensitivity(direct),file_subset=sensitivity(files),
                confirmations=owners,prior_totals=totals,abi=edge.ABI,
                live_flipped_prior_lsb_rejected=len(direct),live_flipped_state_lsb_rejected=len(direct),
                invisible_lsb_prior=len(files),invisible_lsb_reply=len(direct),
                binary64_missed_cold_prior_changes=len(direct)-len(files))


def verify(repo,later=None):
    original,extra=edge.corpus(repo)
    return dict(proofs=proof_context(repo,later),prior_physical=physical(repo,original),
                new_gate=gate_results(repo,later,original,extra),new_physical_forwards=0,
                full_execution_proved=False,automatic_rust_semantics=False,training=False,production=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('repo',type=Path)
    cli.add_argument('--later',type=Path)
    args=cli.parse_args()
    print(json.dumps(verify(args.repo,args.later),indent=2,sort_keys=True))

