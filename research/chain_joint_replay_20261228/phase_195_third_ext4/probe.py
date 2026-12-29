"""Unchanged parsing and Git tree helpers from the independently sealed four-arm review."""
import csv
import io
import hashlib
import re
import statistics

def need(cond,label):
    if not cond:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def valid(h):
    return isinstance(h,str) and re.fullmatch('[0-9a-f]{64}',h)


def oid(kind,data):
    return hashlib.sha1(kind.encode()+b' '+str(len(data)).encode()+b'\0'+data).hexdigest()


def tree(idx):
    root={}
    for p,(mode,h,count) in idx.items():
        *prefix,name=p.encode().split(b'/')
        d=root
        for part in prefix:
            d=d.setdefault(part,{})
        need(name and name not in d and mode in ('100644','100755','120000','40000') and count>0,'tree entry')
        d[name]=mode,h

    def walk(d):
        blocks=[]
        for key,item in d.items():
            mode,h=('40000',walk(item)) if isinstance(item,dict) else item
            blocks.append((key+(b'/'if mode=='40000'else b''),mode.encode()+b' '+key+b'\0'+bytes.fromhex(h)))
        return oid('tree',b''.join(data for _,data in sorted(blocks)))

    return walk(root)


NAMES=['cell::discovery::tests::'+v for v in ['discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets',
       'provider_identity_survives_budget_refusal_and_consumer_process_restart',
       'first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts']]
def exchanges(output):
    items=re.findall(r'cell_discovery phase=exchange ordinal=(\d+) kind=2 last_stage=(\w+) elapsed_ns=(\d+) received_bytes=(\d+) failure=(.+)$',output,re.M)
    return [dict(local=int(local),last_stage=stage,exchange_ns=int(duration),response_bytes=int(size),error=err)
            for local,stage,duration,size,err in items]


def fields(line):
    return dict(s.split('=',1) for s in line.split()[1:])


def optional(value):
    return None if value=='None' else int(value.removeprefix('Some(').removesuffix(')'))


def captures(output,panicking=False):
    groups=[]
    for line in output.splitlines():
        if line.startswith('cell_rendezvous_timing '):
            need(line=='cell_rendezvous_timing schema=2 threads=2 excess_threads=0','capture header')
            groups.append({})
        elif line.startswith('cell_rendezvous_timing_buffer '):
            item=fields(line)
            role=item['role']
            need(role in ('server','caller') and role not in groups[-1] and item['capacity']=='512' and item['overflow']=='0','capture buffers')
            need(item['panicking']==str(panicking and role=='caller').lower(),'panic record')
            events=[]
            groups[-1][role]=(int(item['used']),events)
        elif line.startswith('cell_rendezvous_timing_event '):
            e=fields(line)
            need(e['role']==role and e['sequence']==str(len(events)),'role sequence')
            for k in ('at_ns','ordinal','sequence','value'):
                e[k]=int(e[k])
            for k in ('deadline_ns','remaining_ns','service','kind'):
                e[k]=optional(e[k])
            d=e['deadline_ns']
            need(e['remaining_ns']==(max(0,d-e['at_ns']) if d is not None else None) and
                 e['expired']==str(d is not None and e['at_ns']>=d).lower(),'clock arithmetic')
            events.append(e)
    for g in groups:
        need(set(g)=={'caller','server'} and all(used==len(events)for used,events in g.values()),'complete capture')
    need(bool(groups)==('cell_rendezvous_timing' in output),'capture boundaries')
    return [{k:v[1]for k,v in g.items()}for g in groups]


def single(events,stage,outcome):
    hits=[e for e in events if e['stage']==stage and e['outcome']==outcome]
    need(len(hits)==1,stage+' '+outcome)
    return hits[0]


def interval(events,stage,outcome='ok'):
    start=single(events,stage,'begin')
    end=single(events,stage,outcome)
    need(start['sequence']<end['sequence'] and start['at_ns']<=end['at_ns'],stage+' interval')
    return start['at_ns'],end['at_ns']


def overlap(x,y):
    return max(0,min(x[1],y[1])-max(x[0],y[0]))


def trace_budgets(block,occurrence,marker,failed=False):
    caller,server=block['caller'],block['server']
    starts=[e['sequence']for e in caller if e['stage']=='request_deadline' and e['kind']==2]
    start=starts[occurrence]
    end=next(e['sequence']for e in caller[start:] if e['stage']=='client_exchange')
    c=caller[start:end+1]
    need(all(e['ordinal']==1 and e['kind']==2 and e['service'] is None for e in c),'caller announcement')
    fixtures=[e for e in caller if e['stage']=='fixture_announce']
    if marker is None:
        need(not fixtures,'unmarked budget case')
        mark_fields={}
    else:
        item=caller[start-1]
        need(item['stage']=='fixture_announce' and item['value']==marker and item['outcome']=='observed','fixture position')
        mark_fields=dict(fixture_value=marker,fixture_at=item['at_ns'],fixture_sequence=item['sequence'],
                         fixture_ordinal=item['ordinal'],fixture_to_deadline_ns=c[0]['at_ns']-item['at_ns'])
    anchors=[e for e in server if e['kind']==2 and e['stage']=='server_directory_accept' and e['outcome']=='begin']
    need(len(anchors)==len(starts)==max(1,len(fixtures)),'role cardinality')
    ordinal=anchors[occurrence]['ordinal']
    s=[e for e in server if e['ordinal']==ordinal]
    need(ordinal==occurrence+1 and all(e['service']==0 for e in s),'server sequence')
    need(single(s,'server_body_read','ok')['kind']==2 and single(s,'server_header_read','begin')['kind'] is None,'kind established after header')
    c_dead=c[0]['deadline_ns']
    s_dead=single(s,'request_deadline','fixed')['deadline_ns']
    ce='io' if failed else 'ok'
    se='absolute_deadline' if failed else 'ok'
    hdr=interval(c,'client_reply_header',ce)
    final=single(c,'client_exchange',ce)
    request=interval(s,'server_header_read')
    op=interval(s,'server_directory_accept',se)
    commit=interval(s,'directory_write_commit')
    writer=interval(s,'server_final_write',ce)
    ready=single(s,'server_frame_ready','observed')
    idle=(single(s,'last_idle_start','observed')['at_ns'],single(s,'last_idle_end','observed')['at_ns'])
    accepted=single(s,'accept_after_deadline','observed')['at_ns']
    need(0<c_dead-c[0]['at_ns']<=200000000 and 0<s_dead-single(s,'request_deadline','fixed')['at_ns']<=250000000,'timing windows')
    need(commit[0]>=op[0] and op[1]>=commit[1] and ready['value']==(9 if failed else 41),'commit order and frame')
    values=dict(caller_seq_begin=start,caller_seq_end=end,caller_deadline_at=c_dead,caller_fixed_at=c[0]['at_ns'],
                caller_end_at=final['at_ns'],caller_remaining_ns=final['remaining_ns'],server_service=0,
                server_ordinal=ordinal,server_seq_first=s[0]['sequence'],server_seq_last=s[-1]['sequence'],
                server_deadline_at=s_dead,last_idle_ns=idle[1]-idle[0],accept_observed_at=accepted,
                header_start_at=hdr[0],header_end_at=hdr[1],header_ns=hdr[1]-hdr[0],
                request_header_ns=request[1]-request[0],directory_start_at=op[0],directory_end_at=op[1],
                directory_ns=op[1]-op[0],before_commit_ns=commit[0]-op[0],commit_start_at=commit[0],
                commit_end_at=commit[1],commit_ns=commit[1]-commit[0],commit_minus_caller_limit_ns=commit[1]-c_dead,
                commit_minus_server_limit_ns=commit[1]-s_dead,header_commit_overlap_ns=overlap(hdr,commit),
                header_idle_overlap_ns=overlap(hdr,idle),commit_after_header_ns=commit[1]-hdr[1],
                frame_bytes=ready['value'],final_write_ns=writer[1]-writer[0],final_write_result=ce,**mark_fields)
    if failed:
        need(all('readback' not in e['stage'] for e in s) and commit[0]<min(c_dead,s_dead,hdr[1]) and
             commit[1]>max(c_dead,s_dead,hdr[1]),'late commit without readback')
        need(final['io_kind']=='Some(WouldBlock)' and final['os_error']=='Some(11)' and
             single(s,'server_final_write','io')['io_kind']=='Some(TimedOut)','failed write')
        values.update(readback_ns=None,readback_commit_ns=None)
    else:
        rb=interval(s,'directory_readback_begin')
        rc=interval(s,'directory_readback_commit')
        need(commit[1]<=rb[0]<=rb[1]<=rc[0]<=rc[1]<=op[1]<=s_dead and final['at_ns']<=c_dead,'readback')
        values.update(readback_start_at=rb[0],readback_end_at=rc[1],readback_ns=rc[1]-rb[0],
                      readback_begin_ns=rb[1]-rb[0],readback_body_ns=rc[0]-rb[1],readback_commit_ns=rc[1]-rc[0],
                      commit_to_readback_ns=rb[0]-commit[1])
    return values


def success_path(output,path,trace):
    observations=exchanges(output)
    need(len(observations)==(1 if path==0 else 2) and all(x['local']==1 and x['last_stage']=='complete'
         and x['response_bytes']==41 and x['error']=='None' for x in observations),'complete exchanges')
    groups=captures(output)
    need(len(groups)==((2 if path==1 else 1)if trace else 0),'capture count')
    for i,x in enumerate(observations):
        x.update(announcement=i+1,path=path,source_phase=[['before_budget'],['sequence_1','sequence_2'],
                 ['unavailable','provider']][path][i])
        if trace:
            group=i if path==1 else 0
            occurrence=i if path==2 else 0
            marker=i+1 if path else None
            x.update(capture=group,**trace_budgets(groups[group],occurrence,marker))
    return observations


def failure(output,path,traced):
    x=exchanges(output)
    need(len(x)==1 and x[0]['last_stage']=='reply_header' and x[0]['response_bytes']==0 and
         x[0]['error']=='Some(("io", Some(WouldBlock), Some(11)))' and x[0]['exchange_ns']>=200000000,'reader timeout')
    out=x[0]
    line=[427,1445,509][path]
    need('discovery/tests.rs:'+str(line)+':' in output,'fixture failure')
    out.update(path=path,source_line=line,observed_loop_value=None)
    groups=captures(output,True)
    need(len(groups)==int(traced),'failed probes')
    if traced:
        out.update(capture=0,**trace_budgets(groups[0],0,None,True))
    return out


def stats(values):
    return dict(n=len(values),minimum=min(values),median=statistics.median(values),maximum=max(values))


def table(rows):
    fields=list(dict.fromkeys(k for row in rows for k in row))
    text=io.StringIO()
    w=csv.DictWriter(text,fieldnames=fields,lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return text.getvalue()


