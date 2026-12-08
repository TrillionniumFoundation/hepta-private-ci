"""One original three-arm diagnostic task; awaiting final sealed CONFIG.

This file is a preparation template, not a provider submission. All input and
raw scientific bytes stay in a new owned /tmp tree. Only complete transport
outputs are written in the provider working directory. Failed or unknown
original tasks never authorize a replacement scientific execution.
"""
import base64
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import shutil
import signal
import ssl
import stat
import subprocess
import sys
import tarfile
import time
import traceback
import urllib.parse
import urllib.request


CONFIG = {'mode': 'step', 'ancestor': 'ordinary-17-32', 'arm': 'predictable_coefficient', 'step': 1, 'logical_task_id': '4b9596caad96c2905b35c5b5c0f8eb99fe366eeda9d344ab4e7c50f23b4611e6', 'execution_key': 'ndu-proper-diag-88bf-858cd3ef9a90-19', 'logical_label': 'task-19', 'protocol_sha256': '858cd3ef9a903cb9be227c6352f245ffe238066ded0350ac5355309805b68443', 'source_manifest_sha256': '38fcd59c668c58d621a9d42460949e6c6f687f8ddb29cd42a4d743b4c9e4a9f2', 'execution_plan_sha256': '0331525329bedaf21f038a6b2be8cc0e6490f52e2b5355066cd4f34d528807e9', 'study_archive_url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/1c018f414ebe11d6f227ef5d06c9a7f72ed73791/experiments/multimodal_output_portfolio/paired_global_training_diagnostic_20261208/bundles/paired_diagnostic_training_v1.tar.gz', 'study_archive_sha256': '45a6dc7f64e7d99eed5d53d8ecb4c8e332fedc7d7f94d154e68e40827b1070e5', 'study_archive_bytes': 56056, 'base_archive_url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/74f68a1dcb60fead29fe9354e439cfbc4bb63375/experiments/multimodal_output_portfolio/temporal_logmass_20261208/bundles/temporal_logmass_v2_candidate.tar.gz', 'qualification_archive_url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/e515ec71bcfe187962a146d704e3f234e10b622b/experiments/multimodal_output_portfolio/paired_global_qualification_20261208/bundles/paired_global_qualification_v1.tar.gz', 'runner_sha256': '4363514e91d746b335c3cdb11ccf930ba1a6a9577f0d0371013b690f8215b6bd', 'public_sources_sha256': '216b5e3c513b5d46a6b14284bb675e731a1c9443102355d21bc071783f26d147', 'expected_parent': {'D_result_sha256': '5c1f2b95dbf4c042a0c7bffc63308c7bb6db97e4f68255b797ede73cd8798f08', 'actual_successor_mount_observed': False, 'ancestor': 'ordinary-17-32', 'artifact_scope': 'original_kaggle_working_artifacts_excluding_provider_logs_and_router_metadata', 'checkpoint_bytes': 14053914, 'checkpoint_file_sha256': 'b3f9e75e470779f6677b6d4fd8bfb2fd13fd421948fc253eb97acd6d96d5ab28', 'checkpoint_member': 'scientific_result/QUALIFICATION/D/MODEL_BEFORE.pt', 'complete_archive_bytes': 50663927, 'complete_archive_sha256': 'ce4665fd0a132690ffad75447abb1c448e3196b87399875e189ae568ed6db9f6', 'complete_tree_sha256': 'dd90acc7944f542c4225549dab299a32ecafefffcc44b0d66262a963413c5b77', 'intended_version_evidence': 'explicit_kernel_source_intent_and_byte_identity_to_original_v1', 'kernel_source': 'alexqipku/hepta-hc-38dc3f3c37f3fa4-bf38135271f9f3fdb54da084/1', 'kind': 'initial_qualification_model_anchor_not_an_Adam_checkpoint', 'model_execution_sha256': 'f709286d463573bb98594c712367d1a5bf6d0d2a7ff04c050e897ccf773a35a7', 'original_kernel_id': 150583750, 'original_notebook_ref': 'alexqipku/hepta-hc-38dc3f3c37f3fa4-bf38135271f9f3fdb54da084', 'original_notebook_version': 1, 'original_provider_request_id': 'hc-38dc3f3c37f3fa44b67342cd316059f76edca4aa', 'original_router_collect_path': '/workspace/scratch/88bf4ebef313/cloud_evidence/paired_kaggle_operations_v1/part-2/ROUTER_COLLECT.json', 'original_router_collect_sha256': '8f43c60b25c58c2bfe05fe11aa6804e72af350f1ada3313186fb9e3fa156f7ca', 'original_task_key': 'ndu-proper-pair-88bf-1fa9d0645558-part-2', 'original_task_sha256': '0638a828c727157c39d852e1bb92e6881aa0e9ca3dd008f81bc4a87e57251b5e', 'predecessor_complete_retained_root': '/home/qian-qi/HeptaRuntimeTasks/ndu-proper-pair-global-qualification-88bf-1fa9d0645558/retained/part-2', 'predecessor_full_retention_verified_sha256': '12105aa0e3b072b1152809acd3eed7cd9736f36e2031344eb572114333793123', 'provider_reported_mount_version': None, 'provider_stdout_and_controller_sidecars_preserved_independently_at_predecessor': True, 'registered_working_artifacts': [{'bytes': 5718, 'path': 'ARCHIVE_MANIFEST.json', 'sha256': 'ae93f6576dbc01f3f52c73ec05fee8cb22d3806beed4375fd3d7676249df3651'}, {'bytes': 1948612, 'path': 'PAIRED.part00', 'sha256': '3989e4b24cbe404e128aa25066589c8c4fdbdbb36b74d67f4a72a3823dd9c9c8'}, {'bytes': 1948613, 'path': 'PAIRED.part01', 'sha256': 'beb79e33434b8eeb4dff7e0d93bb50a8647eb9846a6c3453adf6eb76de585c8b'}, {'bytes': 1948612, 'path': 'PAIRED.part02', 'sha256': '55ed9099a4958d5a8a0d09dab6d3095e79f338628f97196f5488865241c45481'}, {'bytes': 1948613, 'path': 'PAIRED.part03', 'sha256': '2a8f4e945999afd73d1fed45a01b647138811aaf844e6f7c0c9d22ad08b99570'}, {'bytes': 1948612, 'path': 'PAIRED.part04', 'sha256': '710c2263eed572da2ae78ce2d04058e9ac3cb64bdb67ecdc8b687ebdcb47f180'}, {'bytes': 1948613, 'path': 'PAIRED.part05', 'sha256': '7798ec549ad04e734d5946d814cbb71db001d082740df4387ec2cecb63229ef8'}, {'bytes': 1948613, 'path': 'PAIRED.part06', 'sha256': '93f981c21e8af1f9198ec9076efd221fc09009abfa9460d67965dbfc9689e410'}, {'bytes': 1948612, 'path': 'PAIRED.part07', 'sha256': '08b82f50a40b4630aa860983960d1c09eab4ae7c37a031c6212c73bdb1176ce4'}, {'bytes': 1948613, 'path': 'PAIRED.part08', 'sha256': 'eeacf5a20b218188269abacf56ccded46f71ba02929320b442a67c1aa0cbe573'}, {'bytes': 1948612, 'path': 'PAIRED.part09', 'sha256': '57770057d89b557f9f2086a203dd7ca49e54c14d90c493be6ed0436d41c32c0d'}, {'bytes': 1948613, 'path': 'PAIRED.part10', 'sha256': '5fe02b1a515063ddcc3d61ef037ba8691f2b8a1c0bb3351e21b942029b50c9c2'}, {'bytes': 1948612, 'path': 'PAIRED.part11', 'sha256': 'eff929eb14cc7caff61ae4395ed37ab17b1fe2498d6f1b341ad4adedc1568b25'}, {'bytes': 1948613, 'path': 'PAIRED.part12', 'sha256': 'f667de573df18454ce5d6f0799e7c78fe1b1f53381dd6663adda77efcf18dd82'}, {'bytes': 1948613, 'path': 'PAIRED.part13', 'sha256': 'c451b1d66b7504a62d07646555a108b8cce8827c6e863cb48397480b10021623'}, {'bytes': 1948612, 'path': 'PAIRED.part14', 'sha256': '077eb7c540d70938d1985ef19064b54120dbe2026b6309087d3073de9284eb13'}, {'bytes': 1948613, 'path': 'PAIRED.part15', 'sha256': '01515bbe441964aebdb5751c48505a3120236b6575d0cba0520f8c3bcd68e7c1'}, {'bytes': 1948612, 'path': 'PAIRED.part16', 'sha256': '6382ae3e602601c97b4c2c787d22910a7527ba5e558a17bfc322990d86fdae46'}, {'bytes': 1948613, 'path': 'PAIRED.part17', 'sha256': '4b8840f7d72609a55a6b98b4d396f2e81a3475c565867b66045afa438454437d'}, {'bytes': 1948612, 'path': 'PAIRED.part18', 'sha256': 'a86a138e8d2cd4becfbd1c459630e209ee38d17a753aa15c4b1ebd8428b1dcfd'}, {'bytes': 1948613, 'path': 'PAIRED.part19', 'sha256': 'ee32d7ad063f4ae16a0b015308455a13f98dd5c6a8e062681bd54e1d22f15788'}, {'bytes': 1948613, 'path': 'PAIRED.part20', 'sha256': '04bcdff5d5629f2c9024d4060d162b8b5fb943fd373cc36ec4f8641fab2e596e'}, {'bytes': 1948612, 'path': 'PAIRED.part21', 'sha256': '9694e530067bf678d91cc037a0b06011ba6e1a1b6b0a545c3b82a80c20939a3d'}, {'bytes': 1948613, 'path': 'PAIRED.part22', 'sha256': '06261776fe53ee54563d4c72810704811b92f7439ba96ffe82627c65049fce08'}, {'bytes': 1948612, 'path': 'PAIRED.part23', 'sha256': '2375a53dbfa735810308b5967cecffecb266f860efe26995635b44430f795da1'}, {'bytes': 1948613, 'path': 'PAIRED.part24', 'sha256': 'b405ffa15b35488fc65b9bd13cd231f9c76b4286b34db1b502a1269064b9f2d5'}, {'bytes': 1948613, 'path': 'PAIRED.part25', 'sha256': '031382c5fe8bcfd30d01ff720673c1844cdbdd5e9b9769a593b09a2a96ffdb39'}, {'bytes': 1859, 'path': 'PAIRED_RESULT.json', 'sha256': 'c0f9a522f40d1f0bdbc6e2aa6abe094af8fe2dab267c04114f69f945c69eb040'}, {'bytes': 2512, 'path': 'PROVIDER_INTENT.json', 'sha256': '8768801f8818b90944ea30c4b4c16c0f308395cfbe301fcc57ef7885d73f1807'}, {'bytes': 3513, 'path': 'hepta-execution-manifest.json', 'sha256': '961945b3492b5ceb5775a3b9dc9bc8f70cc42eca1dd1307039afd7563a2bcb9a'}], 'registered_working_artifacts_bytes': 50677529, 'registered_working_artifacts_count': 30, 'registered_working_artifacts_sha256': '0bc9065152486dfa7075c7c29028bdba75813610e21626b224e73b46ad99f263', 'source_model_loader_still_uses_original_frozen_ancestor': True}, 'kernel_source': 'alexqipku/hepta-hc-38dc3f3c37f3fa4-bf38135271f9f3fdb54da084/1', 'parent_provider_request_id': 'hc-38dc3f3c37f3fa44b67342cd316059f76edca4aa', 'cold_helper': {'data_base64': 'IiIiVmVyaWZ5IGEgcHJpdmF0ZSBvcmlnaW5hbC12ZXJzaW9uIGlucHV0IGluc2lkZSBpdHMgb25lIHJlZ2lzdGVyZWQgdGFzay4KCk9ubHkgc3RkbGliIGlzIHVzZWQuIFZlcnNpb24gZXZpZGVuY2UgaXMgYSBmaXhlZCBzb3VyY2UgaW50ZW50IHBsdXMgZXF1YWxpdHkKb2YgZXZlcnkgb3JpZ2luYWwgd29ya2luZyBhcnRpZmFjdCwgbmV2ZXIgYSBmaWN0aW9uYWwgcHJvdmlkZXIgbW91bnQgcmVwb3J0LgpGdWxsIHByZWRlY2Vzc29yIGV2aWRlbmNlIHJlbWFpbnMgaW5kZXBlbmRlbnRseSByZXRhaW5lZCBhdCBpdHMgb3JpZ2luYWwgdGFzay4KIiIiCmltcG9ydCBiYXNlNjQKaW1wb3J0IGhhc2hsaWIKaW1wb3J0IGpzb24KaW1wb3J0IG9zCmZyb20gcGF0aGxpYiBpbXBvcnQgUGF0aAppbXBvcnQgc2h1dGlsCmltcG9ydCBzdGF0CmltcG9ydCBzeXMKaW1wb3J0IHRhcmZpbGUKClNDT1BFID0gIm9yaWdpbmFsX2thZ2dsZV93b3JraW5nX2FydGlmYWN0c19leGNsdWRpbmdfcHJvdmlkZXJfbG9nc19hbmRfcm91dGVyX21ldGFkYXRhIgpWRVJTSU9OX0VWSURFTkNFID0gImV4cGxpY2l0X2tlcm5lbF9zb3VyY2VfaW50ZW50X2FuZF9ieXRlX2lkZW50aXR5X3RvX29yaWdpbmFsX3YxIgoKCmRlZiBtb3VudGVkX2ludmVudG9yeShyb290LCBhcGkpOgogICAgcm93cywgcHJvYmxlbXMgPSBbXSwgW10KICAgIGRlZiB3YWxrX2Vycm9yKGVycm9yKToKICAgICAgICBwcm9ibGVtcy5hcHBlbmQoeyJwYXRoIjogc3RyKGVycm9yLmZpbGVuYW1lKSwgImtpbmQiOiAiZGlyZWN0b3J5X3NjYW5fZXJyb3IiLAogICAgICAgICAgICAgICAgICAgICAgICAgImVycm9yIjogdHlwZShlcnJvcikuX19uYW1lX18gKyAiOiAiICsgc3RyKGVycm9yKX0pCiAgICBmb3IgZGlyZWN0b3J5LCBkaXJlY3RvcmllcywgZmlsZXMgaW4gb3Mud2Fsayhyb290LCBmb2xsb3dsaW5rcz1GYWxzZSwgb25lcnJvcj13YWxrX2Vycm9yKToKICAgICAgICBmb3IgbmFtZSBpbiBzb3J0ZWQoZGlyZWN0b3JpZXMgKyBmaWxlcyk6CiAgICAgICAgICAgIHBhdGggPSBQYXRoKGRpcmVjdG9yeSkgLyBuYW1lCiAgICAgICAgICAgIHJlbGF0aXZlID0gcGF0aC5yZWxhdGl2ZV90byhyb290KS5hc19wb3NpeCgpCiAgICAgICAgICAgIHRyeToKICAgICAgICAgICAgICAgIG1ldGFkYXRhID0gcGF0aC5sc3RhdCgpCiAgICAgICAgICAgIGV4Y2VwdCBPU0Vycm9yIGFzIGVycm9yOgogICAgICAgICAgICAgICAgcHJvYmxlbXMuYXBwZW5kKHsicGF0aCI6IHJlbGF0aXZlLCAia2luZCI6ICJsc3RhdF9lcnJvciIsICJlcnJvciI6IHN0cihlcnJvcil9KQogICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgaWYgc3RhdC5TX0lTTE5LKG1ldGFkYXRhLnN0X21vZGUpOgogICAgICAgICAgICAgICAgcHJvYmxlbXMuYXBwZW5kKHsicGF0aCI6IHJlbGF0aXZlLCAia2luZCI6ICJzeW1saW5rIiwgImJ5dGVzIjogbWV0YWRhdGEuc3Rfc2l6ZX0pCiAgICAgICAgICAgIGVsaWYgc3RhdC5TX0lTUkVHKG1ldGFkYXRhLnN0X21vZGUpOgogICAgICAgICAgICAgICAgcm93ID0geyJwYXRoIjogcmVsYXRpdmUsICJieXRlcyI6IG1ldGFkYXRhLnN0X3NpemV9CiAgICAgICAgICAgICAgICB0cnk6CiAgICAgICAgICAgICAgICAgICAgcm93WyJzaGEyNTYiXSA9IGFwaVsic2hhIl0ocGF0aCkKICAgICAgICAgICAgICAgIGV4Y2VwdCAoT1NFcnJvciwgVmFsdWVFcnJvcikgYXMgZXJyb3I6CiAgICAgICAgICAgICAgICAgICAgcm93WyJyZWFkX2Vycm9yIl0gPSB0eXBlKGVycm9yKS5fX25hbWVfXyArICI6ICIgKyBzdHIoZXJyb3IpCiAgICAgICAgICAgICAgICAgICAgcHJvYmxlbXMuYXBwZW5kKHJvdykKICAgICAgICAgICAgICAgIHJvd3MuYXBwZW5kKHJvdykKICAgICAgICAgICAgZWxpZiBub3Qgc3RhdC5TX0lTRElSKG1ldGFkYXRhLnN0X21vZGUpOgogICAgICAgICAgICAgICAgcHJvYmxlbXMuYXBwZW5kKHsicGF0aCI6IHJlbGF0aXZlLCAia2luZCI6ICJzcGVjaWFsIiwgImJ5dGVzIjogbWV0YWRhdGEuc3Rfc2l6ZX0pCiAgICByZXR1cm4gc29ydGVkKHJvd3MsIGtleT1sYW1iZGEgcjogclsicGF0aCJdKSwgcHJvYmxlbXMKCgpkZWYgY29weV9vcmlnaW5hbChzb3VyY2UsIGRlc3RpbmF0aW9uLCBhcGkpOgogICAgZGVzdGluYXRpb24ucGFyZW50Lm1rZGlyKHBhcmVudHM9VHJ1ZSwgZXhpc3Rfb2s9VHJ1ZSkKICAgIHdpdGggUGF0aChzb3VyY2UpLm9wZW4oInJiIikgYXMgaW5jb21pbmcsIGRlc3RpbmF0aW9uLm9wZW4oInhiIikgYXMgb3V0Z29pbmc6CiAgICAgICAgc2h1dGlsLmNvcHlmaWxlb2JqKGluY29taW5nLCBvdXRnb2luZywgMTA0ODU3NikKICAgICAgICBvdXRnb2luZy5mbHVzaCgpOyBvcy5mc3luYyhvdXRnb2luZy5maWxlbm8oKSkKICAgIGFwaVsiZnN5bmNfZGlyZWN0b3J5Il0oZGVzdGluYXRpb24ucGFyZW50KQogICAgYXBpWyJyZXF1aXJlIl0oc291cmNlLnN0YXQoKS5zdF9zaXplID09IGRlc3RpbmF0aW9uLnN0YXQoKS5zdF9zaXplCiAgICAgICAgYW5kIGFwaVsic2hhIl0oc291cmNlKSA9PSBhcGlbInNoYSJdKGRlc3RpbmF0aW9uKSwgIkNvbnN1bWVkIG9yaWdpbmFsIGJ5dGVzIGNoYW5nZWQgZHVyaW5nIGNvcHkiKQoKCmRlZiBjb250cm9sbGVyX3JlY2VpcHQodmFsdWUsIGRlc3RpbmF0aW9uLCBhcGkpOgogICAgYm9keSA9IGJhc2U2NC5iNjRkZWNvZGUodmFsdWVbImRhdGFfYmFzZTY0Il0sIHZhbGlkYXRlPVRydWUpCiAgICBhcGlbInJlcXVpcmUiXShsZW4oYm9keSkgPT0gdmFsdWVbImJ5dGVzIl0gYW5kIGxlbihib2R5KSA8PSAyNjIxNDQKICAgICAgICBhbmQgaGFzaGxpYi5zaGEyNTYoYm9keSkuaGV4ZGlnZXN0KCkgPT0gdmFsdWVbInNoYTI1NiJdLCAiQ29udHJvbGxlciBvcmlnaW5hbCByZWNlaXB0IGJ5dGVzIGNoYW5nZWQiKQogICAgZGVzdGluYXRpb24ucGFyZW50Lm1rZGlyKHBhcmVudHM9VHJ1ZSwgZXhpc3Rfb2s9VHJ1ZSkKICAgIGFwaVsid3JpdGVfYnl0ZXMiXShkZXN0aW5hdGlvbiwgYm9keSkKICAgIHJldHVybiBkZXN0aW5hdGlvbgoKCmRlZiBjb21wbGV0ZV9yYXcoYXJjaGl2ZSwgdGFyZ2V0LCBtYW5pZmVzdCwgd29ya3NwYWNlLCB3b3JraW5nLCBtb3VudF9ieXRlcywgYXBpKToKICAgICIiIkV4dHJhY3QgYWxsIHJlZ3VsYXIgbWVtYmVycyBhbmQgdmVyaWZ5IHRoZSBlbnRpcmUgb3JpZ2luYWwgcmF3IGluZGV4LiIiIgogICAgYXBpWyJta2Rpcl9uZXciXSh0YXJnZXQpCiAgICB3aXRoIHRhcmZpbGUub3BlbihhcmNoaXZlLCAicjpneiIpIGFzIHN0cmVhbToKICAgICAgICBtZW1iZXJzID0gc3RyZWFtLmdldG1lbWJlcnMoKQogICAgICAgIGFwaVsicmVxdWlyZSJdKGxlbihtZW1iZXJzKSA9PSBtYW5pZmVzdFsicmF3X3JlZ3VsYXJfZmlsZXMiXSA8PSAxMDAwMDAsCiAgICAgICAgICAgICAgICAgICAgICAgIk9yaWdpbmFsIHJhdyBhcmNoaXZlIG1lbWJlciBjb3VudCBkaWZmZXJzIikKICAgICAgICBuYW1lcyA9IFtdCiAgICAgICAgZm9yIG1lbWJlciBpbiBtZW1iZXJzOgogICAgICAgICAgICBuYW1lID0gYXBpWyJzYWZlX3JlbGF0aXZlIl0obWVtYmVyLm5hbWUpCiAgICAgICAgICAgIGFwaVsicmVxdWlyZSJdKG1lbWJlci5pc2ZpbGUoKSBhbmQgbWVtYmVyLnNpemUgPj0gMCwgIk5vbnJlZ3VsYXIgb3JpZ2luYWwgcmF3IGFyY2hpdmUgbWVtYmVyIikKICAgICAgICAgICAgbmFtZXMuYXBwZW5kKHN0cihuYW1lKSkKICAgICAgICBhcGlbInJlcXVpcmUiXShsZW4obmFtZXMpID09IGxlbihzZXQobmFtZXMpKSwgIlJlcGVhdGVkIG9yaWdpbmFsIHJhdyBhcmNoaXZlIG1lbWJlciIpCiAgICAgICAgZXhpc3RpbmcgPSBzdW0oclsiYnl0ZXMiXSBmb3IgciBpbiBhcGlbImludmVudG9yeSJdKHdvcmtzcGFjZSkpCiAgICAgICAgZXhpc3RpbmcgKz0gc3VtKHJbImJ5dGVzIl0gZm9yIHIgaW4gYXBpWyJpbnZlbnRvcnkiXSh3b3JraW5nKSkgKyBtb3VudF9ieXRlcwogICAgICAgIGFwaVsicmVxdWlyZSJdKGV4aXN0aW5nICsgc3VtKG0uc2l6ZSBmb3IgbSBpbiBtZW1iZXJzKSA8PSAyICogMTAyNCoqMywKICAgICAgICAgICAgICAgICAgICAgICAiQ29tcGxldGUgaW5wdXQgZXh0cmFjdGlvbiBleGNlZWRzIHJlZ2lzdGVyZWQgdGFzayBzdG9yYWdlIikKICAgICAgICBmb3IgbWVtYmVyIGluIG1lbWJlcnM6CiAgICAgICAgICAgIHBhdGggPSB0YXJnZXQgLyBtZW1iZXIubmFtZQogICAgICAgICAgICBwYXRoLnBhcmVudC5ta2RpcihwYXJlbnRzPVRydWUsIGV4aXN0X29rPVRydWUpCiAgICAgICAgICAgIGluY29taW5nID0gc3RyZWFtLmV4dHJhY3RmaWxlKG1lbWJlcikKICAgICAgICAgICAgYXBpWyJyZXF1aXJlIl0oaW5jb21pbmcgaXMgbm90IE5vbmUsICJPcmlnaW5hbCByYXcgbWVtYmVyIGNhbm5vdCBiZSBvcGVuZWQiKQogICAgICAgICAgICB3aXRoIGluY29taW5nLCBwYXRoLm9wZW4oInhiIikgYXMgb3V0Z29pbmc6CiAgICAgICAgICAgICAgICBzaHV0aWwuY29weWZpbGVvYmooaW5jb21pbmcsIG91dGdvaW5nLCAxMDQ4NTc2KQogICAgICAgICAgICAgICAgb3V0Z29pbmcuZmx1c2goKTsgb3MuZnN5bmMob3V0Z29pbmcuZmlsZW5vKCkpCiAgICAgICAgICAgIGFwaVsiZnN5bmNfZGlyZWN0b3J5Il0ocGF0aC5wYXJlbnQpCiAgICAgICAgICAgIGFwaVsicmVxdWlyZSJdKHBhdGguc3RhdCgpLnN0X3NpemUgPT0gbWVtYmVyLnNpemUsICJUcnVuY2F0ZWQgb3JpZ2luYWwgcmF3IG1lbWJlciIpCiAgICBpbmRleF9wYXRoID0gdGFyZ2V0IC8gIkNPTVBMRVRFX1RSRUUuanNvbiIKICAgIGFwaVsicmVxdWlyZSJdKGFwaVsic2hhIl0oaW5kZXhfcGF0aCkgPT0gbWFuaWZlc3RbImNvbXBsZXRlX3RyZWVfc2hhMjU2Il0sICJPcmlnaW5hbCBjb21wbGV0ZSByYXcgaW5kZXggZGlmZmVycyIpCiAgICBpbmRleCA9IGpzb24ubG9hZHMoaW5kZXhfcGF0aC5yZWFkX2J5dGVzKCkpCiAgICBhcGlbInJlcXVpcmUiXShpbmRleFsiaW5kZXhfZXhjbHVkZXNfb25seV9pdHNlbGYiXSBpcyBUcnVlIGFuZCBpbmRleFsiZmFpbHVyZV9wcmVmaXhfZmlsZXNfZmlsdGVyZWQiXSBpcyBGYWxzZSwKICAgICAgICAgICAgICAgICAgICJGaWx0ZXJlZCBvciBpbmNvbXBsZXRlIG9yaWdpbmFsIHJhdyBpbmRleCIpCiAgICBleHBlY3RlZCA9IGluZGV4WyJmaWxlcyJdCiAgICBhcGlbInJlcXVpcmUiXShsZW4oe3JbInBhdGgiXSBmb3IgciBpbiBleHBlY3RlZH0pID09IGxlbihleHBlY3RlZCksICJSZXBlYXRlZCBvcmlnaW5hbCBpbmRleGVkIHJhdyBmaWxlIikKICAgIGFjdHVhbCA9IGFwaVsiaW52ZW50b3J5Il0odGFyZ2V0KQogICAgYXBpWyJyZXF1aXJlIl0oW3IgZm9yIHIgaW4gYWN0dWFsIGlmIHJbInBhdGgiXSAhPSAiQ09NUExFVEVfVFJFRS5qc29uIl0gPT0gc29ydGVkKGV4cGVjdGVkLCBrZXk9bGFtYmRhIHI6IHJbInBhdGgiXSkKICAgICAgICBhbmQgbGVuKGFjdHVhbCkgPT0gbWFuaWZlc3RbInJhd19yZWd1bGFyX2ZpbGVzIl0sICJXaG9sZSBvcmlnaW5hbCByYXcgZmlsZSBwb3B1bGF0aW9uIG9yIGJ5dGVzIGRpZmZlciIpCiAgICByZXR1cm4gYWN0dWFsCgoKZGVmIHByZXNlcnZlX2ZhaWxlZF9pbnB1dHMoY29sZCwgcmF3LCBtb3VudGVkLCBhcGkpOgogICAgIiIiUmV0YWluIHRoZSBmYWlsZWQgaW5wdXQgcHJlZml4OyBuZXZlciBkaXNndWlzZSBpdCBhcyBhbiBhZG1pdHRlZCByZWZlcmVuY2UuIiIiCiAgICBpZiBjb2xkLmV4aXN0cygpOgogICAgICAgIGRlc3RpbmF0aW9uID0gcmF3IC8gIkZBSUxFRF9DT0xEX0lOUFVUUyIKICAgICAgICBhcGlbInJlcXVpcmUiXShub3QgZGVzdGluYXRpb24uZXhpc3RzKCksICJGYWlsdXJlIGlucHV0IGRlc3RpbmF0aW9uIGFscmVhZHkgZXhpc3RzIikKICAgICAgICBjb2xkLnJlbmFtZShkZXN0aW5hdGlvbik7IGFwaVsiZnN5bmNfZGlyZWN0b3J5Il0ocmF3KQogICAgcmVjb3JkcywgZGVzdGluYXRpb24gPSBbXSwgcmF3IC8gIkZBSUxFRF9NT1VOVEVEX0lOUFVUUyIKICAgIGRlc3RpbmF0aW9uLm1rZGlyKGV4aXN0X29rPUZhbHNlKQogICAgZGVmIHdhbGtfZXJyb3IoZXJyb3IpOgogICAgICAgIHJlY29yZHMuYXBwZW5kKHsicGF0aCI6IHN0cihlcnJvci5maWxlbmFtZSksICJjb21wbGV0ZV9jb3B5IjogRmFsc2UsCiAgICAgICAgICAgICAgICAgICAgICAgICJyZWFzb24iOiAiZGlyZWN0b3J5X3NjYW5fZXJyb3IiLCAiZXJyb3IiOiBzdHIoZXJyb3IpfSkKICAgIGZvciBkaXJlY3RvcnksIGRpcmVjdG9yaWVzLCBmaWxlcyBpbiBvcy53YWxrKG1vdW50ZWQsIGZvbGxvd2xpbmtzPUZhbHNlLCBvbmVycm9yPXdhbGtfZXJyb3IpOgogICAgICAgIGZvciBuYW1lIGluIHNvcnRlZChkaXJlY3RvcmllcyArIGZpbGVzKToKICAgICAgICAgICAgc291cmNlID0gUGF0aChkaXJlY3RvcnkpIC8gbmFtZQogICAgICAgICAgICByZWxhdGl2ZSA9IHNvdXJjZS5yZWxhdGl2ZV90byhtb3VudGVkKS5hc19wb3NpeCgpCiAgICAgICAgICAgIHRyeToKICAgICAgICAgICAgICAgIG1ldGFkYXRhID0gc291cmNlLmxzdGF0KCkKICAgICAgICAgICAgZXhjZXB0IE9TRXJyb3IgYXMgZXJyb3I6CiAgICAgICAgICAgICAgICByZWNvcmRzLmFwcGVuZCh7InBhdGgiOiByZWxhdGl2ZSwgImNvbXBsZXRlX2NvcHkiOiBGYWxzZSwgInJlYXNvbiI6ICJsc3RhdF9lcnJvciIsICJlcnJvciI6IHN0cihlcnJvcil9KQogICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgaWYgc3RhdC5TX0lTRElSKG1ldGFkYXRhLnN0X21vZGUpOgogICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgaWYgbm90IHN0YXQuU19JU1JFRyhtZXRhZGF0YS5zdF9tb2RlKToKICAgICAgICAgICAgICAgIHJlY29yZHMuYXBwZW5kKHsicGF0aCI6IHJlbGF0aXZlLCAiY29tcGxldGVfY29weSI6IEZhbHNlLCAicmVhc29uIjogIm5vbnJlZ3VsYXJfb3JfbGluayJ9KQogICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgdHJ5OgogICAgICAgICAgICAgICAgY29weV9vcmlnaW5hbChzb3VyY2UsIGRlc3RpbmF0aW9uIC8gcmVsYXRpdmUsIGFwaSkKICAgICAgICAgICAgICAgIHJlY29yZHMuYXBwZW5kKHsicGF0aCI6IHJlbGF0aXZlLCAiY29tcGxldGVfY29weSI6IFRydWUsCiAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgImJ5dGVzIjogc291cmNlLnN0YXQoKS5zdF9zaXplLCAic2hhMjU2IjogYXBpWyJzaGEiXShzb3VyY2UpfSkKICAgICAgICAgICAgZXhjZXB0IChPU0Vycm9yLCBWYWx1ZUVycm9yKSBhcyBlcnJvcjoKICAgICAgICAgICAgICAgIHJlY29yZHMuYXBwZW5kKHsicGF0aCI6IHJlbGF0aXZlLCAiY29tcGxldGVfY29weSI6IEZhbHNlLCAiZXJyb3IiOiB0eXBlKGVycm9yKS5fX25hbWVfXyArICI6ICIgKyBzdHIoZXJyb3IpfSkKICAgIGFwaVsid3JpdGVfanNvbiJdKHJhdyAvICJGQUlMRURfSU5QVVRfUkVURU5USU9OLmpzb24iLCB7ImZpbGVzIjogcmVjb3JkcywKICAgICAgICAiYWxsX3JlYWRhYmxlX3JlZ3VsYXJfbW91bnRfZmlsZXNfY29waWVkIjogYWxsKHJbImNvbXBsZXRlX2NvcHkiXSBmb3IgciBpbiByZWNvcmRzKSwKICAgICAgICAidW5rbm93bl9vcl9ub25yZWd1bGFyX2J5dGVzX25vdF9jbGFpbWVkX2NvbXBsZXRlIjogVHJ1ZSwgInBvcHVsYXRpb25fdHJpbW1pbmdfdXNlZCI6IEZhbHNlfSkKCgpkZWYgcHJlcGFyZShjb25maWcsIHByb3RvY29sLCB0YXNrLCB3b3Jrc3BhY2UsIHJhdywgd29ya2luZywgYXBpKToKICAgICIiIkFjdHVhbCBwcmUtbmV1cmFsIGdhdGUgaW5zaWRlIHRoZSBzb2xlIG9yaWdpbmFsIHJlZ2lzdGVyZWQgcHJvdmlkZXIgdGFzay4iIiIKICAgIHJlcXVpcmUsIHNoYSA9IGFwaVsicmVxdWlyZSJdLCBhcGlbInNoYSJdCiAgICByZXF1aXJlKCJ0b3JjaCIgbm90IGluIHN5cy5tb2R1bGVzLCAiQ29sZCB0cmFuc3BvcnQgaW1wb3J0ZWQgVG9yY2ggYmVmb3JlIGJ5dGUgYWRtaXNzaW9uIikKICAgIHBhcmVudCA9IGNvbmZpZ1siZXhwZWN0ZWRfcGFyZW50Il0KICAgIHJlcXVpcmUoY29uZmlnWyJrZXJuZWxfc291cmNlIl0gPT0gcGFyZW50WyJvcmlnaW5hbF9ub3RlYm9va19yZWYiXSArICIvMSIKICAgICAgICBhbmQgcGFyZW50WyJvcmlnaW5hbF9ub3RlYm9va192ZXJzaW9uIl0gPT0gMQogICAgICAgIGFuZCBwYXJlbnRbIm9yaWdpbmFsX25vdGVib29rX3JlZiJdLnN0YXJ0c3dpdGgoImFsZXhxaXBrdS8iKSwgIlByaXZhdGUgb3JpZ2luYWwgc291cmNlIGlkZW50aXR5IGNoYW5nZWQiKQogICAgbW91bnQgPSBQYXRoKCIva2FnZ2xlL2lucHV0IikKICAgIHJlcXVpcmUobW91bnQuaXNfZGlyKCkgYW5kIG5vdCBtb3VudC5pc19zeW1saW5rKCksICJPcmlnaW5hbCBwcm92aWRlciBpbnB1dCBtb3VudCBpcyB1bmF2YWlsYWJsZSIpCiAgICBjb2xkID0gd29ya3NwYWNlIC8gImNvbGRfb3JpZ2luYWxfaW5wdXQiCiAgICBhcGlbIm1rZGlyX25ldyJdKGNvbGQpCiAgICB0cnk6CiAgICAgICAgbW91bnRlZF9yb3dzLCBwcm9ibGVtcyA9IG1vdW50ZWRfaW52ZW50b3J5KG1vdW50LCBhcGkpCiAgICAgICAgYWxsX21vdW50X2J5dGVzID0gc3VtKHJbImJ5dGVzIl0gZm9yIHIgaW4gbW91bnRlZF9yb3dzKQogICAgICAgIGFwaVsid3JpdGVfanNvbiJdKHJhdyAvICJNT1VOVF9PQlNFUlZBVElPTi5qc29uIiwgeyJhbGxfaW5wdXRfcmVndWxhcl9maWxlcyI6IG1vdW50ZWRfcm93cywKICAgICAgICAgICAgInN5bWxpbmtzX3NwZWNpYWxfZmlsZXNfb3JfcmVhZF9lcnJvcnMiOiBwcm9ibGVtcywgImFsbF9pbnB1dF9yZWd1bGFyX2J5dGVzIjogYWxsX21vdW50X2J5dGVzLAogICAgICAgICAgICAiaW52ZW50b3J5X2NvbXBsZXRlIjogbm90IHByb2JsZW1zLCAiYnl0ZV9zdW1faXNfb25seV9sb3dlcl9ib3VuZF9pZl9pbmNvbXBsZXRlIjogYm9vbChwcm9ibGVtcyksCiAgICAgICAgICAgICJrZXJuZWxfc291cmNlX2ludGVudCI6IGNvbmZpZ1sia2VybmVsX3NvdXJjZSJdLCAicHJvdmlkZXJfcmVwb3J0ZWRfbW91bnRfdmVyc2lvbiI6IE5vbmV9KQogICAgICAgIHJlcXVpcmUobm90IHByb2JsZW1zLCAiUHJvdmlkZXIgaW5wdXQgY29udGFpbnMgYSBsaW5rLCBzcGVjaWFsIGZpbGUgb3IgdW5yZWFkYWJsZSBlbnRyeSIpCiAgICAgICAgd2FudGVkID0gcGFyZW50WyJyZWdpc3RlcmVkX3dvcmtpbmdfYXJ0aWZhY3RzIl0KICAgICAgICByZXF1aXJlKGhhc2hsaWIuc2hhMjU2KGpzb24uZHVtcHMod2FudGVkLCBzb3J0X2tleXM9VHJ1ZSwgc2VwYXJhdG9ycz0oIiwiLCAiOiIpLCBhbGxvd19uYW49RmFsc2UpLmVuY29kZSgpKS5oZXhkaWdlc3QoKQogICAgICAgICAgICAgICAgPT0gcGFyZW50WyJyZWdpc3RlcmVkX3dvcmtpbmdfYXJ0aWZhY3RzX3NoYTI1NiJdLCAiT3JpZ2luYWwgcmVnaXN0ZXJlZCBhcnRpZmFjdCBpZGVudGl0eSBkaWZmZXJzIikKICAgICAgICBvcmlnaW5hbF9tYW5pZmVzdCA9IG5leHQociBmb3IgciBpbiB3YW50ZWQgaWYgclsicGF0aCJdID09ICJBUkNISVZFX01BTklGRVNULmpzb24iKQogICAgICAgIG1hdGNoZXMgPSBbciBmb3IgciBpbiBtb3VudGVkX3Jvd3MgaWYgUGF0aChyWyJwYXRoIl0pLm5hbWUgPT0gIkFSQ0hJVkVfTUFOSUZFU1QuanNvbiIKICAgICAgICAgICAgYW5kIHJbImJ5dGVzIl0gPT0gb3JpZ2luYWxfbWFuaWZlc3RbImJ5dGVzIl0gYW5kIHJbInNoYTI1NiJdID09IG9yaWdpbmFsX21hbmlmZXN0WyJzaGEyNTYiXV0KICAgICAgICByZXF1aXJlKGxlbihtYXRjaGVzKSA9PSAxLCAiT3JpZ2luYWwgc291cmNlIG1vdW50IGlzIGFic2VudCBvciBhbWJpZ3VvdXMiKQogICAgICAgIHNlbGVjdGVkID0gKG1vdW50IC8gbWF0Y2hlc1swXVsicGF0aCJdKS5wYXJlbnQKICAgICAgICBzZWxlY3RlZF9yb3dzID0gYXBpWyJpbnZlbnRvcnkiXShzZWxlY3RlZCkKICAgICAgICB1bmV4cGVjdGVkID0gW3IgZm9yIHIgaW4gc2VsZWN0ZWRfcm93cyBpZiByWyJwYXRoIl0gbm90IGluIHt3WyJwYXRoIl0gZm9yIHcgaW4gd2FudGVkfV0KICAgICAgICBhcGlbIndyaXRlX2pzb24iXShyYXcgLyAiU0VMRUNURURfTU9VTlRfSU5WRU5UT1JZLmpzb24iLCB7InNlbGVjdGVkX21vdW50Ijogc3RyKHNlbGVjdGVkKSwKICAgICAgICAgICAgImFsbF9zZWxlY3RlZF9yZWd1bGFyX2ZpbGVzIjogc2VsZWN0ZWRfcm93cywgInVuZXhwZWN0ZWRfZmlsZXMiOiB1bmV4cGVjdGVkLAogICAgICAgICAgICAiYXJ0aWZhY3Rfc2NvcGUiOiBTQ09QRSwgInByb3ZpZGVyX2xvZ3NfYW5kX3JvdXRlcl9tZXRhZGF0YV9yZXF1aXJlZF9pbl9tb3VudCI6IEZhbHNlfSkKICAgICAgICByZXF1aXJlKHNlbGVjdGVkX3Jvd3MgPT0gd2FudGVkLCAiU2VsZWN0ZWQgb3JpZ2luYWwgd29ya2luZyBhcnRpZmFjdHMgYXJlIG1pc3NpbmcsIHJlcGVhdGVkLCBjaGFuZ2VkIG9yIGFkZGl0aW9uYWwiKQogICAgICAgIGV4ZWN1dGlvbiA9IGpzb24ubG9hZHMoKHNlbGVjdGVkIC8gImhlcHRhLWV4ZWN1dGlvbi1tYW5pZmVzdC5qc29uIikucmVhZF9ieXRlcygpKQogICAgICAgIHJlcXVpcmUoZXhlY3V0aW9uWyJzY2hlbWEiXSA9PSAiaGVwdGEtYXJ0aWZhY3QtbWFuaWZlc3QtdjEiCiAgICAgICAgICAgIGFuZCBleGVjdXRpb25bInJlcXVlc3RfaWQiXSA9PSBjb25maWdbInBhcmVudF9wcm92aWRlcl9yZXF1ZXN0X2lkIl0KICAgICAgICAgICAgYW5kIHNvcnRlZChleGVjdXRpb25bImZpbGVzIl0sIGtleT1sYW1iZGEgcjogclsicGF0aCJdKQogICAgICAgICAgICAgICAgPT0gW3IgZm9yIHIgaW4gd2FudGVkIGlmIHJbInBhdGgiXSAhPSAiaGVwdGEtZXhlY3V0aW9uLW1hbmlmZXN0Lmpzb24iXSwKICAgICAgICAgICAgIk9yaWdpbmFsIG9mZmljaWFsIGV4ZWN1dGlvbiBtYW5pZmVzdCBkaWZmZXJzIGZyb20gaXRzIGNvbXBsZXRlIHdvcmtpbmcgcG9wdWxhdGlvbiIpCiAgICAgICAgbWFuaWZlc3QgPSBqc29uLmxvYWRzKChzZWxlY3RlZCAvICJBUkNISVZFX01BTklGRVNULmpzb24iKS5yZWFkX2J5dGVzKCkpCiAgICAgICAgcmVxdWlyZShtYW5pZmVzdFsiZXhlY3V0aW9uX2tleSJdID09IHBhcmVudFsib3JpZ2luYWxfdGFza19rZXkiXQogICAgICAgICAgICBhbmQgbWFuaWZlc3RbIm9yaWdpbmFsX3Rhc2tfc2hhMjU2Il0gPT0gcGFyZW50WyJvcmlnaW5hbF90YXNrX3NoYTI1NiJdCiAgICAgICAgICAgIGFuZCBtYW5pZmVzdFsiYXJjaGl2ZV9zaGEyNTYiXSA9PSBwYXJlbnRbImNvbXBsZXRlX2FyY2hpdmVfc2hhMjU2Il0KICAgICAgICAgICAgYW5kIG1hbmlmZXN0WyJjb21wbGV0ZV90cmVlX3NoYTI1NiJdID09IHBhcmVudFsiY29tcGxldGVfdHJlZV9zaGEyNTYiXQogICAgICAgICAgICBhbmQgbWFuaWZlc3RbInNjaWVudGlmaWNfZXhpdF9zdWNjZWVkZWQiXSBpcyBUcnVlCiAgICAgICAgICAgIGFuZCBtYW5pZmVzdFsiYWxsX29yaWdpbmFsX3N1Y2Nlc3Nfb3JfZmFpbHVyZV9wcmVmaXhfYnl0ZXNfYXJjaGl2ZWQiXSBpcyBUcnVlCiAgICAgICAgICAgIGFuZCBtYW5pZmVzdFsiYXJjaGl2ZV9ieXRlcyJdIDw9IDEyNyAqIDEwMjQqKjIgYW5kIGxlbihtYW5pZmVzdFsicGFydHMiXSkgPT0gMjYsCiAgICAgICAgICAgICJPcmlnaW5hbCBwYXJlbnQgYXJjaGl2ZSBpZGVudGl0eSBpcyBmYWlsZWQsIHBhcnRpYWwgb3Igc3Vic3RpdHV0ZWQiKQogICAgICAgIGFyY2hpdmUsIG9mZnNldCA9IGNvbGQgLyAiQ09NUExFVEVfT1JJR0lOQUwudGFyLmd6IiwgMAogICAgICAgIHdpdGggYXJjaGl2ZS5vcGVuKCJ4YiIpIGFzIGRlc3RpbmF0aW9uOgogICAgICAgICAgICBmb3IgaW5kZXgsIHBhcnQgaW4gZW51bWVyYXRlKG1hbmlmZXN0WyJwYXJ0cyJdKToKICAgICAgICAgICAgICAgIHJlcXVpcmUocGFydFsibmFtZSJdID09IGYiUEFJUkVELnBhcnR7aW5kZXg6MDJkfSIgYW5kIHBhcnRbIm9mZnNldCJdID09IG9mZnNldAogICAgICAgICAgICAgICAgICAgIGFuZCAwIDwgcGFydFsiYnl0ZXMiXSA8PSA4ICogMTAyNCoqMiwgIk9yaWdpbmFsIGFyY2hpdmUgcGFydGl0aW9uIG9yIG9mZnNldCBkaWZmZXJzIikKICAgICAgICAgICAgICAgIHNvdXJjZSA9IHNlbGVjdGVkIC8gcGFydFsibmFtZSJdCiAgICAgICAgICAgICAgICByZXF1aXJlKHNvdXJjZS5zdGF0KCkuc3Rfc2l6ZSA9PSBwYXJ0WyJieXRlcyJdIGFuZCBzaGEoc291cmNlKSA9PSBwYXJ0WyJzaGEyNTYiXSwgIk9yaWdpbmFsIGFyY2hpdmUgcGllY2UgY2hhbmdlZCIpCiAgICAgICAgICAgICAgICB3aXRoIHNvdXJjZS5vcGVuKCJyYiIpIGFzIGluY29taW5nOgogICAgICAgICAgICAgICAgICAgIHNodXRpbC5jb3B5ZmlsZW9iaihpbmNvbWluZywgZGVzdGluYXRpb24sIDEwNDg1NzYpCiAgICAgICAgICAgICAgICBvZmZzZXQgKz0gcGFydFsiYnl0ZXMiXQogICAgICAgICAgICBkZXN0aW5hdGlvbi5mbHVzaCgpOyBvcy5mc3luYyhkZXN0aW5hdGlvbi5maWxlbm8oKSkKICAgICAgICBhcGlbImZzeW5jX2RpcmVjdG9yeSJdKGNvbGQpCiAgICAgICAgcmVxdWlyZShvZmZzZXQgPT0gbWFuaWZlc3RbImFyY2hpdmVfYnl0ZXMiXSBhbmQgc2hhKGFyY2hpdmUpID09IHBhcmVudFsiY29tcGxldGVfYXJjaGl2ZV9zaGEyNTYiXSwKICAgICAgICAgICAgICAgICJXaG9sZSBvcmlnaW5hbCBhcmNoaXZlIGJ5dGVzIGRpZmZlciIpCiAgICAgICAgcHJldmlvdXMgPSBjb2xkIC8gInJhdyIKICAgICAgICByYXdfcm93cyA9IGNvbXBsZXRlX3JhdyhhcmNoaXZlLCBwcmV2aW91cywgbWFuaWZlc3QsIHdvcmtzcGFjZSwgd29ya2luZywgYWxsX21vdW50X2J5dGVzLCBhcGkpCiAgICAgICAgY2hlY2twb2ludCA9IHByZXZpb3VzIC8gYXBpWyJzYWZlX3JlbGF0aXZlIl0ocGFyZW50WyJjaGVja3BvaW50X21lbWJlciJdKQogICAgICAgIHJlcXVpcmUoY2hlY2twb2ludC5zdGF0KCkuc3Rfc2l6ZSA9PSBwYXJlbnRbImNoZWNrcG9pbnRfYnl0ZXMiXSBhbmQgc2hhKGNoZWNrcG9pbnQpID09IHBhcmVudFsiY2hlY2twb2ludF9maWxlX3NoYTI1NiJdCiAgICAgICAgICAgIGFuZCBzaGEocHJldmlvdXMgLyAic2NpZW50aWZpY19yZXN1bHQvVEFTSy5qc29uIikgPT0gcGFyZW50WyJvcmlnaW5hbF90YXNrX3NoYTI1NiJdLAogICAgICAgICAgICAiVGhlIGNvbXBsZXRlIGNvbnN1bWVkIGNoZWNrcG9pbnQgb3Igb3JpZ2luYWwgdGFzayBkaWZmZXJzIikKICAgICAgICByZWZlcmVuY2UgPSByYXcgLyAiT1JJR0lOQUxfSU5QVVRfUkVGRVJFTkNFIgogICAgICAgIGFwaVsibWtkaXJfbmV3Il0ocmVmZXJlbmNlKQogICAgICAgIGZvciBuYW1lIGluICgiQVJDSElWRV9NQU5JRkVTVC5qc29uIiwgImhlcHRhLWV4ZWN1dGlvbi1tYW5pZmVzdC5qc29uIiwgIlBST1ZJREVSX0lOVEVOVC5qc29uIiwgIlBBSVJFRF9SRVNVTFQuanNvbiIpOgogICAgICAgICAgICBjb3B5X29yaWdpbmFsKHNlbGVjdGVkIC8gbmFtZSwgcmVmZXJlbmNlIC8gbmFtZSwgYXBpKQogICAgICAgIGNvcHlfb3JpZ2luYWwocHJldmlvdXMgLyAiQ09NUExFVEVfVFJFRS5qc29uIiwgcmVmZXJlbmNlIC8gIkNPTVBMRVRFX1RSRUUuanNvbiIsIGFwaSkKICAgICAgICBhcGlbIndyaXRlX2pzb24iXShyZWZlcmVuY2UgLyAiV09SS0lOR19BUlRJRkFDVFMuanNvbiIsIHdhbnRlZCkKICAgICAgICBwcmVkZWNlc3NvciA9IE5vbmUKICAgICAgICBpZiBjb25maWdbImNvbnRyb2xsZXJfcHJlZGVjZXNzb3JfYWRtaXNzaW9uIl0gaXMgbm90IE5vbmU6CiAgICAgICAgICAgIHByZWRlY2Vzc29yID0gcmF3IC8gImlucHV0cy9jb25zdW1lZF9wcmVkZWNlc3NvciIKICAgICAgICAgICAgYXBpWyJta2Rpcl9uZXciXShwcmVkZWNlc3NvcikKICAgICAgICAgICAgY29udHJvbGxlcl9yZWNlaXB0KGNvbmZpZ1siY29udHJvbGxlcl9wcmVkZWNlc3Nvcl9hZG1pc3Npb24iXSwgcHJlZGVjZXNzb3IgLyAiQURNSVRURURfVEFTSy5qc29uIiwgYXBpKQogICAgICAgICAgICBmb3Igc291cmNlLCB0YXJnZXQgaW4gKCgic2NpZW50aWZpY19yZXN1bHQvVEFTSy5qc29uIiwgIlRBU0suanNvbiIpLCAoInNjaWVudGlmaWNfcmVzdWx0L1VQREFURS9TVEVQLmpzb24iLCAiU1RFUC5qc29uIiksCiAgICAgICAgICAgICAgICAgICAgKHBhcmVudFsiY2hlY2twb2ludF9tZW1iZXIiXSwgIkNPTVBMRVRFX0NIRUNLUE9JTlQucHQiKSwgKHBhcmVudFsiY2hlY2twb2ludF9tZW1iZXIiXSArICIuanNvbiIsICJDT01QTEVURV9DSEVDS1BPSU5ULnB0Lmpzb24iKSk6CiAgICAgICAgICAgICAgICBjb3B5X29yaWdpbmFsKHByZXZpb3VzIC8gc291cmNlLCBwcmVkZWNlc3NvciAvIHRhcmdldCwgYXBpKQogICAgICAgIGlucHV0X2J5dGVzID0gYWxsX21vdW50X2J5dGVzICsgc3VtKHJbImJ5dGVzIl0gZm9yIHIgaW4gYXBpWyJpbnZlbnRvcnkiXShjb2xkKSkKICAgICAgICBpbnB1dF9ieXRlcyArPSBzdW0oclsiYnl0ZXMiXSBmb3IgciBpbiBhcGlbImludmVudG9yeSJdKHJhdyAvICJpbnB1dHMiKSkKICAgICAgICB0b3RhbCA9IGFsbF9tb3VudF9ieXRlcyArIHN1bShyWyJieXRlcyJdIGZvciByIGluIGFwaVsiaW52ZW50b3J5Il0od29ya3NwYWNlKSkKICAgICAgICB0b3RhbCArPSBzdW0oclsiYnl0ZXMiXSBmb3IgciBpbiBhcGlbImludmVudG9yeSJdKHdvcmtpbmcpKQogICAgICAgIHJlcXVpcmUoaW5wdXRfYnl0ZXMgPD0gdG90YWwgPD0gMiAqIDEwMjQqKjMsICJBY3R1YWwgaW5wdXQgYW5kIHRhc2sgc3RvcmFnZSBleGNlZWQgdGhlIHJlZ2lzdGVyZWQgYm91bmQiKQogICAgICAgIGFkbWlzc2lvbiA9IHsic2NoZW1hIjogcHJvdG9jb2xbInNjaGVtYSJdICsgIi5jb2xkLWlucHV0LWFkbWlzc2lvbiIsCiAgICAgICAgICAgICJzdGF0dXMiOiAiY29tcGxldGVfb3JpZ2luYWxfdmVyc2lvbl9pbnB1dHNfdmVyaWZpZWQiLCAicHJvdG9jb2xfc2hhMjU2IjogY29uZmlnWyJwcm90b2NvbF9zaGEyNTYiXSwKICAgICAgICAgICAgInNvdXJjZV9tYW5pZmVzdF9zaGEyNTYiOiBwcm90b2NvbFsic291cmNlX21hbmlmZXN0X3NoYTI1NiJdLCAiZXhlY3V0aW9uX2tleSI6IHRhc2tbImV4ZWN1dGlvbl9rZXkiXSwKICAgICAgICAgICAgImxvZ2ljYWxfdGFza19pZCI6IHRhc2tbImxvZ2ljYWxfdGFza19pZCJdLCAiZXhwZWN0ZWRfcGFyZW50IjogcGFyZW50LCAicHJvdmlkZXIiOiAia2FnZ2xlIiwgImFjY291bnQiOiAicWlxaWFuIiwKICAgICAgICAgICAgInNvdXJjZV9hY2NvdW50X21hdGNoZXNfY29uc3VtZXIiOiBUcnVlLCAia2VybmVsX3NvdXJjZSI6IGNvbmZpZ1sia2VybmVsX3NvdXJjZSJdLAogICAgICAgICAgICAidmVyc2lvbl9ldmlkZW5jZSI6IFZFUlNJT05fRVZJREVOQ0UsICJwcm92aWRlcl9yZXBvcnRlZF9tb3VudF92ZXJzaW9uIjogTm9uZSwKICAgICAgICAgICAgImFydGlmYWN0X3Njb3BlIjogU0NPUEUsICJyZWdpc3RlcmVkX3dvcmtpbmdfYXJ0aWZhY3RzX3NoYTI1NiI6IHBhcmVudFsicmVnaXN0ZXJlZF93b3JraW5nX2FydGlmYWN0c19zaGEyNTYiXSwKICAgICAgICAgICAgIm1vdW50ZWRfd29ya2luZ19hcnRpZmFjdHMiOiBzZWxlY3RlZF9yb3dzLCAibW91bnRlZF9hcnRpZmFjdF9pbnZlbnRvcnlfaXNfY29tcGxldGUiOiBUcnVlLAogICAgICAgICAgICAiYWxsX3JlZ2lzdGVyZWRfd29ya2luZ19hcnRpZmFjdHNfaGFzaGVzX3ZlcmlmaWVkIjogVHJ1ZSwgInVuZXhwZWN0ZWRfbW91bnRfZmlsZXMiOiBbXSwKICAgICAgICAgICAgIm1vdW50X3N5bWxpbmtzX29yX3NwZWNpYWxfZmlsZXMiOiBbXSwgImFjdHVhbF9tb3VudGVkX2FydGlmYWN0X2J5dGVzIjogc3VtKHJbImJ5dGVzIl0gZm9yIHIgaW4gd2FudGVkKSwKICAgICAgICAgICAgImFjdHVhbF9hbGxfaW5wdXRfbW91bnRfYnl0ZXMiOiBhbGxfbW91bnRfYnl0ZXMsICJwcm92aWRlcl9sb2dzX2FuZF9yb3V0ZXJfbWV0YWRhdGFfcmVxdWlyZWRfaW5fbW91bnQiOiBGYWxzZSwKICAgICAgICAgICAgImFsbF8yNl9vcmlnaW5hbF9hcmNoaXZlX3BhcnRzX3ZlcmlmaWVkIjogVHJ1ZSwgImNvbXBsZXRlX29yaWdpbmFsX2FyY2hpdmVfdHJlZV92ZXJpZmllZCI6IFRydWUsCiAgICAgICAgICAgICJjb21wbGV0ZV9hcmNoaXZlX3NoYTI1NiI6IHBhcmVudFsiY29tcGxldGVfYXJjaGl2ZV9zaGEyNTYiXSwgImNvbXBsZXRlX3RyZWVfc2hhMjU2IjogcGFyZW50WyJjb21wbGV0ZV90cmVlX3NoYTI1NiJdLAogICAgICAgICAgICAiY2hlY2twb2ludF9maWxlX3NoYTI1NiI6IHBhcmVudFsiY2hlY2twb2ludF9maWxlX3NoYTI1NiJdLCAiY2hlY2twb2ludF9ieXRlcyI6IHBhcmVudFsiY2hlY2twb2ludF9ieXRlcyJdLAogICAgICAgICAgICAiYWxsX2lucHV0X2FuZF90ZW1wb3JhcnlfY29weV9zdG9yYWdlX2NoYXJnZWQiOiBUcnVlLCAiYWN0dWFsX2lucHV0X3N0b3JhZ2VfYnl0ZXMiOiBpbnB1dF9ieXRlcywKICAgICAgICAgICAgImFjdHVhbF90b3RhbF9vd25lZF9zdG9yYWdlX2J5dGVzIjogdG90YWwsICJvcmlnaW5hbF9wYXJlbnRfcmF3X2ZpbGVzX3ZlcmlmaWVkIjogbGVuKHJhd19yb3dzKSwKICAgICAgICAgICAgInZlcmlmaWVkX3BhcmVudF9yZWNvbnN0cnVjdGlvbnNfa2VwdF90YXNrX293bmVkX25vdF9yZWN1cnNpdmVseV9leHBvcnRlZCI6IFRydWUsCiAgICAgICAgICAgICJjb250cm9sbGVyX29yaWdpbmFsX3JlY2VpcHRfY2hhbm5lbCI6ICJuZXh0X29yaWdpbmFsX3NvdXJjZV9DT05GSUdfZXhhY3RfYnl0ZXNfYW5kX1NIQTI1NiIsCiAgICAgICAgICAgICJuZXVyYWxfY2FsbHMiOiAwLCAibW9kZWxfY29uc3RydWN0aW9ucyI6IDAsICJvcHRpbWl6ZXJfdXBkYXRlcyI6IDAsICJUb3JjaF9pbXBvcnRzIjogMH0KICAgICAgICByZXF1aXJlKCJ0b3JjaCIgbm90IGluIHN5cy5tb2R1bGVzLCAiUHJlLW5ldXJhbCB0cmFuc3BvcnQgaW1wb3J0ZWQgVG9yY2giKQogICAgICAgIHBpbiA9IGFwaVsid3JpdGVfanNvbiJdKHJhdyAvICJDT0xEX0lOUFVUX0FETUlTU0lPTi5qc29uIiwgYWRtaXNzaW9uKQogICAgICAgIHJldHVybiB7ImFkbWlzc2lvbl9zaGEyNTYiOiBwaW4sICJwcmVkZWNlc3Nvcl9yb290IjogcHJlZGVjZXNzb3IsICJtb3VudGVkX2J5dGVzIjogYWxsX21vdW50X2J5dGVzLAogICAgICAgICAgICAgICAgInJlZmVyZW5jZSI6IGFkbWlzc2lvbiwgIm9yaWdpbmFsX2lucHV0X3JlY29uc3RydWN0aW9uX3Jvb3QiOiBzdHIoY29sZCl9CiAgICBleGNlcHQgQmFzZUV4Y2VwdGlvbjoKICAgICAgICBwcmVzZXJ2ZV9mYWlsZWRfaW5wdXRzKGNvbGQsIHJhdywgbW91bnQsIGFwaSkKICAgICAgICByYWlzZQo=', 'bytes': 17144, 'sha256': 'b0d863bf07dcdef07a34dc36b3f2117bd70e32dd8d0dcbf382d4d39c6d6e588a'}, 'controller_predecessor_admission': None, 'controller_cohort_gate': None}
PART_COUNT = 26
MAX_PART_BYTES = 8 * 1024**2
MAX_ARCHIVE_BYTES = 127 * 1024**2
MAX_EXPORT_BYTES = 128 * 1024**2
MAX_EXPORT_FILES = 32
METADATA_RESERVE_BYTES = MAX_EXPORT_BYTES - MAX_ARCHIVE_BYTES
BASE_SHA = "794903b909a9e09e8f0893d42759dae2e10b1e2e09acf56111299cc0b1267f3d"
BASE_SOURCE_SHA = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
ANCESTOR_MANIFEST_SHA = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
ENVIRONMENT_SHA = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"
PROBE_SHA = "60fc3b68cb6d6e700d1952e09f675624f25d810ef23f87cd58baef125ab2ff13"

def require(condition, message):
    if not condition:
        raise ValueError(message)



def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()



def fsync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)



def mkdir_new(path):
    path.mkdir(parents=False, exist_ok=False)
    fsync_directory(path.parent)
    fsync_directory(path)



def write_bytes(path, data):
    with Path(path).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(Path(path).parent)



def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()



def write_json(path, value):
    write_bytes(path, encoded(value))
    return sha(path)



def safe_relative(name):
    path = PurePosixPath(name)
    require(type(name) is str and name and not path.is_absolute()
            and ".." not in path.parts and str(path) == name and "\\" not in name,
            "Unsafe noncanonical relative transport path")
    return path



def pinned_download(url, destination, expected_sha, maximum_bytes, exact_bytes=None):
    """One ordinary TLS request. An interrupted prefix is itself retained."""
    address = urllib.parse.urlsplit(url)
    require(address.scheme == "https" and address.netloc == "raw.githubusercontent.com"
            and not address.query and not address.fragment and not address.username
            and re.match(r"^/TrillionniumFoundation/hepta-private-ci/[0-9a-f]{40}/", address.path),
            "Only an immutable public repository URL is permitted")
    require(re.fullmatch("[0-9a-f]{64}", expected_sha) is not None, "Invalid input byte identity")
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".download-partial")
    request = urllib.request.Request(url, headers={"User-Agent": "HeptaPairedGlobal/immutable-input-v1"})
    count = 0
    with partial.open("xb") as target:
        try:
            with urllib.request.urlopen(request, timeout=45, context=ssl.create_default_context()) as response:
                require(response.geturl() == url, "Immutable input redirected to a different address")
                while True:
                    block = response.read(min(65536, maximum_bytes + 1 - count))
                    if not block:
                        break
                    target.write(block)
                    count += len(block)
                    require(count <= maximum_bytes, "Immutable input exceeds its registered byte bound")
        finally:
            target.flush()
            os.fsync(target.fileno())
            fsync_directory(partial.parent)
    fsync_directory(partial.parent)
    require((exact_bytes is None or count == exact_bytes) and sha(partial) == expected_sha,
            "Immutable input length or SHA256 differs")
    require(not destination.exists(), "Immutable destination already exists")
    partial.rename(destination)
    fsync_directory(destination.parent)
    return {"url": url, "bytes": count, "sha256": expected_sha, "TLS_verified": True,
            "single_original_request": True, "path": str(destination)}



def extract_regular(archive_path, destination, expected_root, expected_members):
    """Extract every original regular member without links or implicit filtering."""
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        require(len(members) == expected_members, "Immutable archive member count differs")
        seen = set()
        for member in members:
            name = safe_relative(member.name)
            require(member.isfile() and member.name not in seen and name.parts[0] == expected_root,
                    "Nonregular, duplicate or unexpected immutable archive member")
            seen.add(member.name)
        for member in members:
            target = destination / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            require(source is not None, "Immutable member cannot be read")
            with source, target.open("xb") as output:
                shutil.copyfileobj(source, output, 1048576)
                output.flush()
                os.fsync(output.fileno())
            require(target.stat().st_size == member.size, "Immutable member was truncated")
            fsync_directory(target.parent)
    return destination / expected_root



def inventory(root):
    rows = []
    def fail_walk(error):
        raise error
    for directory, directories, files in os.walk(root, followlinks=False, onerror=fail_walk):
        for name in sorted(directories + files):
            path = Path(directory) / name
            metadata = path.lstat()
            require(not stat.S_ISLNK(metadata.st_mode), "Links cannot establish complete raw retention")
            if stat.S_ISREG(metadata.st_mode):
                require(metadata.st_nlink == 1, "A raw file has an unexpected hard link")
                rows.append({"path": path.relative_to(root).as_posix(), "bytes": metadata.st_size, "sha256": sha(path)})
            else:
                require(stat.S_ISDIR(metadata.st_mode), "Unexpected nonregular raw artifact")
    return sorted(rows, key=lambda row: row["path"])



def stop_owned_child(child):
    if child is None or child.poll() is not None:
        return
    os.killpg(child.pid, signal.SIGTERM)
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        child.wait()



def export_archive(archive_path, working, manifest):
    """Never replace a whole archive with a selected subset to meet a budget."""
    size = archive_path.stat().st_size
    manifest.update(archive_bytes=size, archive_sha256=sha(archive_path), parts=[],
                    declared_archive_bound_bytes=MAX_ARCHIVE_BYTES,
                    metadata_reserve_bytes=METADATA_RESERVE_BYTES,
                    reserve_is_not_actual_export_measurement=True)
    if size <= MAX_ARCHIVE_BYTES:
        require(size >= PART_COUNT, "Unexpectedly empty complete raw archive")
        with archive_path.open("rb") as source:
            offset = 0
            for index in range(PART_COUNT):
                stop = size * (index + 1) // PART_COUNT
                data = source.read(stop - offset)
                require(0 < len(data) <= MAX_PART_BYTES and len(data) == stop - offset,
                        "Original archive part size or coverage differs")
                name = "PAIRED.part%02d" % index
                write_bytes(working / name, data)
                manifest["parts"].append({"name": name, "offset": offset, "bytes": len(data),
                                          "sha256": hashlib.sha256(data).hexdigest()})
                offset = stop
            require(offset == size and source.read(1) == b"", "Complete archive coverage differs")
        manifest["local_archive_within_reserved_envelope"] = True
    else:
        # Preserve the entire original result as a resource failure. This does
        # not enlarge the accepted budget, promise successful provider retention,
        # or permit another scientific execution.
        target = working / "OVER_BUDGET_COMPLETE.tar.gz"
        with archive_path.open("rb") as source, target.open("xb") as output:
            shutil.copyfileobj(source, output, 1048576)
            output.flush(); os.fsync(output.fileno())
        fsync_directory(working)
        require(target.stat().st_size == size and sha(target) == manifest["archive_sha256"],
                "The unadmitted over-budget full archive copy differs")
        manifest.update(local_archive_within_reserved_envelope=False,
                        resource_blocker="EXPORT_BUDGET_EXCEEDED",
                        full_over_budget_archive=target.name,
                        accepted_export_budget_unchanged=True)


def registration(study):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(study / "source"))
    import paired_diagnostic_contract_v1 as contract
    import paired_diagnostic_admission_v1 as admission
    protocol = contract.read_protocol(study / "PAIRED_DIAGNOSTIC_PROTOCOL_V1.json", CONFIG["protocol_sha256"])
    admission.verify_source(study / "source/PAIRED_DIAGNOSTIC_SOURCE_MANIFEST_V1.json", protocol)
    admission.admit_qualification(study / "inputs/qualification", protocol)
    require(sha(study / "EXECUTION_PLAN.json") == CONFIG["execution_plan_sha256"]
        and protocol["source_manifest_sha256"] == CONFIG["source_manifest_sha256"]
        and sha(study / "source/run_paired_diagnostic_v1.py") == CONFIG["runner_sha256"]
        and protocol["runtime"]["environment_sha256"] == ENVIRONMENT_SHA,
        "The reviewed scientific source, plan or numerical identity changed")
    task = next(t for t in contract.task_rows(CONFIG["protocol_sha256"]) if t["execution_key"] == CONFIG["execution_key"])
    require(all(task[k] == CONFIG[k] for k in ("mode", "ancestor", "arm", "step", "logical_task_id"))
        and protocol["resources"] == contract.RESOURCES, "The original task or resource population changed")
    completed = CONFIG["step"] - 1 if CONFIG["mode"] == "step" else CONFIG["step"]
    require(bool(CONFIG["controller_predecessor_admission"]) == bool(completed)
        and bool(CONFIG["controller_cohort_gate"]) == (CONFIG["mode"] == "readout"), "Missing or extra original controller receipt")
    if not completed:
        require(CONFIG["expected_parent"] == protocol["initial_transport_anchors"][CONFIG["ancestor"]],
                "Initial original private anchor changed")
    require("torch" not in sys.modules, "Registration imported a neural runtime")
    return protocol, task, contract, admission


def ancestor_input(study, root, downloads):
    sources_path = study / "inputs/PUBLIC_SOURCES.json"
    require(sha(sources_path) == CONFIG["public_sources_sha256"], "Original ancestor source metadata changed")
    sources = json.loads(sources_path.read_bytes())
    entry = next(r for r in sources["checkpoints"] if r["label"] == CONFIG["ancestor"])
    url = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/" + entry["original_commit"] + "/" + entry["original_path"]
    require(entry["original_commit"] == "7db3b8347080326ded0cba037fc770df76c94a6a"
        and entry["url"] == url and entry["compressed_sidecar_url"] == url + ".manifest.json.gz",
        "Original ancestor revision changed")
    destination = root / "inputs/original_ancestors" / safe_relative(entry["path"])
    downloads.append(pinned_download(url, destination, entry["file_sha256"], sources["bounds"]["per_model_bytes"], entry["bytes"]))
    sidecar = Path(str(destination) + ".manifest.json.gz")
    downloads.append(pinned_download(entry["compressed_sidecar_url"], sidecar,
        entry["compressed_sidecar_sha256"], sources["bounds"]["compressed_sidecar_bytes"]))
    with gzip.open(sidecar, "rb") as stream:
        body = stream.read(sources["bounds"]["decompressed_sidecar_bytes"] + 1)
    require(len(body) <= sources["bounds"]["decompressed_sidecar_bytes"], "Original sidecar exceeds byte bound")
    value = json.loads(body)
    require(value["file_sha256"] == entry["file_sha256"] and value["model_sha256"] == entry["model_sha256"],
            "Original ancestor sidecar binding differs")
    return root / "inputs/original_ancestors"


def main():
    began = time.monotonic()
    require(re.fullmatch(r"ndu-proper-diag-88bf-[0-9a-f]{12}-[0-9]{2}", CONFIG["execution_key"]), "Unsafe original task key")
    working = Path("/kaggle/working").resolve()
    require(Path.cwd().resolve() == working and working.is_dir(), "Expected official Kaggle working directory")
    workspace = Path("/tmp") / CONFIG["execution_key"]
    mkdir_new(workspace); root = workspace / "raw"; mkdir_new(root)
    intent = {"schema": "hepta.paired-diagnostic.original-provider-intent.v1", **{k: CONFIG[k] for k in
        ("execution_key", "logical_task_id", "logical_label", "mode", "ancestor", "arm", "step", "protocol_sha256",
         "source_manifest_sha256", "study_archive_sha256", "kernel_source", "parent_provider_request_id")},
        "provider": "kaggle", "account": "qiqian", "accelerator": "cpu", "kaggle_internet": True,
        "kernel_source_is_explicit_original_version": True, "automatic_retry": False,
        "controller_small_receipts_via_exact_source_CONFIG": True, "private_checkpoint_public_upload": False}
    write_json(root / "TRANSPORT_CLAIM.json", intent); write_json(working / "PROVIDER_INTENT.json", intent)
    write_json(root / "ORIGINAL_CONFIG.json", CONFIG)
    result = {**intent, "schema": "hepta.paired-diagnostic.kaggle-original-envelope.v1",
        "environment_sha256": ENVIRONMENT_SHA, "provider_wall_limit_seconds": 600,
        "scientific_process_limit_seconds": 480, "scientific_process_started": False,
        "scientific_returncode": None, "scientific_timeout": False,
        "optimizer_updates_planned": 1 if CONFIG["mode"] == "step" else 0,
        "full_original_prefix_retention_required": True, "official_ledger_admission_performed_here": False}
    child, cold_result = None, None
    try:
        free = {"raw_filesystem": shutil.disk_usage(root).free, "working_filesystem": shutil.disk_usage(working).free}
        write_json(root / "RESOURCE_ADMISSION.json", {"free_disk_bytes": free,
            "minimum_free_disk_bytes": 8 * 1024**3, "task_storage_budget_bytes": 2 * 1024**3,
            "working_initial_files": inventory(working), "all_input_reconstructions_and_mounts_also_charged": True})
        require(min(free.values()) >= 8 * 1024**3, "Insufficient registered free disk")
        inputs = root / "inputs"; mkdir_new(inputs)
        study_archive = inputs / "SEALED_STUDY.tar.gz"
        downloads = [pinned_download(CONFIG["study_archive_url"], study_archive,
            CONFIG["study_archive_sha256"], CONFIG["study_archive_bytes"], CONFIG["study_archive_bytes"])]
        study = extract_regular(study_archive, inputs, "paired-diagnostic-v1", 17)
        protocol, task, contract, admission = registration(study)
        write_json(root / "REGISTRATION.json", {"execution_key": task["execution_key"],
            "logical_task_id": task["logical_task_id"], "protocol_sha256": CONFIG["protocol_sha256"],
            "qualification_admission": protocol["qualification_admission"], "new_neural_calls": 0})
        base_archive = inputs / "SEALED_BASE.tar.gz"
        downloads.append(pinned_download(CONFIG["base_archive_url"], base_archive, BASE_SHA, 279759, 279759))
        base = extract_regular(base_archive, inputs, "temporal-logmass-v2", 79)
        base_manifest = base / "source/TEMPORAL_SOURCE_MANIFEST_V2.json"
        require(sha(base_manifest) == BASE_SOURCE_SHA and sha(study / "inputs/CHECKPOINTS.json") == ANCESTOR_MANIFEST_SHA
            and sha(study / "inputs/KAGGLE_ENVIRONMENT_PROBE.json") == PROBE_SHA, "Immutable base inputs changed")
        qualified_archive = inputs / "SEALED_QUALIFIED_ESTIMATOR.tar.gz"
        downloads.append(pinned_download(CONFIG["qualification_archive_url"], qualified_archive,
            contract.QUALIFICATION_ARCHIVE, 35551, 35551))
        qualified = extract_regular(qualified_archive, inputs, "paired-global-qualification-v1", 12)
        admission.verify_frozen_estimator(qualified / "source")
        completed = CONFIG["step"] - 1 if CONFIG["mode"] == "step" else CONFIG["step"]
        ancestor_root = None if completed else ancestor_input(study, root, downloads)
        write_json(root / "INPUT_TRANSPORT.json", {"files": downloads, "original_input_bytes_verified": True})
        helpers = root / "operations"; mkdir_new(helpers)
        helper = CONFIG["cold_helper"]
        body = base64.b64decode(helper["data_base64"], validate=True)
        require(len(body) == helper["bytes"] <= 65536 and hashlib.sha256(body).hexdigest() == helper["sha256"],
                "Reviewed cold-input operational source changed")
        helper_path = helpers / "paired_diagnostic_cold_input_v1.py"; write_bytes(helper_path, body)
        spec = importlib.util.spec_from_file_location("original_diagnostic_cold_input", helper_path)
        cold = importlib.util.module_from_spec(spec); spec.loader.exec_module(cold)
        cold_result = cold.prepare(CONFIG, protocol, task, workspace, root, working, globals())
        admission.admit_cold_transport(root / "COLD_INPUT_ADMISSION.json", cold_result["admission_sha256"],
            protocol, CONFIG["protocol_sha256"], task, CONFIG["expected_parent"])
        if completed:
            previous, _, _ = admission.admit_predecessor(cold_result["predecessor_root"],
                CONFIG["controller_predecessor_admission"]["sha256"], protocol, CONFIG["protocol_sha256"],
                CONFIG["ancestor"], CONFIG["arm"], completed)
            require(previous["transport_parent"] == CONFIG["expected_parent"], "Mounted predecessor differs from its official admission")
        cohort_path = None
        if CONFIG["controller_cohort_gate"] is not None:
            cohort_path = cold.controller_receipt(CONFIG["controller_cohort_gate"], inputs / "COHORT_READY.json", globals())
        argv = [sys.executable, "-B", str(study / "source/run_paired_diagnostic_v1.py"),
            "--mode", CONFIG["mode"], "--ancestor", CONFIG["ancestor"], "--step", str(CONFIG["step"]),
            "--protocol", str(study / "PAIRED_DIAGNOSTIC_PROTOCOL_V1.json"), "--protocol-sha256", CONFIG["protocol_sha256"],
            "--source-manifest", str(study / "source/PAIRED_DIAGNOSTIC_SOURCE_MANIFEST_V1.json"),
            "--qualification-source-root", str(qualified / "source"), "--qualification-gate-root", str(study / "inputs/qualification"),
            "--cold-input-admission", str(root / "COLD_INPUT_ADMISSION.json"), "--cold-input-admission-sha256", cold_result["admission_sha256"],
            "--base-archive", str(base_archive), "--base-source-manifest", str(base_manifest),
            "--ancestor-manifest", str(study / "inputs/CHECKPOINTS.json"), "--execution-key", CONFIG["execution_key"],
            "--output", str(root / "scientific_result")]
        if CONFIG["arm"] is not None: argv += ["--arm", CONFIG["arm"]]
        if ancestor_root is not None: argv += ["--ancestor-root", str(ancestor_root)]
        if completed: argv += ["--predecessor-root", str(cold_result["predecessor_root"]),
            "--predecessor-admission-sha256", CONFIG["controller_predecessor_admission"]["sha256"]]
        if cohort_path is not None: argv += ["--cohort-gate", str(cohort_path), "--cohort-gate-sha256", CONFIG["controller_cohort_gate"]["sha256"]]
        write_json(root / "ARGV.json", argv)
        remaining = min(480.0, 480.0 - (time.monotonic() - began))
        require(remaining > 0 and "torch" not in sys.modules, "Pre-neural admission exhausted the bounded task window")
        environment = dict(os.environ)
        environment.update(PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
        write_json(root / "PROCESS_START_INTENT.json", {"argv": argv, "timeout_seconds": remaining,
            "cold_input_admission_sha256": cold_result["admission_sha256"], "old_execution_replayed": False})
        before, science_began = resource.getrusage(resource.RUSAGE_CHILDREN), time.monotonic()
        with (root / "SCIENCE_STDOUT.log").open("xb") as stdout, (root / "SCIENCE_STDERR.log").open("xb") as stderr:
            try:
                child = subprocess.Popen(argv, cwd=root, env=environment, stdout=stdout, stderr=stderr, start_new_session=True)
                result["scientific_process_started"] = True
                write_json(root / "PROCESS_LAUNCHED.json", {"pid": child.pid, "argv_sha256": sha(root / "ARGV.json")})
                try: result["scientific_returncode"] = child.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    result["scientific_timeout"] = True; stop_owned_child(child); result["scientific_returncode"] = child.returncode
            finally:
                stop_owned_child(child); stdout.flush(); os.fsync(stdout.fileno()); stderr.flush(); os.fsync(stderr.fileno())
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(scientific_wall_seconds=time.monotonic()-science_began,
            scientific_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
            scientific_peak_rss_kib=after.ru_maxrss)
    except BaseException as error:
        stop_owned_child(child)
        result.update(envelope_exception_type=type(error).__name__, envelope_exception=str(error))
        write_bytes(root / "ENVELOPE_FAILURE.txt", traceback.format_exc().encode())
    result["scientific_exit_succeeded"] = (result["scientific_process_started"] and result["scientific_returncode"] == 0
        and not result["scientific_timeout"] and "envelope_exception" not in result)
    task_path = root / "scientific_result/TASK.json"
    result["original_task_sha256"] = sha(task_path) if task_path.is_file() else None
    mount_observation = root / "MOUNT_OBSERVATION.json"
    mount_observed = json.loads(mount_observation.read_bytes()) if mount_observation.is_file() else None
    mount_complete = mount_observed is not None and mount_observed["inventory_complete"] is True
    known_mounted_bytes = mount_observed["all_input_regular_bytes"] if mount_observed is not None else 0
    mounted_bytes = known_mounted_bytes if mount_complete else None
    cold_root = workspace / "cold_original_input"
    if cold_result is None and cold_root.exists():
        cold_root.rename(root / "FAILED_COLD_INPUT_REMAINDER"); fsync_directory(root)
    cold_rows = inventory(cold_root) if cold_root.exists() else []
    write_json(root / "REFERENCE_INPUT_STORAGE.json", {"mounted_input_regular_bytes": mounted_bytes,
        "input_mount_inventory_complete": mount_complete, "known_input_regular_bytes_lower_bound": known_mounted_bytes,
        "verified_parent_reconstruction_files": cold_rows,
        "verified_parent_reconstruction_bytes": sum(r["bytes"] for r in cold_rows),
        "only_verified_original_parent_inputs_excluded_from_new_export": cold_result is not None,
        "parent_complete_retention_is_independent": True})
    result["wall_seconds_before_retention"] = time.monotonic()-began
    write_json(root / "ENVELOPE.json", result)
    rows = inventory(root)
    index_sha = write_json(root / "COMPLETE_TREE.json", {"schema": "hepta.complete-tree-index.v1",
        "index_excludes_only_itself": True, "files": rows, "failure_prefix_files_filtered": False})
    archive_path = workspace / "COMPLETE_ORIGINAL.tar.gz"
    with tarfile.open(archive_path, "x:gz", compresslevel=1) as archive:
        for row in [*rows, {"path": "COMPLETE_TREE.json"}]:
            archive.add(root / row["path"], arcname=row["path"], recursive=False)
    with archive_path.open("rb") as stream: os.fsync(stream.fileno())
    fsync_directory(workspace)
    manifest = {"schema": "hepta.paired-diagnostic.complete-archive-parts.v1",
        "execution_key": CONFIG["execution_key"], "logical_label": CONFIG["logical_label"],
        "protocol_sha256": CONFIG["protocol_sha256"], "source_manifest_sha256": CONFIG["source_manifest_sha256"],
        "complete_tree_sha256": index_sha, "raw_regular_files": len(rows)+1,
        "raw_bytes_excluding_index": sum(r["bytes"] for r in rows), "all_original_success_or_failure_prefix_bytes_archived": True,
        "admitted_parent_full_bytes_retained_by_exact_reference": cold_result is not None,
        "archive_contains_all_current_raw_and_consumed_inputs_stdout_stderr_and_scientific_files": True,
        "scientific_exit_succeeded": result["scientific_exit_succeeded"], "original_task_sha256": result["original_task_sha256"],
        "collected_or_qualified": False}
    export_archive(archive_path, working, manifest)
    manifest_sha = write_json(working / "ARCHIVE_MANIFEST.json", manifest)
    known_stored = sum(r["bytes"] for r in inventory(workspace)) + sum(r["bytes"] for r in inventory(working)) + known_mounted_bytes
    stored = known_stored if mount_complete else None
    result.update(archive_manifest_sha256=manifest_sha, archive_sha256=manifest["archive_sha256"], archive_bytes=manifest["archive_bytes"],
        local_archive_within_reserved_envelope=manifest["local_archive_within_reserved_envelope"],
        raw_plus_archive_plus_export_plus_all_inputs_storage_bytes_before_result=stored,
        input_mount_inventory_complete=mount_complete, known_total_owned_storage_bytes_lower_bound=known_stored,
        mounted_input_storage_bytes=mounted_bytes, verified_parent_reconstruction_storage_bytes=sum(r["bytes"] for r in cold_rows),
        task_storage_budget_bytes=2*1024**3, storage_within_budget_before_final_metadata=mount_complete and stored <= 2*1024**3,
        provider_generated_manifest_and_logs_require_actual_collection_measurement=True,
        whole_provider_export_accepted_here=False, scientific_qualification_claimed=False,
        outer_wall_seconds_before_result=time.monotonic()-began)
    write_json(working / "PAIRED_RESULT.json", result)
    print(json.dumps({"execution_key": CONFIG["execution_key"], "scientific_exit_succeeded": result["scientific_exit_succeeded"],
        "original_task_sha256": result["original_task_sha256"], "archive_sha256": result["archive_sha256"],
        "archive_bytes": result["archive_bytes"], "result_sha256": sha(working / "PAIRED_RESULT.json"),
        "admission_still_requires_complete_retention_and_original_official_ledger": True}, sort_keys=True), flush=True)
    # A preserved failure exits normally for provider export. Its original
    # scientific/file ledger cannot authorize continuation or a fresh key.


if __name__ == "__main__":
    main()

