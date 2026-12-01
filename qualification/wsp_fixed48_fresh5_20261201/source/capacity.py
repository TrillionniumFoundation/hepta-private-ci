"""Exact byte allowances for the frozen five-arm/32-world retention layout.

No graph, model, sampler, serializer replacement or compression assumption.
The old source-bound 1317-node/1316-edge enumeration is an explicit premise.
Successful runtime records additionally enforce the stated finite field caps.
"""
MIB=1<<20
NODES,EDGES=1317,1316
CURRENT_CAP=32*MIB
GROUP_CAP=64*MIB
GROUP_TOTAL_CAP=448*MIB
GROUP_SLOTS=29
META_CAP=4*MIB
BATCH_RECORD_CAP=48<<10
LOG_ADMISSION_CAP=24*MIB

def bounds():
    # The first three sections and construction observations are unchanged
    # original schema bounds, not newly measured private data.
    sections=dict(
        original_build_return=1288939,
        normalized_graph=1689840,
        features_and_hidden=1412144,
        five_arm_seven_arrays=600*NODES,
        four_exact_certificates=4*65536,
        final_result=4*65536+7*10240+5*2048+32768,
        seven_construction_observations=7*(3400+512+1024+256),
        public_schedule_and_feature_report=8192+16384+128,
        forty_three_checkpoint_records=(43*(3400+2048+512)+
            35*(12288+3400)+93*2048+50*10240),
        at_most_256_frame_headers=256*41+32)
    world=sum(sections.values())
    groups=32*(world+128)+GROUP_SLOTS*20
    per_group=(GROUP_CAP-20)//(world+128)
    ledger=64*(3400+400+100)+3*(3400+1024+100)+(3400+65536+100)
    manifest=32*400+GROUP_SLOTS*256+1024
    return dict(schema='hepta-five-arm32-retention-bound-v1',
        status='CONDITIONAL_SOURCE_SCHEMA_BOUND_NOT_A_RUNTIME_MEASUREMENT',
        inherited_nodes=NODES,inherited_edges=EDGES,
        inherited_state_key_bytes=466098,inherited_tagged_state_bytes=533253,
        sections=sections,current_upper_bytes=world,current_cap_bytes=CURRENT_CAP,
        thirty_two_groups_upper_bytes=groups,group_total_cap_bytes=GROUP_TOTAL_CAP,
        occupied_groups_upper=(32+per_group-1)//per_group,group_slots=GROUP_SLOTS,
        success_ledger_upper_bytes=ledger,success_manifest_upper_bytes=manifest,
        each_metadata_cap_bytes=META_CAP,
        with_failed_current_two_metadata_and_admitted_logs=groups+64*MIB,
        with_additional_pending_manifest=groups+68*MIB,
        scientific_archive_cap_bytes=512*MIB,persisted_package_cap_bytes=544*MIB,
        per_batch_ledger_record_cap_bytes=BATCH_RECORD_CAP,
        logs_are_post_reap_admission_cap_not_a_log_truncation_mechanism=True,
        fraction_denominator_exponent=7518,fraction_component_ascii_cap=2267,
        compression_ratio_assumed=False,CPU_completion_upper_bound_known=False,
        models_or_entropy_executed=0,production_adoption=False)
