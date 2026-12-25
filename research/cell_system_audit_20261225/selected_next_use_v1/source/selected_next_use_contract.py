"""Fixed original-byte bindings and the separately authorized one-call scope."""
ORIGINALS = {'original_call': {'bytes': 6823,
                   'path': '/home/qian-qi/hepta-cell-fcf2-moment-v2-result-20261225-v1/units/a3.s0/a2.msr1.v2.s0.vc.c.002/CALL_000_RESULT.json',
                   'sha256': 'a451733854830e1ca828ba0f09cbeaf90b505470260cf2742a9472b75e8af7a3'},
 'original_input': {'bytes': 35853,
                    'path': '/home/qian-qi/hepta-cell-fcf2-moment-v2-result-20261225-v1/units/a3.s0/a2.msr1.v2.s0.vc.c.002.INPUT.json',
                    'sha256': '448d1f875f3145755a0411881a2bd647697184742b130f130d3bf29bd5667430'},
 'owner_selection': {'bytes': 7898,
                     'path': '/home/qian-qi/hepta-cell-fcf2-moment-v2-result-20261225-v1/units/a3.s0/a2.msr1.v2.s0.vc.c.002/OWNER_HEAD_SELECTION.json',
                     'sha256': '52d21652c8b94cd79ba41034c3d9126fd76784fa5e752af5ec3f0e4bc90401da'},
 'scientific_selection': {'bytes': 2574,
                          'path': '/home/qian-qi/hepta-cell-fcf2-moment-v2-result-20261225-v1/units/a3.s0/phase.a4.a3.s0.moment_v2.retain/SCIENTIFIC_SELECTION_RESULT.json',
                          'sha256': 'e42fac192583edc4f401370b18c5cad211784875bffb0a3a5185ad788f206f76'},
 'v2_exit': {'bytes': 495,
             'path': '/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2ac76453b-d253-25008/exit.json',
             'sha256': '081fcb0413d8ce0f3689724bfe46bd30b5562783789ef3acb565b333a501ba49'},
 'v2_go': {'bytes': 2463,
           'path': '/home/qian-qi/hepta-cell-fcf2-moment-v2-source-20261225-v1/contracts/ROOT_GO.json',
           'sha256': 'aa3a2aadbb6169799d7dd09d5eae3e07310f8893d50dc141cf06211889f0819e'},
 'v2_inputs': {'bytes': 12130,
               'path': '/home/qian-qi/hepta-cell-fcf2-moment-v2-source-20261225-v1/contracts/EXECUTION_INPUTS.json',
               'sha256': '5e892f8fbfae161e4528daf35611b965df7b7973aa2b693836bcbae6438ee651'},
 'v2_request': {'bytes': 1235,
                'path': '/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2ac76453b-d253-25008/request.json',
                'sha256': '60d9791acdc1d177525a9b08430189340a60ac784150c732a0ee67d6e9a564f8'},
 'v2_result': {'bytes': 20842,
               'path': '/home/qian-qi/hepta-cell-fcf2-moment-v2-result-20261225-v1/V2_EVALUATION_RESULT.json',
               'sha256': 'bc32a36f4196280543793b59666848f643d62a4901e503e423c9074803c8f8d6'},
 'v2_start': {'bytes': 8318,
              'path': '/home/qian-qi/hepta-cell-fcf2-moment-v2-result-20261225-v1/V2_EVALUATION_START.json',
              'sha256': 'aed37a2c58fd3fe7742ea5270e679c6ec1a2ca59605cc0ac5644564a9b4c87e7'},
 'v2_witness': {'bytes': 208,
                'path': '/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2ac76453b-d253-25008/exit.witness.json',
                'sha256': '33d51160d678ae25cab9e82ae16a7030751fac13e0902f931f5067422c149b81'}}

INHERITED_FIELDS = ('a2_binary',
 'a2_capacity_admission',
 'a2_parent_qualification',
 'a2_qualification',
 'a2_source_manifest',
 'python',
 'runtime_owner_contract',
 'profile',
 'owner_valid_from_ms',
 'owner_expires_ms')

SCOPE = {'E_reads': 0,
 'StudyChain_generation_closure': False,
 'a2_learning_generation_field': 2,
 'automatic_retries': 0,
 'controller_audit_is_OS_isolation': False,
 'final_outer_costs_need_actual_originals': True,
 'historical_CellParameterOwner_recovered': False,
 'intent': 'one_original_selected_owner_consumption_consistency',
 'label_file_reads': 0,
 'legacy_ledger_initializer_max_active_ns': 1200000000000,
 'maximum_selected_next_use_Reader_calls': 1,
 'memory_limit_bytes': 2147483648,
 'native_calls': 0,
 'new_current_invocation_consumer_owner': True,
 'new_formal_training_generations': 0,
 'new_generalization_claim': False,
 'old_profile_or_expiry_renewed': False,
 'original_ArtifactOwner_read_only': True,
 'outer_logs_hard_capped': False,
 'outer_tail_max_seconds': 60,
 'outer_timeout_seconds': 180,
 'production_adoption_authority': False,
 'resume_old_study': False,
 'role_payload_file_reads': 0,
 'seed': 20261223101,
 'solver_calls': 0,
 'source_exclusive_root_writer_assumed': True,
 'total_Reader_hard_cap': 1,
 'training_Reader_calls': 0,
 'unit_active_limit_ns': 120000000000,
 'unit_output_limit_bytes': 536870912}

ADDED = {'source/selected_next_use_access.py',
 'source/selected_next_use_contract.py',
 'source/selected_next_use_entry.py',
 'source/selected_next_use_gate.py',
 'source/selected_next_use_runtime.py'}

OPERATION = 'a2.selnu.v1.s0.nu.sn.001'

UNIT = 'box_lsq:20261223101'

SEED = 20261223101

HEAD_SHA = '35e507b079dc8cbe9d6900b751569df44a4def1548b6414857cd729a1d968ad7'

BASE_SOURCE_SHA = 'c95a66618f26f37e9b5b51aa960256ef839fe97970c975eb23d67a1035acae73'

BASE_INPUTS_SHA = '5e892f8fbfae161e4528daf35611b965df7b7973aa2b693836bcbae6438ee651'

PROFILE_SHA = 'ea029b01ae2f02acde884573139b3e461ba96520c9cf67b367c1da3b94a139c1'

FIRST_SCORE = 8235710

