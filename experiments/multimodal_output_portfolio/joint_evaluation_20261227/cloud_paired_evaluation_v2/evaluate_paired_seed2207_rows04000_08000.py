"""Fixed same-runtime R2/R3 pairs with complete artifacts bounded before launch."""

import base64
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import sys
import time
import traceback
import zlib
import zipfile

CONFIG = {'artifact_name': 'ndu_eval_paired_seed2207_rows04000_08000_artifacts.zip', 'builder_source_sha256': '65bd29a1d8efbd2da94089ba6484942d17b84547a7261262629c2a3950bb72d2', 'files': {'CANDIDATE_PATH_QUALIFICATION.json': {'bytes': 3697, 'sha256': '2ab61be2b66273dce6852fcff0fbfb192b29768fcf4c9091a0ea5afcd666ffa6', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/d73711e5c6c7a344a46c781e00ab933f89dc1233/experiments/multimodal_output_portfolio/joint_evaluation_20261227/qualification/seed_2207.json'}, 'EXPECTED_DATA_IDENTITY.json': {'bytes': 3234, 'sha256': 'f87ca923faba01752dbdf142481a778eba70148deb44e2aaf505ef154008ac6c', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/cf21397a2a77cea29e1a8d1b3e69e5193049ae16/experiments/multimodal_output_portfolio/continuation_20261227/new_data_preparation/result/DATA_IDENTITY.json'}, 'PUBLICATION.json': {'bytes': 5036, 'sha256': '118e695e28d18c9f4adb42b246649c03ff4102c4151e2a58e56d81426e85d806', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/80b18aec5995ca2414f5cf3666a76db5622ae9af/experiments/multimodal_output_portfolio/continuation_20261227/PUBLICATION_GATE.json'}, 'R2_CANDIDATES.json': {'bytes': 967970, 'sha256': 'ebbef91b7469304853af5bc85e574da6c5d611737e18f5fe6cd9ee8c524d4ef8', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/root_moment_improvement_20261227/results/seed_2207/CANDIDATES.json'}, 'joint_eval/SOURCE_PINS.json': {'bytes': 1004, 'sha256': 'feecabf520c309068b040066e4f046b5530d436fdd348f39542a2a24d4e67527', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/d73711e5c6c7a344a46c781e00ab933f89dc1233/experiments/multimodal_output_portfolio/joint_evaluation_20261227/SOURCE_PINS.json'}, 'joint_eval/evaluate_joint.py': {'bytes': 30887, 'sha256': '2e8772434b8a810d85e0f18d82062f8cfc8c71aa6bde58153686b62f76f98c31', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/d73711e5c6c7a344a46c781e00ab933f89dc1233/experiments/multimodal_output_portfolio/joint_evaluation_20261227/evaluate_joint.py'}, 'joint_eval/scalar_reference.py': {'bytes': 3467, 'sha256': 'b1e9a81b21632c4ef35844685d04bd5c4de89306716acb51a62322c1c3f6bd76', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/d73711e5c6c7a344a46c781e00ab933f89dc1233/experiments/multimodal_output_portfolio/joint_evaluation_20261227/scalar_reference.py'}, 'r2/PROTOCOL.json': {'bytes': 14660, 'sha256': '3c2c8a5e17dc800e0aa72466ce0cb80b688bfd083ecb0ffc66f043eacebfce76', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/277bc4187d18008498b11e3df8ff4458b1024699/experiments/multimodal_output_portfolio/root_moment_improvement_20261227/PROTOCOL.json'}, 'r2/generator_adapter.py': {'bytes': 14668, 'sha256': '1845105e11d7e336b5b8d7ec0d9f448fda05cec7e2ff7ce34caf7fbc44535a04', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/277bc4187d18008498b11e3df8ff4458b1024699/experiments/multimodal_output_portfolio/root_moment_improvement_20261227/generator_adapter.py'}, 'r2/method.py': {'bytes': 14617, 'sha256': 'd47c1f4646b042b9517a0607a37f0b0b9137a6d331eb98e4fb7057c921d83586', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/277bc4187d18008498b11e3df8ff4458b1024699/experiments/multimodal_output_portfolio/root_moment_improvement_20261227/method.py'}, 'r2/run_experiment.py': {'bytes': 25018, 'sha256': '7c6f7c80cb04953b1b6bc5d296f301618c170e52b044e4586de02158e8101986', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/277bc4187d18008498b11e3df8ff4458b1024699/experiments/multimodal_output_portfolio/root_moment_improvement_20261227/run_experiment.py'}, 'r3/PROTOCOL.json': {'bytes': 8941, 'sha256': '798b6d4e1b11dc8a128a1157c136cb95a4ba31718a447a741955416a90a41a8b', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/8a617596112898a23aaeba0fdc8ff7aa511c61d7/experiments/multimodal_output_portfolio/joint_training_20261227/PROTOCOL.json'}, 'r3/execution.py': {'bytes': 3385, 'sha256': '6d23026c959ac92394038655d6fa605f64765fff2a54c831a74b01e2a0c07af9', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/8a617596112898a23aaeba0fdc8ff7aa511c61d7/experiments/multimodal_output_portfolio/joint_training_20261227/execution.py'}, 'r3/joint_model.py': {'bytes': 8950, 'sha256': '49649caa0901b747f260cdb2858c2ac65325b838f01b2c57843de9c434361d91', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/8a617596112898a23aaeba0fdc8ff7aa511c61d7/experiments/multimodal_output_portfolio/joint_training_20261227/joint_model.py'}, 'r3/reverse_array.py': {'bytes': 6748, 'sha256': 'ff91c627651bc98940ec615bda94137deb87ea07e3e6260d1f9f8ecec1951629', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/8a617596112898a23aaeba0fdc8ff7aa511c61d7/experiments/multimodal_output_portfolio/joint_training_20261227/reverse_array.py'}, 'r3/train_joint.py': {'bytes': 13071, 'sha256': 'fa1b1b25960b7b3a95a700b899c1fd2cdebbe83b096871ce9da15a6258eecdaa', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/8a617596112898a23aaeba0fdc8ff7aa511c61d7/experiments/multimodal_output_portfolio/joint_training_20261227/train_joint.py'}, 'r3_candidates/CANDIDATE_SEAL.json': {'bytes': 4286, 'sha256': 'a50a3a5a8bd4225554ddb76f5a4c081650f5ae984dc0fe84da87216543706b5c', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_2207/CANDIDATE_SEAL.json'}, 'r3_candidates/initial_soft.npz': {'bytes': 97977, 'sha256': '709ac6f606889d924576df7d751509f318da8a51d122e9f3eadf3ac78677dc2f', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_2207/initial_soft.npz'}, 'r3_candidates/joint_expected_net.npz': {'bytes': 142497, 'sha256': '3885120e44a8404c5f86f30b51cdffdaa1c07c0cfda39c1d4def8ae9e583c450', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_2207/joint_expected_net.npz'}, 'r3_candidates/joint_moment.npz': {'bytes': 142451, 'sha256': '21df0450b4bf858ded7baf0248d03e12ad940fdfaf2cf756f7783e7b9b661b2f', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_2207/joint_moment.npz'}, 'diagnostics_source/output_diagnostics.py': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/d73711e5c6c7a344a46c781e00ab933f89dc1233/experiments/multimodal_output_portfolio/continuation_20261227/output_diagnostics.py', 'bytes': 5386, 'sha256': 'fae3658c2d5ebf1bd58ecdb24f0d2eceb0cf5c1f69afec2d2557ea41323fa5e9'}, 'diagnostics_source/DIAGNOSTICS_PROTOCOL.json': {'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/d73711e5c6c7a344a46c781e00ab933f89dc1233/experiments/multimodal_output_portfolio/continuation_20261227/DIAGNOSTICS_PROTOCOL.json', 'bytes': 1341, 'sha256': 'ea2c8ec91446bf4db9e2be23aa5017ed8fa465a348962792047269028097fb98'}}, 'internal_wall_seconds': 540, 'max_artifact_bytes': 33554432, 'old_downloads': {'legacy_source': {'bytes': 18438, 'sha256': '154df6603c724a17dbf5844c08784d3c2468ac3ea2f9f91897728416eb91be33', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/frozen_digits_entropic/run_01/SOURCE.zip'}, 'restored_parts': [{'bytes': 480000, 'sha256': '49f7d8b1428d975f8bfdc3b19a708f8054658167a02428fe77d7079d3364e17d', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part000'}, {'bytes': 480000, 'sha256': 'fc5e03c4ded160a03466a23abeafe8c26a32e8a154fd8198d675c09fb072e5d2', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part001'}, {'bytes': 480000, 'sha256': '383bd4224630d7f340301f6e46f7a93b4ac5872af024969cfbd9a3b7b341a8b5', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part002'}, {'bytes': 226288, 'sha256': '33b63a32289946a22e9708fffd18f9ec9560ad1a6cec3570049607d6748522bd', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part003'}], 'restored_sha256': '8a442f04a64c857d8fc73f288a0a9c4b812ac18ce0f09dc58d453db4ff9cab78'}, 'old_members': {'inputs/confirmation_inputs.npz': {'bytes': 838145, 'sha256': 'b1bbee8aee9037d44af2e2453114779b51fef793dbfbfd6a5579130fcd92f9aa'}, 'inputs/old_bundle/data/test_inputs.npz': {'bytes': 57173, 'sha256': 'ac532a4762e0f831b630e8d38462f7aacdbeed14f907d3724cea6624fbbac3bf'}, 'inputs/old_bundle/data/test_targets.npz': {'bytes': 15535, 'sha256': 'db01b75891df567b4b074e06beff3ca26fae4ac356a47614c26c33d1f66dbf73'}, 'inputs/old_bundle/data/train.npz': {'bytes': 211074, 'sha256': '912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5'}, 'inputs/old_bundle/data/validation_inputs.npz': {'bytes': 56461, 'sha256': '700fe7d274b8edbe973e4877106bc6b26f20476142ce50901d79a06f3da1eeb0'}, 'inputs/old_bundle/data/validation_targets.npz': {'bytes': 15613, 'sha256': 'dbcc2b795b939b1521b0dd7d5d2b6b4d796614d84129873fac6bdeb57fb49942'}, 'inputs/old_bundle/run/training/seed_2207/joint.npz': {'bytes': 63092, 'sha256': '605ff058ed4c02f375e159d3c9ffdd8287ce5e92f067687e07deff76c8a72070'}, 'inputs/old_bundle/src/data.py': {'bytes': 6356, 'sha256': '9c949c117fd3a860b5baef521c9dd9e520acc10b5c2366d4628dcfec7b5d53db'}, 'inputs/source/fit_policy.py': {'bytes': 10069, 'sha256': '4bbbabf3e97983bdae624cbda18b99cb8aa8200c5aed49ef767a649340d26905'}, 'inputs/source/numpy_model.py': {'bytes': 10589, 'sha256': 'fa688d20e359122d236275f44f74b67e4ad4d9846a65c66287c9fcda5ce4c921'}, 'inputs/v2_selection/policies.json': {'bytes': 1575509, 'sha256': 'a1ccf6576e3d567011dc6e548fb4a6363bbba66de840072103fa2c5b12416b8b'}, 'legacy/canonical_generator.py': {'bytes': 6933, 'sha256': '0702503d7f6b86715f133b93dc4d706d28cbe04f3d629ad490b72c9b8d876a67'}, 'legacy/qualification.py': {'bytes': 6065, 'sha256': '17c7aa0dc5c7dcd312136541da6ee14006cfd4b7ee38ea3f30f38ccde0467f8b'}}, 'phase': 'evaluate', 'previously_completed_shards': [], 'receipt_name': 'ndu_eval_paired_seed2207_rows04000_08000_receipt.json', 'registered_shard_starts': [0, 1000, 2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000], 'release_index_sha256': 'f961ea8cdcbbd86c4497c9debce45eca3d79a628c5fe19339e8fe9ac98493245', 'resume_receipt_sha256': None, 'seed': 2207, 'shard_starts': [4000, 5000, 6000, 7000], 'study': 'paired', 'template_source_sha256': '6260aebe82f5183e6e4a3052b4faecafed0787552c68ff77e6124371f472fc6c', 'work_name': 'ndu_eval_work_paired_seed2207_rows04000_08000', 'group_starts': [4000, 5000, 6000, 7000], 'previously_completed_pairs': [], 'budget': {'raw_array_bytes': 27121280, 'npy_npz_headers_and_deflate_expansion': 663552, 'all_scientific_diagnostic_and_provenance_json_allowance': 2097152, 'all_child_logs_allowance': 2621440, 'outer_zip_headers_and_terminal_receipt_reserve': 131072, 'total_bound_bytes': 32634496, 'artifact_limit_bytes': 33554432}, 'grouping_rule': 'fixed_same_seed_pairs_4_4_2', 'paired_builder_sha256': 'b410fc678ddc19de70ba7c8e26b9ccc6d426508bde17c38b449142f00c94a98c', 'paired_template_sha256': '1e9012df699b39f633d8435fd1ab51e29f9b151879b25d75b4a3af380569579b', 'base_operations_commit': '97a738a244b7ff727bf79206e6a5d74c324481b3'}
HELPER_SHA256 = "6260aebe82f5183e6e4a3052b4faecafed0787552c68ff77e6124371f472fc6c"
HELPER_COMPRESSED = "c-plaYjfka@w<Kn%THt~@oZm`cHF8nice0|@!5_orw_-2p(My=%vV6tkMsDycNYtQ;6t)}ZT-O#L11^W?_EHy>rS8evMRX~Iz?8AB_A!aDqT4Xo-Xf_P~1DY;CU#*GRjgX6Hb<LXB|E9l~eL`RNRGP<=l#_$^+MR2ZJcdGf_IrEL~PY@U#rpRapsM=r?y^aTiAm{YW1$5L9Ipo6$^v`>n`Q{XHuNYmp^R9+n6~t#!`fap;@_lJl&Hp72qx0K9Tj`njkUxyY8hFys`^=4%-xW@0JAC0~Tgd%{>g=e*GPF5xrgr(wd2Jgi|?BF1e9{(HrXQjdO#@^uvR!QklZ^mz88Gj>jagM-0f#n%pS@8G-dy+xcY{KJ6*e}V(EQq82mo)Fyer&V+dusvU`e-u&48M4UBB@-UPxZ(;Fjsze%ltFU8iiAfG#dt0%K6Lm~RFo{cmyf<&@)(tOv@Xke>bXy@?}UX@l!Au|LB&5r7_6!!_awfdnlN;tbOi{;2QUJAXZQSBBMaj=dt_;tj*r8*Q0VZFmIiVsp8IR+>b(`=n!|#Gd-%`V6R@x$YkDtVM{A-!Dp<HEvKaK*^HFKtAaH>?!;`YW(KIVtBkr%i%6SN~-meIwf;+$9UZ+B2!gH@uBoCx@3q0fkj3MF4f(yCO^=(li0=1<zFPC>7m<DQBX(TT71$Na`px}Z&&HQT@Cb&04=Z=RfE{gGsdsT2Tn%n}<-9yK{<9Qj5(p5DAo&5sF$x%GgaNSo+z%4xRD5b5QhtdwRsvLjZlhOwp%Coev_<`yO^y(J?DO_1(E}lzXxHrxpoqZ#g7!XJ;cK$GSx>JGmwyHNL(Hr+>n?PnsQkCH%=FTd6OyewE830Za6-fx32NnTMEp|3!g~*kxU<DUZ7)M{Y_n3)$B`v+Wfc=w2U%P1Eu!)+%UFR3f?~qC7Sr(JO1)7uai6LYZ<+qa4T)nC{s+I$?7panFN&ucLiAqnZ)X<RSJL`;;upUEwHe?52W=Y}suQdv@fRN#IO|_a_(}RCyC~i6GD-!Q~Xd7zJ+;@7R)?#vUQd2x43>2=YVsL{rUrXGUNfxh|8UO#tCXe`1iYA5~ct$Wum}{vR0<K-a126fCNmm1Er}d780m{O4gWs|UJh_BxEJxXeo+)jk5AZHlawekNC=KHpZzz^`(E|t_9d}ed8)H#UEatc2@)^h@-(?}DH;m$|wj)#~G@>D94Ui?EGI@sfq2oqrUX{fM*B?3_L4ZN}0)v*ONnxqr8T>oSkKxmcvfu~QgV`DR2`L%1g{G3$TFswwzARy@K#Hv$<gh^${aUWLk0Ao#1VxF0L#jO5TF-p#AfmM5otH9H0wWc<<TMfVHTp&k^TzL^0%uTYN9pSw^|{Z!SzXPr|F&p}Rt^>0ntrrv>{fu@!8Lqkiqctby9e66j<zxgG871ZDs3kYIbT3|0z@xSdV4a1@f6W6T4BjBc)H3=3t%Pes+p?>ILa_RWT>Pp&XzLPdalA;!%;za=yXwhQ13ZS5AtVac}cdaV&26{<AfI}@bF(vW`O3&MS%W@(Oi!{Xb$*P^jWPO))NQHlE<1vaRBtfaKg*GY-J69pb?~W*sD=GOO$(TL;dJtng~vSi7YG4IQfO`02?01tfWzZT5!G^YYWE*$d$H%TZZW>S|R5_@hk$Fc>(k|d9{cm5-byZnTeVe=T|?R%#J4W+1Y7;De-pdf3F~!SZh$IF$U1l<n+_*(_}tn=aczQ?B}b=$?UiR**D1ts4|F;Br0WX6dWZ>^B6KCjE4?uPc=J}vxgd@t#N_9<6D^9oJyco^g3W0)TxJSI5X&uZ{-=<xX8+EnZ>pOo?o2J&yLPc6xW@vR?&tQG(>W7z>HKbHJ%;~YX~L~2f+hmjq7J-ZPZh2GAs=Ao*KEQda0|QWrP74^abRbBtWEePeTV1bFdUh)*?}qW2_}jW||~Wp^u$wcQlgbG(rn=o4!ri8H8V$MW!=SA-p+JnU&w>A1t%>HX<Rm)^-eo&`FNb%oY=SkR&O%{t;Ma3$`3r0EriB0zLRQI&ab_a;T*tKXJxm$E8*VcdZ<Wn178Sfl@duBAO^cpG1{145$K1Bjuze1q6I(AQRa=N{2g=I_Y*`*ShN8$od53IG_YLij_b?Lje=+l{mn_hUL=;r2IIN*@*%zHN&@FWx4$Z%d)+_y)L7QvRXYWMuGGH-}6XEy02!B1ZNC(ga+H1-($8GQ{fA;bg=8DwnyomHitqu=(jN7v69lkPMdGTm6U7%{jtNWt|c`iT^D{MVD&M3hp^QFs<Tq5&?8-Sv;a^4c|JXwPd_mLK4G&@)6@BE{;!SVB#*hg<I8)fgH&w@`vpXqfcgTgppc%j$7_OTjn>qDkzFlW+<5hBB<FZ`GG(79r?cbf<y=uA(|0E0u3wiv-HJoQH(i2mwV_gG8|9|FS@*ZV+yO6qup;`x->M1Z5=k#*$^K6DLANfrG%-m<p_+TGsuAc!raMs~3n=7w4O}%w(<;fIv3^VQx*1qOs1wg}>%bCs`pe|xO6n84y!!lka-o!9i`#N|3}m~1KbxJ-n~MyVIDG8Ga5DKvkmg@@2CnC~so$bX_WpWQNU_dS)1bHqCIWVlmSiW2RKKFgiLaWmwBuUsMLLSeb#@@}-ywTy`R7?)#dIjp625H=vi{fn29Gp3nuC{MXIJy{tNEp5UkkOY`_o)<ufaQlKz-yqTHZslMy=$HJpj9e&x25i@R@P+YMz>Y?M7H6(AzM*<rE>6n*jHMT=)H5>t>5bu;mZovIJa;T>#0MeJa39A)ZyUMf~DwL(*NGLv6dedLnJvEr&}^=TJ5fI<ClnwOwb9;Y1~w=wD<kgsg(E6a(OUw8nnoSf03;98Ql*8S9J~oE%s=S%aPspln%Dt=G|$=gOvg6vn}qD0i*ybi3zcAc6WkLZC43XXotG^!Nng&nHZ+6G*{|BIXY~9)I7j6sVO}UkYM21|S(dUGivH@wst!TeQ`(7K3SS5Trp%+swp3HZOYnN|Fxr`alI9lyFPa192N?3(x(=-K2QdAqO(T+c1qpM!hCFU7;f)474gDp#45@R%X;3QC=v65(dKxHYE-7+ac#~#_eFM)Tn?CJ|k!U;LpxCkZB%#t0RJeThm*Ehx9qd!cnIHSEo?lolq7qxtPz6!E;!eLMKO{q?Y>qUS(wn;Xed*M%OrYuxr$wUZqfY#WM1B$sRj95YS@9HUtO^D1s~{?IQ^^=po9gq8Tw7#sylzqukh5f6VB?jP?-olKR48MVq@OzlQ2Z-%$T(ZFl|~b@K+zB)I5u@w83tuMhl9oBCdgw?U8qFd%Q!CoN)Cr{6{KicYR%+8o^SQdC6<p5F{zTwP9noU)^zW+$I6rl+d2hBO9Mj=8e;;yywcVg;1G=?c9o9+(A?kU~|TMoZ5J^;fR5ulwNA!2(kU(QKJlZCLshK6w6CAUp&OgQ>9H5(JyDDve46w8I`RrzgjtQWXOm1{l3~B+FVf$}wD5A%U2W>wy9Xw!qm;t^u)y7A;Je{^ClDIIM$<$}q^3t?{O{zSRzL+;#*ufEsc3^;Ji3X`k(w*fQH@NM!XQ^{pKlIh1ATt=;<TELMGQ=?ctweBr6cz578tNRLk4`>|*{QqMFk7nmwoSYK3^<xm^5YPx_taG)ycH|lv~Yqo3Xhnqdbu+|CohTvbJAYR8+ac7++^amwM>@KPlby=l$6P^3WAmgYY^OxF#YuX%0OK`N{;sKA>Qb_%H0{$Q5Nr{6A2l|`>`zBKRJ=N(OI*@^|1#oa!FIG`rzj^1WiE>96(ObT%PP`20rZN`g3UVWeO}7yG)U}X>z88Y8hFey0AvUdqSC-=z&#ekXR`Eb@ePailLt3+laE~<!1aM3rL&|7L!|VGD;90!AU~k{%YV%Nul#>DkpbscNUuLU1X7i^d&+Usu!JNQPpK{3IR)_rn_f;NbGJX(J$q=&A@2bH3_Uqz`OI(nUgtvnneQB7;syEjd37TpFS*MduQz~Pr-z@WcF3rGmd55=VVh*^RMFmRF#b00$R#z!qJVPG@!GU9E9`gul&hfgl&}ts*WW(Fv-}^Xp4i5JIG;}_G+}oEIf7)GOJ=wH^?bcmW8LZX14PaKw!!g-rv!~V9fyhHKIy9zoTiz0&DsyirTd?ZG@1R9AP^Q-#Z2<Ej^9S{_Cu~G)*ARWTn5+v-Wmw$1yLk(AW37NEGhI8{;ehf^#vfT%zobjYYb|a8wwi?I{!);xs-Sa!X+-Hx@USnN?JC%~^(7s!<#t<HN$s#LMbv%NoWoY<1Y7H5k1eHX!`;N~!?zWo4GNjQ2}o;YZ)CidyO9%BgjS<1JUULr&#VUuVZ=ny+d6Xyko_)~Re*QFKc`X-PQ$xV=T#@H?et1&5u+1ywzZjo3`p0}ZAEucJCLk=gf`Spe*Az-U)}?`doEdnZ(Z}c?jCR5)IHQTVBKY9*m`5S-@Oqy$zWUmd+5Bp`ZP@e>1>Ajditsk3rlpVrPO#85!DoMfCUF{zr;9Z-nQjipF~piP~f!!cy0g`;UgoUp!Dz|qD5t+?3hqdC0y%ln;o>h{yFOAnsxJ4SM0i*^Woy^lqo=pW%Q(L!0pYhK_?&STm>B1mwo6!zVEV0yTaw^LnN{kPse0&Yn>Wfue{DWx-MZ|!)A><;ikt=*O@|np=t}q&M&5<Yd=orQ=@0i93u~lLJE|U%&jJ)o0pppgtvAr7a1lYwcg<^1SlC>1dzIgQh7INniV0y26Z>IWpvp6Q&*nMt+2!XyJD{$;h5uP#gPK)0!gr@w^o*26wiXZ(TqENq@7Q@Wqv_NH>QoLJD(r)^!_}&u2SB(n&8*BoUoB<z`j{|>n#9-xIkI7w0z`vo7KE0kw@WJHY3SilBj4`?ba=gUR%Md=gM4Pb$Bd|-}!txyPP+EE`g9BkHYJ6m}U1Mc$;qBwkMa-Jmgdy?*q~2;X8`c?4Gsn(rW({u0qf|5y&f`%F9dBX<f?Lbiqacv0;79v<tmHjiS44@*+*7t@fR$%n@w!EN-U*=KdaQ3#$G~p~^bP)-U|FcIi3Tu@>R8stW2;SUtK)<r*hVkdFZw>*#@x<hq)%5SiEDs+<L1XM#J{?ZdBElefZ$<l^M$=d0P}%(@K+$$fnV`><9myaucpc4#Qy=pX7F%A`*+Tih6Jc95=V<Mo?g?b9{?Agyi8+}WAy^B&W1?@#Z0q;A?q<Nwk%_8p4W(EsXux9xyacQ@3}EEE9_5&#AK3V#WpR4v6!$SNr12Hh@pee_NY(7uswEd^gdw6XV{Y)dxZ>3d6NO82CDLu7N+>2VK>-y7W2(Qqrqx#oDfZY*_>>HcT4Si1?r9NWF#3m*29I)F;6b7(b|<$6dlVd#AG4H5skLApCcvNxg`om=ah-YAdvhqEpFz8>x0$X_o2h|QsGsJ2U7-vqnc7}i|fu<m`SSbgqe8V_p_GG=<N-QhNLv@75}B_-86`~iSW<yXuR@V6z%_`|o6hT!&EDAgglytK0UAdRlA==Fn*ezqoge@OEy!5RMe5xbG_;Ym{cfXQADW7ez$LPvPZRYQ^HS=zZRejHC`C*ZE3ZmT25cBFmCdiUj;A95lv{XM{=r?6xo5YHdJ^UR?a&6b+`&2)Yn#CD0kEo={sI#AA3pFC5|^!knhSoNuO<yu?#U@!nx)1r`d24m>-7<21iSKtDV8pZzLKVzNW_W"
LOG_TRIGGER = 65536
LOG_COLLECTED_BOUND = 163840
PIPE_BOUND = 65536
RAW_BYTES_PER_ROW = 6778
NAMES_PER_PAIR = 2320
ARRAYS_PER_PAIR = 54
PAIR_FIELDS = ("moment", "conditional_ce", "quality", "utility", "macs", "route_mass")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def artifact_budget(pair_count):
    if not 1 <= pair_count <= 4:
        raise ValueError("Only the fixed at-most-four paired shards are allowed")
    terms = {"raw_array_bytes": pair_count * (1000 * RAW_BYTES_PER_ROW + NAMES_PER_PAIR),
             "npy_npz_headers_and_deflate_expansion": pair_count * ARRAYS_PER_PAIR * 3072,
             "all_scientific_diagnostic_and_provenance_json_allowance": 2097152,
             "all_child_logs_allowance": pair_count * 2 * 2 * LOG_COLLECTED_BOUND,
             "outer_zip_headers_and_terminal_receipt_reserve": 131072}
    terms["total_bound_bytes"] = sum(terms.values())
    terms["artifact_limit_bytes"] = 32 * 1024 * 1024
    if terms["total_bound_bytes"] >= terms["artifact_limit_bytes"]:
        raise ValueError("Registered complete-artifact bound exceeds profile")
    return terms


def load_helper(work):
    source = zlib.decompress(base64.b85decode(HELPER_COMPRESSED))
    if digest(source) != HELPER_SHA256:
        raise ValueError("Published operation-helper identity changed")
    path = work / "operation_helper.py"
    path.write_bytes(source)
    spec = importlib.util.spec_from_file_location("published_operation_helper", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.CONFIG = {**CONFIG, "phase": "evaluate", "study": "r2"}
    return module


def checkpoint(work, state, started):
    artifact = Path(CONFIG["artifact_name"])
    temporary = artifact.with_suffix(".pending.zip")
    paths = [path for prefix in ("evidence", "outputs", "logs", "diagnostics")
             for path in sorted((work / prefix).rglob("*")) if path.is_file()]
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_STORED, allowZip64=True) as archive:
        for path in paths:
            archive.write(path, str(path.relative_to(work)))
    if temporary.stat().st_size > CONFIG["budget"]["total_bound_bytes"] - 65536:
        raise AssertionError("Frozen schema/resource bound violated; do not claim collection or completion")
    temporary.replace(artifact)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    state.update({"wall_seconds": time.monotonic() - started,
                  "worker_process_cpu_seconds": time.process_time(),
                  "worker_peak_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "child_cpu_seconds": child.ru_utime + child.ru_stime,
                  "child_peak_rss_platform_units": child.ru_maxrss,
                  "artifact": {"name": artifact.name, "bytes": artifact.stat().st_size,
                               "sha256": digest(artifact.read_bytes())}})
    receipt = Path(CONFIG["receipt_name"])
    pending = receipt.with_suffix(".pending.json")
    payload = json.dumps(state, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if len(payload.encode()) > 65536:
        raise AssertionError("Terminal receipt reserve exceeded")
    pending.write_text(payload)
    pending.replace(receipt)
    print(json.dumps({"phase": state["phase"], "status": state["status"],
                      "completed_pairs": state["completed_pairs"], "artifact_bytes": artifact.stat().st_size}), flush=True)


def run_child(command, log_base, remaining):
    """Preserve all emitted logs; stop the owned process before its pipe budget can grow."""
    log_base.parent.mkdir(parents=True, exist_ok=True)
    pipes = {name: os.pipe() for name in ("stdout", "stderr")}
    for read_fd, _ in pipes.values():
        if fcntl.fcntl(read_fd, fcntl.F_GETPIPE_SZ) > PIPE_BOUND:
            fcntl.fcntl(read_fd, fcntl.F_SETPIPE_SZ, PIPE_BOUND)
        if fcntl.fcntl(read_fd, fcntl.F_GETPIPE_SZ) > PIPE_BOUND:
            raise RuntimeError("Cannot establish predeclared log-pipe bound")
        os.set_blocking(read_fd, False)
    started = time.monotonic()
    process = subprocess.Popen(command, stdout=pipes["stdout"][1], stderr=pipes["stderr"][1],
                               close_fds=True, start_new_session=True)
    for _, write_fd in pipes.values():
        os.close(write_fd)
    selector = selectors.DefaultSelector()
    streams, counts = {}, {"stdout": 0, "stderr": 0}
    reason = None
    for name, (read_fd, _) in pipes.items():
        selector.register(read_fd, selectors.EVENT_READ, name)
        streams[name] = log_base.with_suffix("." + name + ".log").open("xb")
    try:
        while selector.get_map():
            if reason is None and time.monotonic() - started >= remaining:
                reason = "wall_timeout"
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            for key, _ in selector.select(timeout=0.05):
                try:
                    block = os.read(key.fd, 4096)
                except BlockingIOError:
                    continue
                if not block:
                    selector.unregister(key.fd)
                    os.close(key.fd)
                    continue
                name = key.data
                streams[name].write(block)
                counts[name] += len(block)
                if reason is None and counts[name] > LOG_TRIGGER:
                    reason = "log_budget_stop"
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
        status = process.wait()
    finally:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        for key in list(selector.get_map().values()):
            os.close(key.fd)
        selector.close()
        for stream in streams.values():
            stream.close()
    if max(counts.values()) > LOG_COLLECTED_BOUND:
        raise AssertionError("Owned process exceeded proved pipe/log allowance")
    return {"exit_code": 124 if reason == "wall_timeout" else 137 if reason else status,
            "termination_reason": reason, "wall_seconds": time.monotonic() - started,
            "log_bytes": counts, "logs_truncated": False,
            "stdout": str(log_base.with_suffix(".stdout.log")),
            "stderr": str(log_base.with_suffix(".stderr.log"))}


def check_pair(pair_root, expected_identity):
    import numpy as np
    rows = []
    for study, filename, name in (("r2", "EVALUATION_LAW.npz", "original_RN_dynamic"),
                                   ("r3", "JOINT_LAW.npz", "original_RN_dynamic_F32")):
        directory = pair_root / study
        identity = json.loads((directory / "DATA_IDENTITY.json").read_text())
        if identity["arrays"] != expected_identity["arrays"]:
            raise ValueError("Paired scientific input identity differs")
        with np.load(directory / filename, allow_pickle=False) as archive:
            index = archive["names"].tolist().index(name)
            rows.append({key: archive[key][index].copy() for key in PAIR_FIELDS})
    errors = {key: float(np.max(np.abs(rows[0][key] - rows[1][key]))) for key in PAIR_FIELDS}
    if any(not np.isfinite(value) or value > 2e-12 for value in errors.values()):
        raise AssertionError("Same-runtime shared baseline parity failed: " + json.dumps(errors))
    return {"passed": True, "absolute_tolerance": 2e-12, "maximum_absolute_errors": errors,
            "actual_rollouts_compared": False}


def main():
    if CONFIG is None:
        raise ValueError("An unbound paired worker cannot execute")
    if (CONFIG["seed"] not in (1103, 2207, 3301) or CONFIG["group_starts"] not in
            ([0, 1000, 2000, 3000], [4000, 5000, 6000, 7000], [8000, 9000])
            or len(CONFIG["shard_starts"]) != len(set(CONFIG["shard_starts"]))
            or not set(CONFIG["shard_starts"]).issubset(CONFIG["group_starts"])):
        raise ValueError("Unregistered same-runtime pair group")
    budget = artifact_budget(len(CONFIG["shard_starts"]))
    if CONFIG["budget"] != budget:
        raise ValueError("Registered artifact bound changed")
    started = time.monotonic()
    work = Path(CONFIG["work_name"])
    work.mkdir(exist_ok=False)
    state = {"schema": "hepta.ndu.same-runtime-paired-evaluation.v1", "phase": "materializing",
             "seed": CONFIG["seed"], "group_starts": CONFIG["group_starts"],
             "task_pairs": CONFIG["shard_starts"], "previously_completed_pairs": CONFIG.get("previously_completed_pairs", []),
             "completed_pairs": [], "pair_receipts": [], "status": "running", "exit_code": None,
             "publication_record_sha256": CONFIG["files"]["PUBLICATION.json"]["sha256"],
             "expected_data_identity_sha256": CONFIG["files"]["EXPECTED_DATA_IDENTITY.json"]["sha256"],
             "worker_sha256": digest(Path(__file__).read_bytes()), "helper_sha256": HELPER_SHA256,
             "configuration_sha256": digest(json.dumps(CONFIG, sort_keys=True).encode()),
             "budget": budget, "same_runtime_per_pair": True, "scientific_sources_modified": False,
             "raw_mnist_redistributed": False, "mnist_download_attempted": False, "mnist_parse_success": False,
             "resume_receipt_sha256": CONFIG.get("resume_receipt_sha256")}
    write_json(work / "evidence/RUN_CONFIG.json", CONFIG)
    checkpoint(work, state, started)
    try:
        helper = load_helper(work)
        helper.materialize(work)
        context = helper.frozen_context(work)
        state["environment"] = context.r2.environment()
        state["input_preparation_wall_seconds"] = time.monotonic() - started
        write_json(work / "evidence/PRE_DATA_GATE.json", {"passed": True, "both_scientific_gates_passed": True,
                   "publication_record_sha256": state["publication_record_sha256"], "mnist_accessed": False})
        state["phase"] = "published_gate_passed"
        checkpoint(work, state, started)
        state["mnist_download_attempted"] = True
        downloads = context.adapter.fetch_mnist_files(work / "mnist", context.protocol)
        data, identity = context.adapter.mnist_test_from_verified_files(work / "mnist", context.protocol)
        expected = json.loads((work / "EXPECTED_DATA_IDENTITY.json").read_text())
        expected = expected.get("identity", expected)
        if identity["arrays"] != expected["arrays"]:
            raise ValueError("Published shared five-array identity differs")
        observed_check, sigma = context.adapter.corrupt_mnist(data["target"], data["id"])
        if (context.adapter.array_identity(observed_check) != identity["arrays"]["x"]
                or context.adapter.array_identity(sigma) != identity["arrays"]["noise_sigma"]):
            raise ValueError("Diagnostic noise reconstruction differs from shared identity")
        data["noise_sigma"] = sigma
        diagnostic_path = work / "diagnostics_source/output_diagnostics.py"
        diagnostic_spec = importlib.util.spec_from_file_location("frozen_output_diagnostics", diagnostic_path)
        diagnostics = importlib.util.module_from_spec(diagnostic_spec)
        diagnostic_spec.loader.exec_module(diagnostics)
        state["mnist_parse_success"] = True
        write_json(work / "evidence/DATA_ACQUISITION.json", {"downloads": downloads, "identity": identity,
                   "expected_identity_file_sha256": state["expected_data_identity_sha256"]})
        state["phase"] = "evaluating_pairs"
        checkpoint(work, state, started)
        for first in CONFIG["shard_starts"]:
            name = "pair_" + str(first).zfill(5) + "_" + str(first + 1000).zfill(5)
            pair_root = work / "outputs" / name
            pair_record = {"row_start": first, "row_stop": first + 1000, "scientific_runs": {}}
            state["pair_receipts"].append(pair_record)
            for study in ("r2", "r3"):
                remaining = CONFIG["internal_wall_seconds"] - (time.monotonic() - started)
                if remaining < 5:
                    raise TimeoutError("Internal wall budget before next same-runtime scientific run")
                helper.CONFIG["study"] = study
                output = pair_root / study
                result = run_child(helper.scientific_command(work, output, first), work / "logs" / (name + "_" + study), remaining)
                pair_record["scientific_runs"][study] = result
                if result["exit_code"]:
                    raise RuntimeError("Scientific " + name + "/" + study + " exited " + str(result["exit_code"]))
                result["manifest_check"] = helper.checked_result(output, 1000, first)
                diagnostic_started = time.monotonic()
                actual_path = output / "ACTUAL_OUTPUTS.npz"
                descriptive = diagnostics.collect([context.adapter.read_npz(actual_path)],
                    {key: value[first:first + 1000] for key, value in data.items()}, expected_rows=1000)
                descriptive.update({"study": study, "seed": CONFIG["seed"], "row_start": first,
                    "row_stop": first + 1000, "actual_outputs_sha256": digest(actual_path.read_bytes()),
                    "diagnostic_source_sha256": digest(diagnostic_path.read_bytes()),
                    "diagnostic_protocol_sha256": digest((work / "diagnostics_source/DIAGNOSTICS_PROTOCOL.json").read_bytes()),
                    "shared_data_identity_sha256": state["expected_data_identity_sha256"]})
                write_json(work / "diagnostics" / (name + "_" + study + ".json"), descriptive)
                result["diagnostic_wall_seconds"] = time.monotonic() - diagnostic_started
            pair_record["shared_baseline_parity"] = check_pair(pair_root, identity)
            state["completed_pairs"].append(first)
            checkpoint(work, state, started)
        state.update({"phase": "finished", "status": "complete", "exit_code": 0})
    except BaseException as error:
        state.update({"phase": "failed", "status": "partial" if state["completed_pairs"] else "failed",
                      "exit_code": 1, "failure_type": type(error).__name__, "failure_message": str(error)})
        write_json(work / "evidence/FAILED_RUN.json", {"type": type(error).__name__, "message": str(error),
                   "traceback": traceback.format_exc(), "completed_pairs": state["completed_pairs"],
                   "partial_pairs_retained_as_provisional": True, "logs_truncated": False,
                   "resume_rule": "Repeat both studies for each unfinished pair on one later runtime; preserve this attempt."})
    checkpoint(work, state, started)
    return state["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
