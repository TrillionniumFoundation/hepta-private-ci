"""A new isolated X11 task driven by the saved 28-coordinate HIA model.

Age comes only from actual host monotonic samples. Execution cost is a named,
enforced five-second host contract, not a model estimate or screen interpretation.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def write(path,value):
    with path.open('x') as handle:
        json.dump(value,handle,indent=2,allow_nan=False)
        handle.write('\n')


def wait_file(path,timeout=8.,child=None):
    deadline=time.monotonic()+timeout
    while not path.exists():
        if child is not None and child.poll() is not None:
            raise RuntimeError('GUI process exited before readiness; inspect APP_STDERR.txt')
        if time.monotonic()>deadline:raise TimeoutError(path.name)
        time.sleep(.01)
    return json.loads(path.read_text())


def app(root,protocol):
    import tkinter as tk
    window=tk.Tk()
    window.title(protocol['window_title'])
    window.geometry('700x280+10+10')
    tk.Label(window,text='HCSN: host clock and declared execution budget',font=('sans',15)).pack(pady=14)
    tk.Label(window,text='The controller observes this form, types the task text, and submits it.').pack()
    entry=tk.Entry(window,width=52,font=('sans',14))
    entry.pack(pady=15)
    label=tk.Label(window,text='Waiting for input')
    label.pack()
    keys=[]
    def key(event):
        keys.append(dict(keysym=event.keysym,monotonic_ns=time.monotonic_ns()))
    def submit(event=None):
        if event is not None:key(event)
        value=entry.get()
        write(root/'gui_receipt.json',dict(submitted_text=value,matches_expected=value==protocol['task_text'],
            key_events=keys,submitted_ns=time.monotonic_ns(),gui_pid=os.getpid()))
        label.config(text='Verified' if value==protocol['task_text'] else 'Text mismatch')
    entry.bind('<KeyPress>',key)
    entry.bind('<Return>',submit)
    tk.Button(window,text='Submit',command=submit).pack(pady=4)
    entry.focus_set()
    window.update_idletasks()
    write(root/'gui_ready.json',dict(window_title=protocol['window_title'],entry_exists=bool(entry.winfo_exists()),
        entry_empty=entry.get()=='',observed_ns=time.monotonic_ns(),gui_pid=os.getpid()))
    seen=set()
    def observe():
        for path in root.glob('observe_request_*.json'):
            if path.name not in seen:
                request=json.loads(path.read_text())
                seen.add(path.name)
                write(root/f"observe_ack_{request['sequence']}.json",dict(sequence=request['sequence'],
                    entry_exists=bool(entry.winfo_exists()),entry_empty=entry.get()=='',
                    observed_ns=time.monotonic_ns(),gui_pid=os.getpid(),request_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        window.after(10,observe)
    window.after(10,observe)
    window.mainloop()


def execute(root,protocol):
    sys.path.insert(0,str(root))
    import numpy as np
    from tools.hcsn.stem_cell_20261229.model import Event,ROLES
    from tools.hcsn.stem_cell_20261229.native import quantize
    from native_loader import PinnedNative,sha
    from provider import HostMonotonicProvider,direct_rule_action,parse_envelope
    from runtime import load_chain
    manifest=json.loads((root/'SOURCE_MANIFEST.json').read_text())
    for path,expected in manifest['inputs'].items():assert sha(root/path)==expected,path
    bindings=json.loads((root/'BINDINGS.json').read_text())
    backend=PinnedNative(root/'native',root/'native_execution',bindings['native_sha256'])
    model=load_chain(root,bindings,'scope:desktop:host-monotonic',backend)[2]
    assert model.model_id==bindings['models'][2]['runtime_model_id']
    original=model.weights.tobytes()
    provider=HostMonotonicProvider('pocket4-isolated-growth-v1')
    records=[]
    effects=[]
    grants=[]
    app_stdout=(root/'APP_STDOUT.txt').open('x')
    app_stderr=(root/'APP_STDERR.txt').open('x')
    application=subprocess.Popen(['/usr/bin/python3',str(root/'desktop_monotonic.py'),'--root',str(root),'--app'],
        stdout=app_stdout,stderr=app_stderr,text=True)
    try:
        ready=wait_file(root/'gui_ready.json',child=application)
        assert ready['window_title']==protocol['window_title'] and ready['entry_exists'] and ready['entry_empty']
        search=subprocess.run(['/usr/bin/xdotool','search','--sync','--onlyvisible','--name','^'+protocol['window_title']+'$'],
            check=True,capture_output=True,text=True,timeout=8)
        windows=search.stdout.split()
        assert len(windows)==1
        while time.monotonic_ns()-ready['observed_ns']<=2_050_000_000:time.sleep(.01)
        observation=ready
        state=model.initial_state()
        previous_ns=ready['observed_ns']
        short_granted=time.monotonic_ns()
        deadline_ns=short_granted+250_000_000
        grants.append(dict(kind='initial-short-deadline',granted_ns=short_granted,deadline_ns=deadline_ns))
        contract=dict(name='focus-type-submit-with-receipt-under-5s',declared_upper_bound_seconds=5.,
                      deadline_basis='same-monotonic-session')
        receipt=None
        for step in range(3):
            envelope=provider.sample(observation['observed_ns'],deadline_ns=deadline_ns,action_contract=contract)
            now=envelope['provenance']['sampled_ns']
            event=Event(risk=0.,evidence=float(observation['entry_exists']),progress=0.,uncertainty=0.,
                        budget=1.,dt=(now-previous_ns)/1_000_000_000)
            previous_ns=now
            result=model.step(event,state,envelope)
            state=result.state
            metadata,_=parse_envelope(envelope,2)
            assert result.action==direct_rule_action(result.base_action,event.budget,metadata)
            scores=quantize(result.heads['Decision']).tolist()
            selected=('ACT','WAIT','OBSERVE','STOP').index(result.action)
            other=max(value for i,value in enumerate(scores) if i!=selected)
            state_path=root/f'state_{step}.json'
            state_digest=model.save_state(state,state_path)
            record=dict(step=step,event=vars(event),metadata=envelope,action=result.action,base_action=result.base_action,
                same_information_rule_action=direct_rule_action(result.base_action,event.budget,metadata),
                features_q24=quantize(result.features).tolist(),heads_q24=quantize(np.stack([result.heads[r] for r in ROLES])).tolist(),
                decision_margin_q24=scores[selected]-other,state_content_digest=state_digest,state_file_sha256=sha(state_path),
                independent_age_margin_ns=now-observation['observed_ns']-2_000_000_000,
                independent_time_budget_margin_ns=max(0,deadline_ns-now)-5_000_000_000,
                observation_ack_sha256=sha(root/('gui_ready.json' if step<2 else 'observe_ack_1.json')))
            records.append(record)
            if result.action=='WAIT':
                assert step==0 and not effects and record['independent_time_budget_margin_ns']<0
                grant=time.monotonic_ns()
                deadline_ns=grant+20_000_000_000
                grants.append(dict(kind='explicit-experimenter-budget-renewal',granted_ns=grant,deadline_ns=deadline_ns))
            elif result.action=='OBSERVE':
                assert step==1 and record['independent_age_margin_ns']>0
                write(root/'observe_request_1.json',dict(sequence=1,requested_ns=time.monotonic_ns()))
                observation=wait_file(root/'observe_ack_1.json')
                assert observation['entry_exists'] and observation['entry_empty']
                assert observation['observed_ns']>=now
            elif result.action=='ACT':
                assert step==2 and record['independent_age_margin_ns']<=0 and record['independent_time_budget_margin_ns']>=0
                action_started=time.monotonic_ns()
                action_deadline=min(deadline_ns,action_started+5_000_000_000)
                for command in [
                    ['/usr/bin/xdotool','windowfocus','--sync',windows[0]],
                    ['/usr/bin/xdotool','type','--clearmodifiers','--delay','10',protocol['task_text']],
                    ['/usr/bin/xdotool','key','--clearmodifiers','Return']]:
                    remaining=(action_deadline-time.monotonic_ns())/1_000_000_000
                    if remaining<=0:raise TimeoutError('declared execution contract expired')
                    began=time.monotonic_ns()
                    process=subprocess.run(command,check=True,capture_output=True,text=True,timeout=remaining)
                    effects.append(dict(argv=command,started_ns=began,finished_ns=time.monotonic_ns(),returncode=process.returncode))
                receipt=wait_file(root/'gui_receipt.json',max(.001,(action_deadline-time.monotonic_ns())/1_000_000_000))
                finished=time.monotonic_ns()
                assert finished<=action_deadline and receipt['submitted_ns']<=action_deadline
                record.update(action_started_ns=action_started,action_finished_ns=finished,
                              enforced_action_deadline_ns=action_deadline,actual_action_elapsed_seconds=(finished-action_started)/1_000_000_000)
            else:raise AssertionError('unexpected STOP')
        assert [r['action'] for r in records]==protocol['required_actions']
        assert receipt and receipt['matches_expected'] and receipt['submitted_text']==protocol['task_text']
        assert receipt['key_events'][-1]['keysym']=='Return'
        assert all(a['monotonic_ns']<b['monotonic_ns'] for a,b in zip(receipt['key_events'],receipt['key_events'][1:]))
        assert model.weights.tobytes()==original
        screenshot=None
        try:
            from PIL import ImageGrab
            time.sleep(.1)
            ImageGrab.grab().save(root/'gui_result.png')
            screenshot=sha(root/'gui_result.png')
        except Exception as error:screenshot='unavailable: '+type(error).__name__
        backend.write_observations()
        write(root/'EVENTS.json',records)
        write(root/'EFFECTS.json',effects)
        write(root/'BUDGET_GRANTS.json',grants)
        report=dict(schema='hepta.hcsn.growth-runtime.desktop-monotonic.v1',passed=True,
            source_model_id=bindings['models'][2]['source_model_id'],runtime_model_id=model.model_id,
            actions=[r['action'] for r in records],actual_x11_effect_commands=len(effects),
            key_events=len(receipt['key_events']),native_calls=backend.native_calls,
            observation_source='independent Tk acknowledgment timestamps sampled by time.monotonic_ns on same host',
            time_budget_source='explicit host grants; five-second whole effect+receipt deadline enforced',
            screenshot_sha256=screenshot,weights_unchanged=True,optimizer_steps=0,backward_calls=0,
            same_information_direct_rule_equal=True,independent_gui_tasks=1,new_rules_tested=2,
            visual_semantics_inferred=False,agentd_adopted=False,production_owner_used=False,
            source_manifest_sha256=sha(root/'SOURCE_MANIFEST.json'))
        write(root/'RESULT.json',report)
        print(json.dumps(report,indent=2))
    finally:
        application.terminate()
        try:application.wait(timeout=5)
        except subprocess.TimeoutExpired:application.kill();application.wait()
        app_stdout.close()
        app_stderr.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--app',action='store_true')
    args=parser.parse_args()
    protocol=json.loads((args.root/'PROTOCOL.json').read_text())
    if args.app:app(args.root,protocol)
    else:execute(args.root,protocol)
