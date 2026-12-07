"""Real Q24 kernel readback of the label-free cached-feature mapping."""
import argparse
from pathlib import Path
from native_runs import execute, read, save, sha


def main():
    p=argparse.ArgumentParser()
    for name in ['binary','binary-pin','mapping','out']: p.add_argument('--'+name,required=True)
    args=p.parse_args(); mapping=Path(args.mapping); out=Path(args.out)
    out.mkdir(parents=True,exist_ok=False)
    source=mapping/'NATIVE_INPUT.json'; preliminary=read(mapping/'RESULT.json')
    assert preliminary['status']=='passed' and preliminary['input_sha256']==sha(source)
    assert not preliminary['native_execution_performed'] and preliminary['fits']==0
    wire=read(source); obs=read(mapping/'OBSERVATIONS.json')
    assert all('action' not in row for split in ['train','validation'] for row in wire[split])
    execution=execute(Path(args.binary),args.binary_pin,source,out/'native',out/'execution')
    assert execution['returncode']==0 and not execution['candidate_persisted']
    actual=read(out/'native/MAP.json')
    assert actual['fit_count']==0 and not actual['action_labels_supplied']
    for split in ['train','validation']:
        rows=[row for row in obs if row['partition']==split]
        assert [row['id'] for row in rows]==[row['id'] for row in wire[split]]
        assert actual['parent_'+split]==[row['expected_native_scores_q24'] for row in rows]
    result=dict(status='passed',actual_native_rows=len(obs),integer_scores_all_equal=True,
                analytical_margin_certified_rows=preliminary['all_competitor_margin_certified_rows'],
                original_mps_argmax_all_equal=preliminary['all_actual_argmax_equal'],
                fits=0,backward_calls=0,new_full_forwards=0,fresh_used=False,
                encoder_scope='precomputed pinned Qwen features, not native transformer execution',
                teacher_quality_qualified=False,adoption=False,useful_work=False,
                source_sha256=sha(source),native_map_sha256=sha(out/'native/MAP.json'),execution=execution)
    save(out/'RESULT.json',result);print(result)


if __name__=='__main__':main()
