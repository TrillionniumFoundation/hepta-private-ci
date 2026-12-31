"""Real subprocess qualification of the local JSON CLI, with synthetic data only."""
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
from affine_exact import Budget,Line
from ledger_model import Removal,canonical_json,state_wire,state_digest,message_wire
from envelope_ledger import empty,prepare_batch,apply
from qualification_common import context,invoke,COUNTS

ROOT=Path(__file__).resolve().parent
CLI_RECEIPTS=[]


def run_cli(number,state,operations):
    document=dict(schema='hepta.affine-ledger.cli-input.v1',initial_state=state_wire(state),operations=operations)
    inp=ROOT/('CLI_CASE_'+str(number)+'_INPUT.json')
    out=ROOT/('CLI_CASE_'+str(number)+'_OUTPUT.json')
    data=canonical_json(document)+b'\n'
    with inp.open('xb') as stream:stream.write(data)
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    started=time.perf_counter()
    receipt=dict(case=number,input_bytes=len(data),input_sha256=hashlib.sha256(data).hexdigest(),started=True)
    CLI_RECEIPTS.append(receipt)
    COUNTS['cli_invocations']+=1
    try:
        process=subprocess.run([sys.executable,'-B',str(ROOT/'envelope_cli.py'),'--input',str(inp),'--output',str(out)],
                               capture_output=True,timeout=30,check=False)
        receipt.update(exit_code=process.returncode,stdout_bytes=len(process.stdout),stderr_bytes=len(process.stderr))
        for suffix,content in (('stdout',process.stdout),('stderr',process.stderr)):
            with (ROOT/('CLI_CASE_'+str(number)+'_'+suffix+'.log')).open('xb') as stream:stream.write(content)
        assert process.returncode==0,process.stderr.decode()
        assert process.stderr==b''
        result=json.loads(out.read_text())
        assert result['status']=='completed'
        assert inp.read_bytes()==data
        assert result['input_sha256']==receipt['input_sha256']
        encoded=out.read_bytes()
        receipt.update(status='passed',output_bytes=len(encoded),output_sha256=hashlib.sha256(encoded).hexdigest(),
                       events=len(result['events']),rejected_events=sum(x['status']=='rejected' for x in result['events']))
        for event in result['events']:
            if event['status']=='rejected':
                assert event['original_state_preserved']
                assert event['before_state_sha256']==event['after_state_sha256']
                assert hashlib.sha256(canonical_json(event['preserved_state'])).hexdigest()==event['before_state_sha256']
        COUNTS['cli_completed']+=1
        return result
    except Exception as exc:
        receipt.update(status='failed',error_type=type(exc).__name__,error=str(exc))
        raise
    finally:
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt['whole_cli_wall_seconds']=time.perf_counter()-started
        receipt['whole_cli_cpu_seconds']=(after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime)
        receipt['children_max_rss_kib_observed']=after.ru_maxrss


def real_cli_cases():
    ctx=context(columns=2)
    raw_a=((Line(F(2),F(0)),),(Line(F(0),F(1)),))
    raw_b=((Line(F(1),F(0)),),(Line(F(1),F(-1)),))
    a=invoke(prepare_batch,ctx,'a','node-a',raw_a)
    b=invoke(prepare_batch,ctx,'b','node-b',raw_b)
    blank=invoke(empty,ctx)
    operations=[{'op':'apply','message':message_wire(message)} for message in (a,b,Removal(ctx,'a'))]
    operations.extend(({'op':'query','u':['1','2']},{'op':'apply','message':message_wire(a)},
                       {'op':'query','u':['1','4']}))
    result=run_cli(1,blank,operations)
    assert all(x['status']=='completed' for x in result['events'])
    assert result['events'][3]['values']==[['1','1'],['1','2']]
    assert result['events'][5]['values']==[['1','1'],['3','4']]
    expected=invoke(apply,invoke(apply,invoke(apply,blank,a),b),Removal(ctx,'a'))
    assert result['state']==state_wire(expected)
    limited=context(budget=Budget(max_global_segments_per_column=1))
    aa=invoke(prepare_batch,limited,'a','node',((Line(F(0),F(1)),),))
    bb=invoke(prepare_batch,limited,'b','node',((Line(F(1),F(-1)),),))
    cc=invoke(prepare_batch,limited,'c','node',((Line(F(2),F(0)),),))
    operations=[{'op':'apply','message':message_wire(m)} for m in (aa,bb,cc,bb)]
    operations.append({'op':'query','u':['1','2']})
    second=run_cli(2,invoke(empty,limited),operations)
    assert [x['status'] for x in second['events']]==['completed','rejected','completed','completed','completed']
    assert second['events'][1]['error_type']=='BudgetRejected'
    assert second['events'][-1]['values']==[['2','1']]
    changed=invoke(prepare_batch,ctx,'a','node-a',((Line(F(9),F(0)),),raw_a[1]))
    ids=dict(ctx.identities);ids['basis_sha256']='f'*64
    other=replace(ctx,identities=tuple(sorted(ids.items())))
    malformed=message_wire(b)
    malformed['payload']['columns'][0][0][2]=['2','2']
    third_ops=[{'op':'apply','message':message_wire(changed)},
               {'op':'apply','message':message_wire(Removal(other,'b'))},
               {'op':'apply','message':malformed},
               {'op':'join','state':state_wire(expected)},
               {'op':'query','u':['1','2']}]
    third=run_cli(3,expected,third_ops)
    assert [x['status'] for x in third['events']]==['rejected','rejected','rejected','completed','completed']
    assert third['state']==state_wire(expected)
    assert third['final_state_sha256']==state_digest(expected)
    return dict(cli_invocations=3,events=16,rejected_events=4,full_rejected_states_saved=True,
                input_files_unchanged=True,receipts=CLI_RECEIPTS)
