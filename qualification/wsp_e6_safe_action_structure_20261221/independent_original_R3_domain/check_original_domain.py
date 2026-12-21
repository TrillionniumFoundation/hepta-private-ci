"""Original R3 parameter-domain check only; no head, gates, solver or F32."""
import gzip
import hashlib
import io
import json
import math
import os
import struct
import time
import traceback
import zipfile
from fractions import Fraction as F
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def save(path,value):
    with path.open('x') as f:
        json.dump(value,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())


def main():
    assert __debug__
    raw_protocol=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();protocol=json.loads(raw_protocol)
    assert pin(Path(__file__).read_bytes())==protocol['source_pin']
    output=ROOT/'execution_v1';output.mkdir(mode=0o700,exist_ok=False)
    save(output/'CLAIM.json',dict(key=protocol['key'],protocol=pin(raw_protocol),source=protocol['source_pin'],automatic_retry=False))
    start_cpu,start_wall=time.process_time(),time.monotonic()
    result=dict(status='STARTED',completed=False,new_solver_calls=0,new_model_calls=0,new_head_calls=0,
        new_candidates=0,new_DP_calls=0,old_active_rows_checked=0,old_constant_or_B_trust_checks=0,
        new_target_comparisons_checked=0,F32_conversions=0,quality_or_old_protection_admission=False)
    try:
        data={}
        for role,item in protocol['inputs'].items():
            raw=Path(item['path']).read_bytes();assert pin(raw)=={k:item[k] for k in ('bytes','sha256')}
            data[role]=raw
        parameters=data['SHARED_PARAMETERS.f64le'];assert len(parameters)==686*8
        words=struct.unpack('<686d',parameters);assert all(math.isfinite(x) for x in words)
        exact=[F.from_float(x) for x in words]
        q0=exact[:147];fixed_B=exact[441:490];parent=exact[490:686]
        with zipfile.ZipFile(io.BytesIO(data['SHARED_EXACT_CONTRACT.zip'])) as archive:
            contract=json.loads(archive.read('CONTRACT.json'))
            common=json.loads(archive.read('COMMON_COMPILE_RESULT.json'))
        assert contract['parameter_layout_f64_words']==dict(q0=[0,147],lower=[147,294],upper=[294,441],B49=[441,490],parent196=[490,686])
        eta=F(contract['outer_box_halfside_exact']);radius_squared=F(contract['head_radius_squared_exact'])
        assert eta==F(112263146002103006206191890674319089359,340282366920938463463374607431768211456)
        assert radius_squared==16 and str(eta)==common['outer_box_halfside_exact']
        assert pin(parameters[:147*8])=={k:common['q0'][k] for k in ('bytes','sha256')}
        network=json.loads(gzip.decompress(data['SHARED_R3_MODEL.json.gz']))['network']
        assert len(network['w2'])==len(network['b2'])==4 and all(len(row)==48 for row in network['w2'])
        original_rows=[struct.pack('<49d',*(row+[bias])) for row,bias in zip(network['w2'],network['b2'])]
        original_Q=b''.join(original_rows[:3]);original_B=original_rows[3]
        assert original_Q==parameters[:147*8] and original_B==parameters[441*8:490*8]
        coordinates=[]
        for index,(q,p) in enumerate(zip(q0,parent[:147])):
            delta=q-p;slack=eta-abs(delta)
            coordinates.append(dict(index=index,action_block=index//49+1,coordinate_with_bias=index%49,
                q0_exact=str(q),parent_exact=str(p),delta_exact=str(delta),lower_exact=str(p-eta),upper_exact=str(p+eta),
                box_slack_exact=str(slack),within_original_box=slack>=0))
        q_distance=sum(((q-p)**2 for q,p in zip(q0,parent[:147])),F(0))
        b_distance=sum(((b-p)**2 for b,p in zip(fixed_B,parent[147:])),F(0))
        full_distance=q_distance+b_distance
        assert str(b_distance)==common['fixed_B_norm_squared_exact']
        assert str(radius_squared-b_distance)==common['original_Q_radius_squared_exact']
        box_pass=all(row['within_original_box'] for row in coordinates)
        ball_pass=full_distance<=radius_squared
        minimum_slack=min(F(row['box_slack_exact']) for row in coordinates)
        maximum_delta=max(abs(F(row['delta_exact'])) for row in coordinates)
        save(output/'COORDINATE_BOX_CHECKS.private.json',coordinates)
        for role,item in protocol['inputs'].items():assert pin(Path(item['path']).read_bytes())=={k:item[k] for k in ('bytes','sha256')}
        result.update(status='ORIGINAL_R3_PARAMETER_DOMAIN_PASS' if box_pass and ball_pass else 'ORIGINAL_R3_PARAMETER_DOMAIN_FAIL',completed=True,
            scientific_key=protocol['key'],parameter_box_coordinates=147,full_head_distance_coordinates=196,
            original_F64_q0_words_unchanged=True,original_F64_fixed_B49_words_unchanged=True,
            original_q0_pin=pin(original_Q),original_fixed_B49_pin=pin(original_B),original_full196_head_pin=pin(original_Q+original_B),
            parent_is_original_parent196_not_q0=True,all_inputs_unchanged=True,
            original_eta_exact=str(eta),original_full196_radius_squared_exact=str(radius_squared),
            q0_original_parent_box_passed=box_pass,original_full196_R4_passed=ball_pass,
            Q147_parent_distance_squared_exact=str(q_distance),B49_parent_distance_squared_exact=str(b_distance),
            full196_parent_distance_squared_exact=str(full_distance),full196_squared_radius_slack_exact=str(radius_squared-full_distance),
            minimum_box_slack_exact=str(minimum_slack),maximum_abs_parent_coordinate_delta_exact=str(maximum_delta),
            display_only_approximations=dict(Q147_distance_squared=float(q_distance),B49_distance_squared=float(b_distance),
                full196_distance_squared=float(full_distance),minimum_box_slack=float(minimum_slack),maximum_abs_delta=float(maximum_delta)),
            meaning='Original saved R3 is checked only for its parameter domain; no old behavior protection or new full target table was evaluated.')
    except BaseException as exc:
        result.update(status='FAILED_CLOSED',error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
    finally:
        result.update(cpu_seconds=time.process_time()-start_cpu,wall_seconds=time.monotonic()-start_wall,
            result_fsync_reporting_cost_excluded=True)
        save(output/'RESULT.json',result)
        print(json.dumps(dict(path=str(output/'RESULT.json'),**pin((output/'RESULT.json').read_bytes()),status=result['status'],
            cpu_seconds=result['cpu_seconds'],wall_seconds=result['wall_seconds'])),flush=True)
    if not result['completed']:raise SystemExit(1)


if __name__=='__main__':main()
