"""Metadata-only preselection plan. Does not restore a model or read data.

This creates no scientific authority. The actual checkpoint export and the
future selector publication are admitted separately. G compares this output
to the unchanged bridge's preparation_plan function.
"""
import argparse
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from n7_bootstrap import paths
ROOT=paths()
from pp_io import external,parse,save,read
from pp_contract import freeze as require_freeze
from pe_contract import EPISODES,PARTICIPANTS,EXPOSURE,digest
from n7_encoder_lock import actual_lock


def make(frozen,pins):
    require_freeze(frozen)
    required={'inventory_pin','producer_source_pin','encoder_lock_pin','window_rule_pin'}
    if set(pins)!=required:raise ValueError('Four exact already-frozen metadata/source locks')
    for pin in pins.values():external(pin,4<<20)
    port=parse(read(ROOT/'CPU_ADMISSION_PORT.json',1<<20))
    if port.get('frozen') is not True:raise ValueError('Final explicit CPU source port must precede the plan')
    _,lock_proof=actual_lock(pins['encoder_lock_pin'],port=port,source_root=ROOT)
    value={'schema':'ndu.modal4.prospective-public-preparation-plan.v1',
        'model_freeze_identity':frozen['identity'],'episodes':EPISODES,'participants':PARTICIPANTS,
        'inventory':pins['inventory_pin'],'producer_source':pins['producer_source_pin'],
        'encoder_lock':pins['encoder_lock_pin'],'window_rule':pins['window_rule_pin'],
        'one_window_per_video':True,'reward_based_selection':False,
        'all_seven_or_preserved_incomplete_result':True,'replacement_or_dropping_failed_videos':False,
        'previous_32_participant_cohorts_excluded':True,'history_scope':EXPOSURE,
        'new_public_observed_files':28,'new_raw_unit_F32_pair_files':28,
        'new_encoder_forwards_if_not_preexisting':28,
        'operator_annotation_and_media_IO_must_be_disclosed':True,
        'generator_may_not_consume_private_descriptor_or_target':True,'no_execution_authority':True}
    return {'value':value,'identity':digest(value)},lock_proof


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--input',type=Path,required=True)
    ap.add_argument('--input-bytes',type=int,required=True);ap.add_argument('--input-sha256',required=True)
    ap.add_argument('--output',type=Path,required=True);args=ap.parse_args()
    value=parse(external({'path':str(args.input),'bytes':args.input_bytes,'sha256':args.input_sha256},2<<20))
    frozen=parse(external(value['model_freeze'],1<<20));result,proof=make(frozen,value['plan_pins'])
    save(Path(str(args.output)+'.ENCODER_LOCK_ADMISSION.original.json'),proof)
    print(save(args.output,result))


if __name__=='__main__':main()
