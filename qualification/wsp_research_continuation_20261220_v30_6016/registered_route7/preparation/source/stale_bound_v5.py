"""Exact scoped contract for one known owned/bound, cancelled unstarted task.
This is distinct from allocation_unknown retirement and never grants allocation.
"""
from __future__ import annotations
import copy,hashlib,json
from contextlib import contextmanager
from datetime import datetime,timezone

REQUEST='wsp-fresh32-freeze-smallshards-20261216-5177-v5'
KEY='hc-c678f478ea50e9c31700a94fbf17a1278e0cf79c'
ADAPTER='4664bd90-7add-4aa7-b0b7-2ac8396e8e27'
MANAGER_PHASE="unstarted_runtime_absent"
ROUTER_PHASE="CLEANED_UNSTARTED_RUNTIME_ABSENT"
OBS_SCHEMA="colab-owned-bound-endpoint-absence-v1"
PROOF_SCHEMA="hepta-colab-owned-bound-unstarted-absence-v1"
ROUTER_SCHEMA="hepta-compute-owned-bound-unstarted-absence-v1"
ORIGINAL_MANAGER=json.loads('{"account_email":"qiqianpkugsm@gmail.com","actual_spec":{"accelerator":"NONE","shape":"STANDARD","variant":"DEFAULT"},"baseline_kernel_ids":[],"bound_resource_contract_sha256":"64ff814dbb4f18dcb34d4e695f48bb12812110f62f8b9f683d1bd4451a1ae6ae","client_session_id":"5d79a8c5-fe48-49d8-b204-2df307a48067","created_at":"2026-12-16T16:54:34.952939+00:00","endpoint":"m-s-use1d3-3e3ludpwf3xll","intent":{"accelerator":"NONE","kind":"cpu","shape":"standard"},"jobs_ledger_initialized_before_kernel":true,"jobs_state_dir":"/home/qian-qi/.local/state/hepta-colab/jobs","kernel_id":"eec49ab9-89eb-404e-a1e3-227eb5d77465","kernel_path":"hepta_db5e1a6113f74a01b7f177589887f2eb.ipynb","kernel_submit_attempts":1,"key":"hc-c678f478ea50e9c31700a94fbf17a1278e0cf79c","notebook_hash":"bb16180e-b2a9-409a-b4f6-5d662eee9673","owned_kernel":true,"owned_runtime":true,"phase":"bound","profile_hash":"2e69c0bbcd10b59280fe4ab11e7b573d9fab319d3224a28398abe408167d3063","profile_path":"/home/qian-qi/.local/state/hepta-colab/profiles/ac1feb238e7022f47a45ba914741b10fabe37db609153ba4515168ba4b77b772.json","requested_spec":{"accelerator":"NONE","shape":"STANDARD","variant":"DEFAULT"},"resource_contract":{"limits":{"max_artifact_bytes":33554432,"max_output_bytes":8388608,"max_wall_seconds":600},"name":"legacy-600s-32m-v1","schema":"hepta-colab-resource-v1","sha256":"64ff814dbb4f18dcb34d4e695f48bb12812110f62f8b9f683d1bd4451a1ae6ae"},"runtime_submit_attempts":1,"schema":1,"selection":{"eligibility_evidence":"public_runtime_specs_eligible_true","source":"eligible_new_runtime","spec":{"accelerator":"NONE","shape":"STANDARD","variant":"DEFAULT"}},"server_session_id":"a20bc284-2470-41da-925e-fc702758aec9","session_name":"hepta-6b1e98ae6d584ce1aa54cedebd448b47","updated_at":"2026-12-16T16:54:57.976643+00:00"}\n')
ORIGINAL_ROUTER=json.loads('{"account":"qiqian","account_identity_sha256":"ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01","adapter_job_id":"4664bd90-7add-4aa7-b0b7-2ac8396e8e27","created_at":"2026-12-16T16:53:42.567768+00:00","digest":"3ed38bdcb8f3c2c04b3afae72a793cd51e15316ea48170cb95592e114c3e31db","effects":{"allocate":{"at":"2026-12-16T16:54:25.477244+00:00","status":"confirmed"},"bind":{"at":"2026-12-16T16:54:38.707006+00:00","status":"confirmed"},"cancel_unstarted":{"at":"2026-12-16T17:27:04.381684+00:00","status":"confirmed"},"close_unstarted":{"at":"2026-12-16T17:27:05.216582+00:00","error_code":"FIXED_RUNTIME_NOT_FOUND","status":"unknown"},"input_stage":{"at":"2026-12-16T16:54:59.855741+00:00","error_code":"PROVIDER_OBSERVATION_TIMEOUT","status":"unknown"},"submit_local":{"at":"2026-12-16T16:54:58.146795+00:00","status":"confirmed"}},"evaluation":{"automatic_account_rotation":false,"candidates":[{"account":"qiqian","account_identity_sha256":"ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01","active_runtime_count":0,"allocation_blockers":[],"authenticated":true,"blockers":[],"completed_at":"2026-12-16T16:53:42.552438+00:00","observed_at":"2026-12-16T16:53:27.182253+00:00","profile_binding_ready":true,"provider":"colab","ready":true,"resource":{"accelerator":"cpu","eligibility_evidence":"public_runtime_specs_eligible_true","eligible":true}}],"elapsed_seconds":15.371,"observed_at":"2026-12-16T16:53:42.552704+00:00","quota_is_allocation_guarantee":false,"schema":"hepta-compute-evaluation-v1"},"events":[{"at":"2026-12-16T16:53:42.567794+00:00","event":"planned"},{"at":"2026-12-16T16:54:16.072101+00:00","event":"execution_claimed"},{"at":"2026-12-16T16:54:25.477271+00:00","event":"effect_intent_persisted","stage":"allocate"},{"at":"2026-12-16T16:54:38.693245+00:00","event":"effect_response_received","stage":"allocate"},{"at":"2026-12-16T16:54:38.707041+00:00","event":"effect_intent_persisted","stage":"bind"},{"at":"2026-12-16T16:54:58.135739+00:00","event":"effect_response_received","stage":"bind"},{"at":"2026-12-16T16:54:58.146823+00:00","event":"effect_intent_persisted","stage":"submit_local"},{"at":"2026-12-16T16:54:59.846761+00:00","event":"effect_response_received","stage":"submit_local"},{"at":"2026-12-16T16:54:59.851535+00:00","event":"adapter_job_bound"},{"at":"2026-12-16T16:54:59.855765+00:00","event":"effect_intent_persisted","stage":"input_stage"},{"at":"2026-12-16T16:57:59.979337+00:00","error_code":"PROVIDER_OBSERVATION_TIMEOUT","event":"effect_response_unconfirmed","stage":"input_stage"},{"at":"2026-12-16T16:57:59.994005+00:00","error_code":"PROVIDER_OBSERVATION_TIMEOUT","event":"execution_needs_observation"},{"at":"2026-12-16T16:58:16.241634+00:00","event":"original_colab_input_owner_observed","ready":false},{"at":"2026-12-16T17:00:01.017057+00:00","event":"original_colab_input_owner_observed","ready":false},{"at":"2026-12-16T17:02:35.424714+00:00","event":"original_colab_input_owner_observed","ready":false},{"at":"2026-12-16T17:02:40.126696+00:00","event":"adapter_job_bound"},{"at":"2026-12-16T17:05:40.247455+00:00","error_code":"PROVIDER_OBSERVATION_TIMEOUT","event":"execution_needs_observation"},{"at":"2026-12-16T17:05:43.245021+00:00","event":"original_colab_input_owner_observed","ready":false},{"at":"2026-12-16T17:09:56.616299+00:00","event":"original_colab_input_owner_observed","ready":false},{"at":"2026-12-16T17:10:00.903524+00:00","event":"adapter_job_bound"},{"at":"2026-12-16T17:10:07.205538+00:00","error_code":"COLAB_INPUT_REMOTE_DIRECTORY_MISSING","event":"execution_needs_observation"},{"at":"2026-12-16T17:10:10.406051+00:00","event":"original_colab_input_owner_observed","ready":false},{"at":"2026-12-16T17:14:16.445720+00:00","event":"original_colab_input_owner_observed","ready":false},{"at":"2026-12-16T17:27:03.572067+00:00","event":"original_colab_input_owner_observed","ready":false},{"at":"2026-12-16T17:27:04.377435+00:00","event":"original_local_submit_key_observed"},{"at":"2026-12-16T17:27:04.381695+00:00","event":"effect_intent_persisted","stage":"cancel_unstarted"},{"at":"2026-12-16T17:27:05.203054+00:00","event":"effect_response_received","stage":"cancel_unstarted"},{"at":"2026-12-16T17:27:05.213410+00:00","event":"local_unstarted_cancellation_confirmed"},{"at":"2026-12-16T17:27:05.216596+00:00","event":"effect_intent_persisted","stage":"close_unstarted"},{"at":"2026-12-16T17:27:11.235809+00:00","error_code":"FIXED_RUNTIME_NOT_FOUND","event":"effect_response_unconfirmed","stage":"close_unstarted"}],"execution_configuration":{"network":"provider_default","visibility":"authenticated_account_runtime"},"execution_source":{"manifest_sha256":"3b720ddf3ce1936db1273254e51bf01f7f5ae381449c69abb6d433c5013c618e","original_sha256":"9cbd415dcb1b1cdd3a7d060d6266f33c6869480d97e99419557c1749449ed96b","path":"/home/qian-qi/.local/state/hepta-compute/jobs/c678f478ea50e9c31700a94fbf17a1278e0cf79ca542684a7b659027a7630742/execution-colab-inputs.py","protocol":"colab-private-input-envelope-v1","sha256":"3aefcf8a465afc8feb2e56c004515ad31582d1c0548331627b495261d99b2a01"},"intent":{"accelerator":"cpu","artifacts":["FRESH_FREEZE_ORIGINALS.zip","FRESH_FREEZE_RECEIPT.json","hepta-input-attestation.json"],"colab_job_release":"wsp-private-inputs-folded-20261215-5177-v2","kaggle_internet":false,"kaggle_private":true,"private_input_files":[{"bytes":131072,"name":"FREEZE_INPUTS.part00","sha256":"684eb617010f1b719beb4885ca91ccb108e1c8552612146b76af5f17b8738b1f"},{"bytes":131072,"name":"FREEZE_INPUTS.part01","sha256":"6732d697fc5937216535273b7ec7dde731008c587bcdf9d9b85cc205967d6ab6"},{"bytes":131072,"name":"FREEZE_INPUTS.part02","sha256":"e9ed2f3632da79e354930b867b631ad01cae866accc8e1a6a73b1fd34a2304ba"},{"bytes":131072,"name":"FREEZE_INPUTS.part03","sha256":"36ae5c50cd5ce1b4b6e4ff457ad4f8feec2771594a0afe43be6de714dbb6bf46"},{"bytes":131072,"name":"FREEZE_INPUTS.part04","sha256":"c66ca1752120207158ab18491dda598dafaf07d14a0dbbb71531d88b48af51be"},{"bytes":131072,"name":"FREEZE_INPUTS.part05","sha256":"2e03ddcbb7d5dc486f210208e1fdaf77807cd6f290ec9f8a1a4b2a092c200623"},{"bytes":131072,"name":"FREEZE_INPUTS.part06","sha256":"ed246c41b3e91610bed71d6f7a74a3a1ab25cfffb1980c4b2483373fbae5ac08"},{"bytes":131072,"name":"FREEZE_INPUTS.part07","sha256":"4f0bfe67fab331bbb263504eea5843cda1c0573bcc8ad920cf8be1b5a50904a6"},{"bytes":131072,"name":"FREEZE_INPUTS.part08","sha256":"677db15db87644e79ceb79f55bda1552c8cde971f6a06f952b936ee8b1696491"},{"bytes":131072,"name":"FREEZE_INPUTS.part09","sha256":"079592e35b0b5a9beecade9013b87cf668ebe115a354ca76b82c788f4d620889"},{"bytes":131072,"name":"FREEZE_INPUTS.part10","sha256":"825715db1b4b0d06f32e91644f9e0ce1de7a575d254abf38441c069c928f3846"},{"bytes":131072,"name":"FREEZE_INPUTS.part11","sha256":"a39069860191d897ee41b54cd8c21638bd06e9bcca1bee54abbfc799360bc06d"},{"bytes":131072,"name":"FREEZE_INPUTS.part12","sha256":"482311f1dca1ce5b87a305f50dff810c4aba74c6cda5f8c3b25c905dbe61aef3"},{"bytes":131072,"name":"FREEZE_INPUTS.part13","sha256":"29b4a3669d09736619fca7d1856d9c30ad7fdbd290747b2da5c28f9e5c347976"},{"bytes":131072,"name":"FREEZE_INPUTS.part14","sha256":"4df9ddba7c0c66e08ed387b5baac658b8a6f27bca6b56f4f2535d2c8b6ccc677"},{"bytes":131072,"name":"FREEZE_INPUTS.part15","sha256":"0658f375500416a293d08c978920fbab6c9f7bce9049f835d72aeacbfe543625"},{"bytes":131072,"name":"FREEZE_INPUTS.part16","sha256":"72e78aa0b1b42b594fc2e23827374cf91e7b10813880f0202748f88d144e2661"},{"bytes":131072,"name":"FREEZE_INPUTS.part17","sha256":"5b690ad5c5b5d25ac6826be47d102a67d79426989d74d549d2fbe2c851b2252e"},{"bytes":131072,"name":"FREEZE_INPUTS.part18","sha256":"287c771ae719caec7920f1acb61ee45441987a65765a013c096ad42761a595ac"},{"bytes":131072,"name":"FREEZE_INPUTS.part19","sha256":"4e65f6f2e970f55354a01c52274aa711c1a456abc9443b9d95991b4395f0bdaa"},{"bytes":131072,"name":"FREEZE_INPUTS.part20","sha256":"1951c1d59bb5e5b22b3230e028c79f7a1cbf311bff831cd6c626e205accdb3d6"},{"bytes":131072,"name":"FREEZE_INPUTS.part21","sha256":"fa4a3e10d6dd071adc95281c5fcb071db625d7f39f96412c3e75fe787bd24ba7"},{"bytes":131072,"name":"FREEZE_INPUTS.part22","sha256":"cceba5cf631b718d441f2e517514125a9eaad77c56aef8e926f71afb4b6c8776"},{"bytes":131072,"name":"FREEZE_INPUTS.part23","sha256":"a2c3298091ba0559ce7b10bb1e0c90f6f8055477c84d79c7c122903ebbca4539"},{"bytes":131072,"name":"FREEZE_INPUTS.part24","sha256":"3889f621338b0e6f072ae446d2c0f30cfa4cc3001bebd2ae08fd11bded32364e"},{"bytes":131072,"name":"FREEZE_INPUTS.part25","sha256":"adce7adca1385e6dad06e7b9ef69cc1bd59c3548819336a71aa3ecb3570f727c"},{"bytes":131072,"name":"FREEZE_INPUTS.part26","sha256":"cd342d6dcc18bd93cf3f75fe15c83cafca31eb74a1f0a16e156be5413ad99522"},{"bytes":75776,"name":"FREEZE_INPUTS.part27","sha256":"ac9b5e79f5b56df1bd6dd370178b5b877ccddbd8f627eb731e541ddabb147271"}],"private_input_manifest_sha256":"3b720ddf3ce1936db1273254e51bf01f7f5ae381449c69abb6d433c5013c618e","private_input_total_bytes":3614720,"requested_account":"qiqian","requested_provider":"colab","source_sha256":"9cbd415dcb1b1cdd3a7d060d6266f33c6869480d97e99419557c1749449ed96b","timeout":600},"last_error":"COLAB_INPUT_REMOTE_DIRECTORY_MISSING","lease_until":0,"private_input_manifest":"/home/qian-qi/.local/state/hepta-compute/jobs/c678f478ea50e9c31700a94fbf17a1278e0cf79ca542684a7b659027a7630742/private-input-manifest.json","provider":"colab","provider_request_id":"hc-c678f478ea50e9c31700a94fbf17a1278e0cf79c","provision_key":"hc-c678f478ea50e9c31700a94fbf17a1278e0cf79c","receipts":{"allocate":{"actual_spec":{"accelerator":"NONE","shape":"STANDARD","variant":"DEFAULT"},"endpoint":"m-s-use1d3-3e3ludpwf3xll","kernel_submit_attempts":0,"key":"hc-c678f478ea50e9c31700a94fbf17a1278e0cf79c","owned_kernel":false,"owned_runtime":true,"phase":"runtime_ready","runtime_submit_attempts":1,"updated_at":"2026-12-16T16:54:38.552667+00:00"},"bind":{"actual_spec":{"accelerator":"NONE","shape":"STANDARD","variant":"DEFAULT"},"endpoint":"m-s-use1d3-3e3ludpwf3xll","kernel_id":"eec49ab9-89eb-404e-a1e3-227eb5d77465","kernel_submit_attempts":1,"key":"hc-c678f478ea50e9c31700a94fbf17a1278e0cf79c","owned_kernel":true,"owned_runtime":true,"phase":"bound","profile_hash":"2e69c0bbcd10b59280fe4ab11e7b573d9fab319d3224a28398abe408167d3063","runtime_submit_attempts":1,"updated_at":"2026-12-16T16:54:57.976643+00:00"},"cancel_unstarted":{"cloud_execution_stopped":false,"code_sha256":"3aefcf8a465afc8feb2e56c004515ad31582d1c0548331627b495261d99b2a01","endpoint":"m-s-use1d3-3e3ludpwf3xll","error_code":null,"job_id":"4664bd90-7add-4aa7-b0b7-2ac8396e8e27","kernel_id":"eec49ab9-89eb-404e-a1e3-227eb5d77465","local_only_cancel":true,"payload_sha256":"a205a4da63b3b56ce7789a87151d1908b2589ffdf4e023f5497279821bd92a3a","session_id":"5d79a8c5-fe48-49d8-b204-2df307a48067","state":"cancelled","submit_attempts":0,"updated_at":1797442025.147706},"input_stage":{"atomic_conditional_PUT_claimed":false,"context":{"account_identity_sha256":"ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01","code_sha256":"3aefcf8a465afc8feb2e56c004515ad31582d1c0548331627b495261d99b2a01","endpoint":"m-s-use1d3-3e3ludpwf3xll","job_id":"4664bd90-7add-4aa7-b0b7-2ac8396e8e27","kernel_id":"eec49ab9-89eb-404e-a1e3-227eb5d77465","manifest_sha256":"3b720ddf3ce1936db1273254e51bf01f7f5ae381449c69abb6d433c5013c618e","payload_sha256":"a205a4da63b3b56ce7789a87151d1908b2589ffdf4e023f5497279821bd92a3a","profile_hash":"2e69c0bbcd10b59280fe4ab11e7b573d9fab319d3224a28398abe408167d3063","provider_request_id":"hc-c678f478ea50e9c31700a94fbf17a1278e0cf79c","provision_key":"hc-c678f478ea50e9c31700a94fbf17a1278e0cf79c","router_account_lock":{"device":66306,"inode":30980802,"path":"/home/qian-qi/.local/state/hepta-compute/locks/account-65deb115f9d05a96b1a86532407fa8094244a4ec296a63b75f50d75cc899acb5.lock"},"schema":"hepta-colab-private-input-context-v1","session_id":"5d79a8c5-fe48-49d8-b204-2df307a48067","task_id":"wsp-fresh32-freeze-smallshards-20261216-5177-v5","task_intent_sha256":"3ed38bdcb8f3c2c04b3afae72a793cd51e15316ea48170cb95592e114c3e31db"},"effects":{"FREEZE_INPUTS.part00":{"observation":{"bytes":131072,"sha256":"684eb617010f1b719beb4885ca91ccb108e1c8552612146b76af5f17b8738b1f"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part01":{"observation":{"bytes":131072,"sha256":"6732d697fc5937216535273b7ec7dde731008c587bcdf9d9b85cc205967d6ab6"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part02":{"observation":{"bytes":131072,"sha256":"e9ed2f3632da79e354930b867b631ad01cae866accc8e1a6a73b1fd34a2304ba"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part03":{"observation":{"bytes":131072,"sha256":"36ae5c50cd5ce1b4b6e4ff457ad4f8feec2771594a0afe43be6de714dbb6bf46"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part04":{"observation":{"bytes":131072,"sha256":"c66ca1752120207158ab18491dda598dafaf07d14a0dbbb71531d88b48af51be"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part05":{"observation":{"bytes":131072,"sha256":"2e03ddcbb7d5dc486f210208e1fdaf77807cd6f290ec9f8a1a4b2a092c200623"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part06":{"observation":{"bytes":131072,"sha256":"ed246c41b3e91610bed71d6f7a74a3a1ab25cfffb1980c4b2483373fbae5ac08"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part07":{"observation":{"bytes":131072,"sha256":"4f0bfe67fab331bbb263504eea5843cda1c0573bcc8ad920cf8be1b5a50904a6"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part08":{"observation":{"bytes":131072,"sha256":"677db15db87644e79ceb79f55bda1552c8cde971f6a06f952b936ee8b1696491"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part09":{"observation":{"bytes":131072,"sha256":"079592e35b0b5a9beecade9013b87cf668ebe115a354ca76b82c788f4d620889"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part10":{"observation":{"bytes":131072,"sha256":"825715db1b4b0d06f32e91644f9e0ce1de7a575d254abf38441c069c928f3846"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part11":{"observation":{"bytes":131072,"sha256":"a39069860191d897ee41b54cd8c21638bd06e9bcca1bee54abbfc799360bc06d"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part12":{"error_code":"INPUT_READBACK_UNCLASSIFIED","error_type":"ReadTimeout","observation":{"bytes":131072,"sha256":"482311f1dca1ce5b87a305f50dff810c4aba74c6cda5f8c3b25c905dbe61aef3"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part13":{"observation":{"bytes":131072,"sha256":"29b4a3669d09736619fca7d1856d9c30ad7fdbd290747b2da5c28f9e5c347976"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part14":{"observation":{"bytes":131072,"sha256":"4df9ddba7c0c66e08ed387b5baac658b8a6f27bca6b56f4f2535d2c8b6ccc677"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part15":{"observation":{"bytes":131072,"sha256":"0658f375500416a293d08c978920fbab6c9f7bce9049f835d72aeacbfe543625"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part16":{"observation":{"bytes":131072,"sha256":"72e78aa0b1b42b594fc2e23827374cf91e7b10813880f0202748f88d144e2661"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part17":{"observation":{"bytes":131072,"sha256":"5b690ad5c5b5d25ac6826be47d102a67d79426989d74d549d2fbe2c851b2252e"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part18":{"observation":{"bytes":131072,"sha256":"287c771ae719caec7920f1acb61ee45441987a65765a013c096ad42761a595ac"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part19":{"observation":{"bytes":131072,"sha256":"4e65f6f2e970f55354a01c52274aa711c1a456abc9443b9d95991b4395f0bdaa"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part20":{"observation":{"bytes":131072,"sha256":"1951c1d59bb5e5b22b3230e028c79f7a1cbf311bff831cd6c626e205accdb3d6"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part21":{"observation":{"bytes":131072,"sha256":"fa4a3e10d6dd071adc95281c5fcb071db625d7f39f96412c3e75fe787bd24ba7"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part22":{"observation":{"bytes":131072,"sha256":"cceba5cf631b718d441f2e517514125a9eaad77c56aef8e926f71afb4b6c8776"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part23":{"observation":{"bytes":131072,"sha256":"a2c3298091ba0559ce7b10bb1e0c90f6f8055477c84d79c7c122903ebbca4539"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part24":{"observation":{"bytes":131072,"sha256":"3889f621338b0e6f072ae446d2c0f30cfa4cc3001bebd2ae08fd11bded32364e"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part25":{"observation":{"bytes":131072,"sha256":"adce7adca1385e6dad06e7b9ef69cc1bd59c3548819336a71aa3ecb3570f727c"},"status":"confirmed","write_attempts":1},"FREEZE_INPUTS.part26":{"observation":{"bytes":131072,"sha256":"cd342d6dcc18bd93cf3f75fe15c83cafca31eb74a1f0a16e156be5413ad99522"},"status":"confirmed","write_attempts":1},"OWNER.json":{"observation":{"bytes":4533,"sha256":"77832c1668a8e33f9645fbc41b2a8c279f4b0ffcaeaec449067079613aaefcba"},"status":"confirmed","write_attempts":1},"__directory__":{"observation":{"type":"directory"},"status":"confirmed","write_attempts":1}},"files":[{"bytes":131072,"name":"FREEZE_INPUTS.part00","sha256":"684eb617010f1b719beb4885ca91ccb108e1c8552612146b76af5f17b8738b1f"},{"bytes":131072,"name":"FREEZE_INPUTS.part01","sha256":"6732d697fc5937216535273b7ec7dde731008c587bcdf9d9b85cc205967d6ab6"},{"bytes":131072,"name":"FREEZE_INPUTS.part02","sha256":"e9ed2f3632da79e354930b867b631ad01cae866accc8e1a6a73b1fd34a2304ba"},{"bytes":131072,"name":"FREEZE_INPUTS.part03","sha256":"36ae5c50cd5ce1b4b6e4ff457ad4f8feec2771594a0afe43be6de714dbb6bf46"},{"bytes":131072,"name":"FREEZE_INPUTS.part04","sha256":"c66ca1752120207158ab18491dda598dafaf07d14a0dbbb71531d88b48af51be"},{"bytes":131072,"name":"FREEZE_INPUTS.part05","sha256":"2e03ddcbb7d5dc486f210208e1fdaf77807cd6f290ec9f8a1a4b2a092c200623"},{"bytes":131072,"name":"FREEZE_INPUTS.part06","sha256":"ed246c41b3e91610bed71d6f7a74a3a1ab25cfffb1980c4b2483373fbae5ac08"},{"bytes":131072,"name":"FREEZE_INPUTS.part07","sha256":"4f0bfe67fab331bbb263504eea5843cda1c0573bcc8ad920cf8be1b5a50904a6"},{"bytes":131072,"name":"FREEZE_INPUTS.part08","sha256":"677db15db87644e79ceb79f55bda1552c8cde971f6a06f952b936ee8b1696491"},{"bytes":131072,"name":"FREEZE_INPUTS.part09","sha256":"079592e35b0b5a9beecade9013b87cf668ebe115a354ca76b82c788f4d620889"},{"bytes":131072,"name":"FREEZE_INPUTS.part10","sha256":"825715db1b4b0d06f32e91644f9e0ce1de7a575d254abf38441c069c928f3846"},{"bytes":131072,"name":"FREEZE_INPUTS.part11","sha256":"a39069860191d897ee41b54cd8c21638bd06e9bcca1bee54abbfc799360bc06d"},{"bytes":131072,"name":"FREEZE_INPUTS.part12","sha256":"482311f1dca1ce5b87a305f50dff810c4aba74c6cda5f8c3b25c905dbe61aef3"},{"bytes":131072,"name":"FREEZE_INPUTS.part13","sha256":"29b4a3669d09736619fca7d1856d9c30ad7fdbd290747b2da5c28f9e5c347976"},{"bytes":131072,"name":"FREEZE_INPUTS.part14","sha256":"4df9ddba7c0c66e08ed387b5baac658b8a6f27bca6b56f4f2535d2c8b6ccc677"},{"bytes":131072,"name":"FREEZE_INPUTS.part15","sha256":"0658f375500416a293d08c978920fbab6c9f7bce9049f835d72aeacbfe543625"},{"bytes":131072,"name":"FREEZE_INPUTS.part16","sha256":"72e78aa0b1b42b594fc2e23827374cf91e7b10813880f0202748f88d144e2661"},{"bytes":131072,"name":"FREEZE_INPUTS.part17","sha256":"5b690ad5c5b5d25ac6826be47d102a67d79426989d74d549d2fbe2c851b2252e"},{"bytes":131072,"name":"FREEZE_INPUTS.part18","sha256":"287c771ae719caec7920f1acb61ee45441987a65765a013c096ad42761a595ac"},{"bytes":131072,"name":"FREEZE_INPUTS.part19","sha256":"4e65f6f2e970f55354a01c52274aa711c1a456abc9443b9d95991b4395f0bdaa"},{"bytes":131072,"name":"FREEZE_INPUTS.part20","sha256":"1951c1d59bb5e5b22b3230e028c79f7a1cbf311bff831cd6c626e205accdb3d6"},{"bytes":131072,"name":"FREEZE_INPUTS.part21","sha256":"fa4a3e10d6dd071adc95281c5fcb071db625d7f39f96412c3e75fe787bd24ba7"},{"bytes":131072,"name":"FREEZE_INPUTS.part22","sha256":"cceba5cf631b718d441f2e517514125a9eaad77c56aef8e926f71afb4b6c8776"},{"bytes":131072,"name":"FREEZE_INPUTS.part23","sha256":"a2c3298091ba0559ce7b10bb1e0c90f6f8055477c84d79c7c122903ebbca4539"},{"bytes":131072,"name":"FREEZE_INPUTS.part24","sha256":"3889f621338b0e6f072ae446d2c0f30cfa4cc3001bebd2ae08fd11bded32364e"},{"bytes":131072,"name":"FREEZE_INPUTS.part25","sha256":"adce7adca1385e6dad06e7b9ef69cc1bd59c3548819336a71aa3ecb3570f727c"},{"bytes":131072,"name":"FREEZE_INPUTS.part26","sha256":"cd342d6dcc18bd93cf3f75fe15c83cafca31eb74a1f0a16e156be5413ad99522"},{"bytes":75776,"name":"FREEZE_INPUTS.part27","sha256":"ac9b5e79f5b56df1bd6dd370178b5b877ccddbd8f627eb731e541ddabb147271"}],"manifest_sha256":"3b720ddf3ce1936db1273254e51bf01f7f5ae381449c69abb6d433c5013c618e","namespace_precondition":"exclusive task runtime; no external writer","no_kernel_execution":true,"no_remote_delete":true,"remote_effect_unknown":false,"remote_root":"/content/hepta_inputs_be601d2bbcc65c1265cde943ddf76686a7c188f4","schema":"hepta-colab-private-input-receipt-v1","status":"WRITE_PENDING","total_bytes":3614720},"submit_local":{"cloud_execution_stopped":false,"code_sha256":"3aefcf8a465afc8feb2e56c004515ad31582d1c0548331627b495261d99b2a01","endpoint":"m-s-use1d3-3e3ludpwf3xll","error_code":null,"job_id":"4664bd90-7add-4aa7-b0b7-2ac8396e8e27","kernel_id":"eec49ab9-89eb-404e-a1e3-227eb5d77465","local_only_cancel":false,"payload_sha256":"a205a4da63b3b56ce7789a87151d1908b2589ffdf4e023f5497279821bd92a3a","session_id":"5d79a8c5-fe48-49d8-b204-2df307a48067","state":"queued","submit_attempts":0,"updated_at":1797440099.7836103}},"request_id":"wsp-fresh32-freeze-smallshards-20261216-5177-v5","router_version":"0.1.6-live-capacity+private-inputs-review-v2+exact-mount-layout-v1+colab-private-bytes-research-v1","schema":"hepta-compute-job-v1","source":"/home/qian-qi/.local/state/hepta-compute/jobs/c678f478ea50e9c31700a94fbf17a1278e0cf79ca542684a7b659027a7630742/source.py","state":"RECONCILIATION_REQUIRED","submit_lookup":{"absence_verified":false,"found":true,"idempotency_key":"hc-c678f478ea50e9c31700a94fbf17a1278e0cf79c","job":{"cloud_execution_stopped":false,"code_sha256":"3aefcf8a465afc8feb2e56c004515ad31582d1c0548331627b495261d99b2a01","endpoint":"m-s-use1d3-3e3ludpwf3xll","error_code":null,"job_id":"4664bd90-7add-4aa7-b0b7-2ac8396e8e27","kernel_id":"eec49ab9-89eb-404e-a1e3-227eb5d77465","local_only_cancel":false,"payload_sha256":"a205a4da63b3b56ce7789a87151d1908b2589ffdf4e023f5497279821bd92a3a","session_id":"5d79a8c5-fe48-49d8-b204-2df307a48067","state":"queued","submit_attempts":0,"updated_at":1797440099.7836103},"ledger_present":true,"profile_hash":"2e69c0bbcd10b59280fe4ab11e7b573d9fab319d3224a28398abe408167d3063","request":{"artifacts":["FRESH_FREEZE_ORIGINALS.zip","FRESH_FREEZE_RECEIPT.json","hepta-input-attestation.json"],"code_sha256":"3aefcf8a465afc8feb2e56c004515ad31582d1c0548331627b495261d99b2a01","runner_matches_current":true,"runner_sha256":"ede149403090f253db3217f34c0c694ebeb36f2e1f204b90a313adffdccd1ac3","wall_seconds":600}},"updated_at":"2026-12-16T17:27:11.235787+00:00"}')
ORIGINAL_MANAGER_RAW={'bytes': 1789, 'sha256': 'edb2939d7ea8c4c5d1d9187672cea871a19c799b0a9f6a3598a48b12c31e1a65'}
ORIGINAL_ROUTER_RAW={'bytes': 22860, 'sha256': '95f0595882fbf0ba1cc669ddd8ea7fe27d4c281d946461ec634bcb416882ddf7'}
assert KEY == "hc-" + hashlib.sha256(REQUEST.encode()).hexdigest()[:40] and len(KEY) == 43
assert ORIGINAL_MANAGER["key"] == ORIGINAL_ROUTER["provision_key"] == ORIGINAL_ROUTER["provider_request_id"] == KEY
assert ORIGINAL_ROUTER["adapter_job_id"] == ADAPTER
OBS_KEYS={"schema","scope","scope_sha256","read_started_at","observed_at","response_type",
 "notebook_identity_verified","variant_accelerator_identity_verified","request_spec_bound",
 "shape_echo_available","account_identity_verified","provider_read_count","original_endpoint_count",
 "assignment_list_count","consumption_assignment_count","assignment_endpoint_ids_unique",
 "global_account_idle_claimed","new_allocation_authority","foreign_resources_mutated"}
LEDGER_COLUMNS=("job_id","idempotency_key","profile_hash","payload_sha256","code_sha256",
 "endpoint","kernel_id","session_id","state","submit_attempts","dispatched_at",
 "worker_pid","worker_start_ticks","receipt_json","manifest_json")
PROOF_KEYS={"schema","original_record","original_record_identity","original_phase",
 "historical_runtime_allocation","cleanup_reason","never_dispatched",
 "current_original_runtime_absence_verified","release_performed_by_this_task","provider_mutations",
 "original_request_must_not_be_replayed","atomic_provider_snapshot",
 "future_runtime_absence_impossibility_proven","ledger","observations","checked_at",
 "scope_sha256","age_gate_role","global_account_idle_claimed","new_allocation_authority"}
class ContractError(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
def need(ok,code):
 if not ok:raise ContractError(code)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def stamp(x):
 need(type(x) is str,"STALE_BOUND_TIME_INVALID")
 try:r=datetime.fromisoformat(x.replace("Z","+00:00"))
 except (ValueError,TypeError):raise ContractError("STALE_BOUND_TIME_INVALID") from None
 need(r.tzinfo is not None and r.utcoffset() is not None,"STALE_BOUND_TIME_INVALID")
 return r.astimezone(timezone.utc)
def original_manager(r):
 need(type(r) is dict and canonical(r)==canonical(ORIGINAL_MANAGER),"STALE_BOUND_ORIGINAL_MANAGER_CHANGED")
def original_router(r):
 need(type(r) is dict and canonical(r)==canonical(ORIGINAL_ROUTER),"STALE_BOUND_ORIGINAL_ROUTER_CHANGED")
def scope():
 r=ORIGINAL_MANAGER
 return {"request_id":REQUEST,"key":KEY,"notebook_hash":r["notebook_hash"],
  "requested_spec":copy.deepcopy(r["requested_spec"]),"endpoint":r["endpoint"],"kernel_id":r["kernel_id"],
  "profile_hash":r["profile_hash"],"client_session_id":r["client_session_id"],"adapter_job_id":ADAPTER,
  "account_identity_sha256":hashlib.sha256(("colab:"+r["account_email"].strip().casefold()).encode()).hexdigest(),
  "resource_contract_sha256":r["resource_contract"]["sha256"]}
def observation(o,checked,maximum_age=60):
 s=scope()
 need(type(o) is dict and set(o)==OBS_KEYS and o["schema"]==OBS_SCHEMA
  and canonical(o["scope"])==canonical(s) and o["scope_sha256"]==digest(s)
  and o["response_type"]=="GetAssignmentResponse","STALE_BOUND_TYPED_SCOPE_INVALID")
 need(all(o[k] is True for k in ("notebook_identity_verified","variant_accelerator_identity_verified",
  "request_spec_bound","account_identity_verified","assignment_endpoint_ids_unique"))
  and all(o[k] is False for k in ("shape_echo_available","global_account_idle_claimed",
   "new_allocation_authority","foreign_resources_mutated")),"STALE_BOUND_TYPED_IDENTITY_INVALID")
 need(type(o["provider_read_count"]) is int and o["provider_read_count"]==3
  and type(o["original_endpoint_count"]) is int and o["original_endpoint_count"]==0
  and type(o["assignment_list_count"]) is int and 0<=o["assignment_list_count"]<=64
  and type(o["consumption_assignment_count"]) is int and 0<=o["consumption_assignment_count"]<=100000,
  "STALE_BOUND_ENDPOINT_NOT_CONFIRMED_ABSENT")
 # Global counts are observations only. They are deliberately not an idle/capacity gate.
 start,end=stamp(o["read_started_at"]),stamp(o["observed_at"])
 need(0<=(end-start).total_seconds()<=60 and 0<=(stamp(checked)-end).total_seconds()<=maximum_age,
  "STALE_BOUND_OBSERVATION_TIME_INVALID")
 return start,end

def ledger_evidence(db,observed_at):
 rows=db.execute("SELECT "+",".join(LEDGER_COLUMNS)+" FROM jobs WHERE endpoint=? ORDER BY job_id",
  (ORIGINAL_MANAGER["endpoint"],)).fetchmany(65)
 need(len(rows)<=64,"STALE_BOUND_LEDGER_ROW_CAP")
 events=db.execute("SELECT e.event FROM events e JOIN jobs j ON e.job_id=j.job_id "
  "WHERE j.endpoint=? AND e.event IN ('dispatch_claimed','cloud_observed') LIMIT 2",
  (ORIGINAL_MANAGER["endpoint"],)).fetchall()
 result={"schema":"hepta-fixed-endpoint-unstarted-ledger-v1","jobs_state_dir":ORIGINAL_MANAGER["jobs_state_dir"],
  "scope":"all_account_ledger_jobs_on_original_endpoint","endpoint":ORIGINAL_MANAGER["endpoint"],
  "rows":[{k:r[k] for k in LEDGER_COLUMNS} for r in rows],"dispatch_events":[r[0] for r in events],
  "observed_at":observed_at}
 validate_ledger(result);return result
def validate_ledger(x):
 need(type(x) is dict and set(x)=={"schema","jobs_state_dir","scope","endpoint","rows","dispatch_events","observed_at"}
  and x["schema"]=="hepta-fixed-endpoint-unstarted-ledger-v1"
  and x["jobs_state_dir"]==ORIGINAL_MANAGER["jobs_state_dir"]
  and x["scope"]=="all_account_ledger_jobs_on_original_endpoint"
  and x["endpoint"]==ORIGINAL_MANAGER["endpoint"]
  and type(x["rows"]) is list and 1<=len(x["rows"])<=64 and x["dispatch_events"]==[],
  "STALE_BOUND_LEDGER_INVALID")
 need(stamp(x["observed_at"])>=max(stamp(ORIGINAL_MANAGER["updated_at"]),stamp(ORIGINAL_ROUTER["updated_at"])),
  "STALE_BOUND_LEDGER_PREDATES_ORIGINAL_HISTORY")
 seen=set();own=[]
 for r in x["rows"]:
  need(type(r) is dict and set(r)==set(LEDGER_COLUMNS),"STALE_BOUND_LEDGER_SCHEMA")
  need(type(r["job_id"]) is str and r["job_id"] not in seen,"STALE_BOUND_LEDGER_DUPLICATE")
  seen.add(r["job_id"])
  need(r["endpoint"]==ORIGINAL_MANAGER["endpoint"] and r["state"]=="cancelled"
   and type(r["submit_attempts"]) is int and r["submit_attempts"]==0
   and all(r[k] is None for k in ("dispatched_at","worker_pid","worker_start_ticks","receipt_json","manifest_json")),
   "STALE_BOUND_JOB_MAY_HAVE_DISPATCHED")
  if r["job_id"]==ADAPTER:own.append(r)
 need(len(own)==1,"STALE_BOUND_ORIGINAL_ADAPTER_MISSING")
 r=own[0];c=ORIGINAL_ROUTER["receipts"]["cancel_unstarted"]
 need(r["idempotency_key"]==KEY and r["profile_hash"]==ORIGINAL_MANAGER["profile_hash"]
  and r["kernel_id"]==ORIGINAL_MANAGER["kernel_id"] and r["session_id"]==ORIGINAL_MANAGER["client_session_id"]
  and r["code_sha256"]==c["code_sha256"] and r["payload_sha256"]==c["payload_sha256"],
  "STALE_BOUND_ORIGINAL_ADAPTER_CHANGED")
def manager_transition(original,ledger,observations,checked_at):
 original_manager(original);validate_ledger(ledger)
 need(type(observations) is list and len(observations)==2,"STALE_BOUND_TWO_INTERNAL_OBSERVATIONS_REQUIRED")
 one=observation(observations[0],checked_at);two=observation(observations[1],checked_at)
 need(2<=(two[0]-one[1]).total_seconds()<=60,"STALE_BOUND_OBSERVATION_ORDER")
 need(stamp(ledger["observed_at"])<=one[0] and
  0<=(stamp(checked_at)-stamp(ledger["observed_at"])).total_seconds()<=120,"STALE_BOUND_LEDGER_TIME")
 proof={"schema":PROOF_SCHEMA,"original_record":copy.deepcopy(original),"original_record_identity":ORIGINAL_MANAGER_RAW,
  "original_phase":"bound","historical_runtime_allocation":"confirmed_owned_and_bound",
  "cleanup_reason":"unstarted_compute","never_dispatched":True,"current_original_runtime_absence_verified":True,
  "release_performed_by_this_task":False,"provider_mutations":0,"original_request_must_not_be_replayed":True,
  "atomic_provider_snapshot":False,"future_runtime_absence_impossibility_proven":False,
  "ledger":copy.deepcopy(ledger),"observations":copy.deepcopy(observations),"checked_at":checked_at,
  "scope_sha256":digest(scope()),"age_gate_role":"stability_only",
  "global_account_idle_claimed":False,"new_allocation_authority":False}
 out=copy.deepcopy(original);out.update(phase=MANAGER_PHASE,updated_at=checked_at,
  cleanup_reason="unstarted_compute",never_dispatched=True,unstarted_absence_reconciliation=proof)
 validate_manager_terminal(out);return out
def validate_manager_terminal(r):
 need(type(r) is dict and r.get("phase")==MANAGER_PHASE,"STALE_BOUND_TERMINAL_REQUIRED")
 p=r.get("unstarted_absence_reconciliation")
 need(type(p) is dict and set(p)==PROOF_KEYS and p["schema"]==PROOF_SCHEMA
  and p["original_record_identity"]==ORIGINAL_MANAGER_RAW,"STALE_BOUND_PROOF_SCHEMA")
 original_manager(p["original_record"]);validate_ledger(p["ledger"])
 need(p["original_phase"]=="bound" and p["historical_runtime_allocation"]=="confirmed_owned_and_bound"
  and p["cleanup_reason"]=="unstarted_compute" and p["never_dispatched"] is True
  and p["current_original_runtime_absence_verified"] is True and p["release_performed_by_this_task"] is False
  and type(p["provider_mutations"]) is int and p["provider_mutations"]==0
  and p["original_request_must_not_be_replayed"] is True and p["atomic_provider_snapshot"] is False
  and p["future_runtime_absence_impossibility_proven"] is False and p["age_gate_role"]=="stability_only"
  and p["global_account_idle_claimed"] is False and p["new_allocation_authority"] is False
  and p["scope_sha256"]==digest(scope()),"STALE_BOUND_PROOF_SEMANTICS")
 need(type(p["observations"]) is list and len(p["observations"])==2,"STALE_BOUND_TWO_INTERNAL_OBSERVATIONS_REQUIRED")
 a=observation(p["observations"][0],p["checked_at"]);b=observation(p["observations"][1],p["checked_at"])
 need(2<=(b[0]-a[1]).total_seconds()<=60 and stamp(p["ledger"]["observed_at"])<=a[0]
  and 0<=(stamp(p["checked_at"])-stamp(p["ledger"]["observed_at"])).total_seconds()<=120,
  "STALE_BOUND_PROOF_TIME")
 want=copy.deepcopy(ORIGINAL_MANAGER);want.update(phase=MANAGER_PHASE,updated_at=r["updated_at"],
  cleanup_reason="unstarted_compute",never_dispatched=True,unstarted_absence_reconciliation=p)
 need(canonical(want)==canonical(r) and stamp(r["updated_at"])>=stamp(p["checked_at"]),
  "STALE_BOUND_HISTORY_CHANGED")
 return p
def observe_and_prepare(original,ledger,backend,clock,sleeper):
 original_manager(original);validate_ledger(ledger);obs=[]
 for index in range(2):
  if index:sleeper(2.01)
  v=backend.confirm_bound_endpoint_absence(original)
  observation(v,clock());obs.append(v)
 return manager_transition(original,ledger,obs,clock())

def outcome():
 return {"provider_terminal_state":"owned_runtime_currently_absent_unstarted",
  "compute_succeeded":False,"resource_released":False,"resource_currently_absent":True,
  "release_performed_by_this_task":False,"never_dispatched":True,
  "historical_runtime_allocation":"confirmed_owned_and_bound",
  "original_request_must_not_be_replayed":True,"future_runtime_absence_impossibility_proven":False,
  "global_account_idle_claimed":False,"new_allocation_authority":False}
def router_transition(original,manager,at):
 original_router(original);validate_manager_terminal(manager);stamp(at)
 need(stamp(at)>=stamp(manager["unstarted_absence_reconciliation"]["checked_at"]),"STALE_BOUND_ROUTER_TIME")
 out=copy.deepcopy(original);out.update(state=ROUTER_PHASE,lease_until=0,updated_at=at)
 out["unstarted_absence_cleanup"]={"schema":ROUTER_SCHEMA,"original_router_identity":ORIGINAL_ROUTER_RAW,
  "manager_record":copy.deepcopy(manager),"confirmed_at":at,"provider_mutations":0,
  "original_request_must_not_be_replayed":True}
 out["outcome"]=outcome()
 out["events"].append({"at":at,"event":"owned_unstarted_runtime_absence_confirmed","provider_mutations":0})
 validate_router_terminal(out);return out
def validate_router_terminal(r):
 need(type(r) is dict and r.get("state")==ROUTER_PHASE,"STALE_BOUND_ROUTER_TERMINAL_REQUIRED")
 p=r.get("unstarted_absence_cleanup")
 need(type(p) is dict and set(p)=={"schema","original_router_identity","manager_record","confirmed_at",
  "provider_mutations","original_request_must_not_be_replayed"} and p["schema"]==ROUTER_SCHEMA
  and p["original_router_identity"]==ORIGINAL_ROUTER_RAW and type(p["provider_mutations"]) is int
  and p["provider_mutations"]==0 and p["original_request_must_not_be_replayed"] is True,
  "STALE_BOUND_ROUTER_PROOF")
 validate_manager_terminal(p["manager_record"])
 at=p["confirmed_at"];stamp(at)
 need(stamp(at)>=stamp(p["manager_record"]["unstarted_absence_reconciliation"]["checked_at"]),
  "STALE_BOUND_ROUTER_TIME")
 want=copy.deepcopy(ORIGINAL_ROUTER);want.update(state=ROUTER_PHASE,lease_until=0,updated_at=r["updated_at"],
  unstarted_absence_cleanup=p,outcome=outcome())
 want["events"].append({"at":at,"event":"owned_unstarted_runtime_absence_confirmed","provider_mutations":0})
 need(canonical(want)==canonical(r) and stamp(r["updated_at"])>=stamp(at),"STALE_BOUND_ROUTER_HISTORY_CHANGED")
 return p
@contextmanager
def readonly_authorization():
 # Only deny credential mutations/refresh; never supply or waive credentials.
 from colab_cli import auth
 import keyring
 from google.oauth2.credentials import Credentials
 def deny(*a,**k):raise ContractError("STALE_BOUND_READONLY_AUTH_REFRESH_REQUIRED")
 old=[]
 try:
  for obj,name in ((auth,"_save_token_to_keyring"),(auth,"_run_remote_flow"),
   (keyring,"set_password"),(keyring,"delete_password"),(Credentials,"refresh")):
   if hasattr(obj,name):old.append((obj,name,getattr(obj,name)));setattr(obj,name,deny)
  yield
 finally:
  for obj,name,value in reversed(old):setattr(obj,name,value)
