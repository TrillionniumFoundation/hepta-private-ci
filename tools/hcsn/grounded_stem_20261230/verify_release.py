"""Verify a research snapshot locally. No checkout mutation or remote calls."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import re
import sys

if __package__:
    from . import VERIFY_TREES, verify_live, check_results, verify_refresh, verify_alias, verify_panels, verify_sparse, desktop_verify, verify_order, verify_related, verify_plastic, verify_ndu, verify_intent, verify_role_intent, plastic_fast_verify, organ_out_verify, organ_loop_verify, intent_ndu
else:
    import VERIFY_TREES, verify_live, check_results, verify_refresh, verify_alias, verify_panels, verify_sparse, desktop_verify, verify_order, verify_related, verify_plastic, verify_ndu, verify_intent, verify_role_intent, plastic_fast_verify, organ_out_verify, organ_loop_verify, intent_ndu

HERE = Path(__file__).resolve().parent
PINNED = {
    "eighteen.sha256": "eacd7500b8100c192df61e7d6a82f349b7ff6057daea2fb69f20fa9c94bf327e",
    "seventeen.sha256": "771d18d01fe1c3c72fb9bb6c5ea79fa6cfadd937fb0a289e00e1e9919d6813eb",
    "sixteen.sha256": "65a1f54a04ef135924e663de84dc6c404b0d0bcf61ba3e0bb83370b4675ff71f",
    "fifteen.sha256": "36186a2312c633c3cbf6f4c9c11f2736ad615de97321021f8d13f81c361cc8e2",
    "fourteen.sha256": "b62ecb514c13e1f973e524dcb8bf887ae7bef2d736d5ed0d1f0a40a45635fbfb",
    "thirteen.sha256": "44d221435e878aadc796a81ed3fb680101faff0b272af815f485608bac9e360e",
    "twelve.sha256": "04e986e55f3a3fab6aa32b77b9ab793d48b62240576846d7c8e74ffdde30f3c5",
    "ALARM_FROZEN.sha256": "c2dde97840d3b0e7efe29df20fca962c0c2ba390bf35a9b2efc9d16fda1b79ac",
    "ALIAS_FROZEN.sha256": "3e7a7bff36c4225c07562c680756991623fdcdfe8249654d06ec88abb37ccf19",
    "ALIAS_TRANSFER_FROZEN.sha256": "4d5cb7e58b52039af34ffe3c623b8438f0929f5213ed3a26158285d51c590dd8",
    "ANDROID_FROZEN.sha256": "0cca1bede86adea8b49c32a0c977ea2c018ef62a34bd82740e431904e5afbc85",
    "AUDIT_NDU.sha256": "9aa8905bc5cf955c8c8390f41ef9fbf858a65edaacff20ec27c464e75577bd33",
    "BILINGUAL_HOLDOUT.sha256": "e6861dcb50591cbd7d4ab6d09c905821ad78776c9b991a8b2ba2ecac96a4c467",
    "BIND_FROZEN.sha256": "ce10c4a390dd9a2a680e0e28a394e6962f2ec328bb7a3d0a7a442e7aecb19c15",
    "BOUND_ACTION_FROZEN.sha256": "c42a58f56ea113c8b9ba782ce27fa74db66d31bdd4ac0bca4450d05b5da4b5fb",
    "BOUND_EVAL_FROZEN.sha256": "0a0ac264421c7f92c493f4c4469dd3f9cea4ad9fbdb64a6f4e41370c867ee4f5",
    "BYTE_LAW_FROZEN.sha256": "78124c783e24edb8e9e672ff54110bfad7353f608797be2d2312f38a17dd46e0",
    "BYTE_POLE_FROZEN.sha256": "9b9357f6ce0318c8642e2f42a8e98f576565730e32e67a9a37d35ad0ad26fecc",
    "DECISION_CF_FROZEN.sha256": "241aa8d1ba50601de7b8b9acb0cfa1cfaee1b243bb8ed539e09666eea129780b",
    "DECISION_CF_RUNNER.sha256": "6555034ecfba19c2721f8135579556106fa6135711ebe24c3556a937d17c8c0c",
    "DESKTOP_EXPAND_FROZEN.sha256": "13506dc5cfaaf3fb01dc903dbef9530f887f6fad72b7e42afa5d209fba57cbef",
    "DESKTOP_EXPAND_RESULTS.sha256": "5cad6e04e0dce4fe27e2b02291f2aab67ad3633db32e0ed42d1da9e394fb346d",
    "EDIT_FROZEN.sha256": "b4b42e86668172775072153ce32461c5de17c6c4f8309fc7b323dc231d8e2748",
    "FROZEN.sha256": "46aa8b1111c1c36ccb614dd93d73e8c94f79ab8ae39b28e1af6a85e22fdbd364",
    "G4_RISK_FROZEN.sha256": "e9146ae5b07c1e0aed2245813496cacf2223ac4ba5f2d9b5a7173f79caaa6ee4",
    "INTENT_FROZEN.sha256": "dbe89b98779d5c91fe1e9e4fdb550463cb7248090bd31381e145e77c0a5f6d95",
    "INTENT_NDU.sha256": "ce5c226e409a8a0ce47c27f6dfcb216b44631fd6d135a922e16bffd7696e009a",
    "INTENT_RESULTS.sha256": "2725c0f8785e8e83a6ac998b9b89a3c8ff9bf9b59b65f10253ff82bb688bb926",
    "INTERRUPT_FROZEN.sha256": "2aedd0fa8aa7e61e83bc5716c4a6cd5a29643366c54aad0bbb5fe0a12c708195",
    "JOINT_FROZEN.sha256": "9d7955d876c978908f15266c84b33db998aa43097a1e8271a3c0a97542af2f11",
    "LANGUAGE_FROZEN.sha256": "c534423cb7942bd5ff79a29e2da0c4441c9b051b7c349d55ffcd877e3ee4a233",
    "LANGUAGE_HOLDOUT.sha256": "3b1f94a39b032b045d7016b1eba7c88240bf3b2ee7181559fff7d978516e1a96",
    "LIVE_FROZEN.sha256": "a238309bfe6fdb23500755950538f09b5384fd278b878b3534b01039445b66a7",
    "MASSIVE_FROZEN.sha256": "a0e7a11683a33f9aa60a0c8518012bfc8641b9e541a5b3f1b61d55c31e6b6c69",
    "MASSIVE_RESULTS.sha256": "dc32e97b9afb67632cba24582bab99143737aa025c9ec1bb864345b07aa9ee3b",
    "ORDER_FROZEN.sha256": "ce200ed9cf43783a761c2a9f21c36c35537434df61947e1940570841b5d7538c",
    "ORGAN_FROZEN.sha256": "ba20260c2ec7a09f9dc749f8997faa345d6251a671b041cfe403679f355c01a1",
    "PEER_FROZEN.sha256": "1b9a1e755b74b10a11d285779d619e6e90d3a90b5183533300476e0501c9cd9f",
    "PEN_MATH_FROZEN.sha256": "d6117349793de919a42bc45d05c8b3d1370c18aaa536c8328f6037160a968d47",
    "PEN_MOTION_FROZEN.sha256": "67a18593e470372b4d9dccb6c5075785b8c536a8fa1577cad406bf1fba2e228e",
    "PEN_MOTION_V2_FROZEN.sha256": "29a10f300bc4f2b6ee14a9e7f4718f4b4e244d58a27bbfddaec95c718d345773",
    "PEN_REPAIR_FROZEN.sha256": "7f2fbe7b8f34020219438d47c98571c57e253d0a95512c624ced6eddb3ad2734",
    "PIXEL_FROZEN.sha256": "8c07f6359faa05b27e6781ed25259e5a9d3fb8541bb4c30ac79ddf356f75a2e1",
    "PLASTIC_RESULTS.sha256": "b83f86d20031b143e916106364eb7241396ad926557aa748dc906d14f8c97512",
    "PRACTICE_FROZEN.sha256": "9e286425a9c973f8d631d7882a536f3e0e1dbd5a30a4a24f8fcfd0efa0722cad",
    "REFUSAL_FROZEN.sha256": "7327effbb357053a987a04f7fb1d4e916fc2e7ad0865f1cd2b2d0f2bdec9b5f5",
    "REFUSAL_RESULTS.sha256": "e43f1d38a6939a4bca14ddc4f6d758bd0842febfe9ad0bd9f4a722e7dc0260a2",
    "REPAIR_FROZEN.sha256": "f05aa4389b0085a4ee1c059424f50048292222ddc2272e474a6130462bdc7b84",
    "ROLE_INTENT_FROZEN.sha256": "8422a86b31ee7f074b44120ba5ac7714456bf04d7f14575476b3be297d8d09cc",
    "ROLE_INTENT_RESULTS.sha256": "4a58812e814aa239fb8036ebb661b65c0e6fdbb063b06361ae83a4670cb04e4a",
    "SEMANTIC_FROZEN.sha256": "df4ebaf7fab9d5c7727a9d37a546d44a234707539873d63dccb09c4c34797c6b",
    "SEMANTIC_RESULTS.sha256": "382926acc2c89e5261b4c93160aa74457fc6dc51cc1f1340e921d1b6cbf0cd0c",
    "SPARSE_FROZEN.sha256": "22d5c66e37737e589599c28e7d7ab461ea87317f766fa346402dde4292207c5c",
    "SPATIAL_FROZEN.sha256": "1ef35df3b7b84acabb1eb121516df0f650953aec723934b06cddbcafceedd664",
    "SPATIAL_HOLDOUT.sha256": "5520bf7c02e4f91aa2577b23738d47338c2f067e878852c8d0afb9c45fbf4e19",
    "TURN_FROZEN.sha256": "c53e6bbcd4b850b8da3bede1be27c2ccde306c79c9803e10f04d5dccc1147959",
    "action_fields.sha256": "28f87d888cd8569ea0285a1d990033c2145081ec809e425ada67f246d9bb969a",
    "alarm_bound.sha256": "6924eacf0d371d48a01bee2df7ab9d3a666ec2cb7eba21883037127106af9127",
    "alarm_release.sha256": "f2e2c7d13621b53016e93f7c4fae0c5e988f33df0f9779107b9e05a8c0796af5",
    "audit_follow.sha256": "9c3ca2327771a60fae5046b9b509c641362b7bdf074ef89841028c076f093a3e",
    "belief_mix.sha256": "9a65d3f566cf6ae23e4992dd67903476e48efc6b38274e5bff2ebd318d3a0ed0",
    "belief_mix_native.sha256": "87e43ba74c0a9baa2a983781ca265231844005bc3877e4d81da6fbec5bab947c",
    "belief_trial.sha256": "c560fc547b61fdc3a026f8f457dbad270af12098c02879f6748c195dbacc0ff0",
    "belief_trial_frozen.sha256": "90bef1c8ef6a8f704a891947b8a6d5f443556c7e326e6fffecd0fa03ca07a5b2",
    "bind_release.sha256": "1decb073b5374b7c5436521c2dcb34d11209e4f53af32b816acfaef3e7080e2a",
    "bitod.sha256": "02ae6edac993297b588588fa70350fc95fa7dce7a304ca53fff85ebdaa53b117",
    "bitod_name.sha256": "bf7d2766e466726b7e6eeed6a04736a166628257ac00b2df2a8a764fc1a09c5b",
    "bitod_name_code.sha256": "253b5c1724db5a1c23a0e5059f11f81112259edc8391d50e93f3a60b89665ebc",
    "booking128.sha256": "8d753073236e8501ecf328b88c77435693733c7547a27421984db53db00f71c2",
    "booking_bound.sha256": "39e6d61a99aacb45bba389038a47e92558f173763e822274bd6373d3e8eca312",
    "booking_desk.sha256": "c7cf599940fc49a034257394c695ede72822876586e5a0eb6170fa0289f964ee",
    "booking_frozen.sha256": "49e5fcedf44646092c1810df18136241cbcf3b71afdc8bf0e956f87e0e045517",
    "booking_kit.sha256": "5c7b209f6c367c1d58a3984c4c2b6ac48eab562c086d34424bc446e042e20abb",
    "booking_mirror.sha256": "1101e6b68fd8d1be835edc3929a4ad95864b92e67c49998154aff6a50b2c56ba",
    "booking_next_desk.sha256": "852de9cd54b446a235b06d8a69070640478a87475a3b29a4e4c4bebce95e6d27",
    "booking_next_lock.sha256": "754aae78c3e38ad9c4223fa3f02cb0ddefe4cddeffcccec826e9f3cd369dbede",
    "booking_next_results.sha256": "6a6ab4f1edb49ef303d0db2b0ad256c3a3deec8c2da0685ea93a749137a15a11",
    "booking_recovery.sha256": "650906b175f1e3d5c3803bac0a2c1f8111957dc9e4dc53dcc3decd81f6432de3",
    "booking_register.sha256": "fc856a44592b4239aef3febe23d854d08bcc895b40c8ff2f55c32a61824ebb50",
    "booking_regression.sha256": "6463edc8398c972266983ca94f4a511108435f70da7252dee3b747658fdf226c",
    "booking_role.sha256": "997026bd428360bd3e6bcfed475512ec125fb2693dad076e2703f0025383fcad",
    "booking_ticket.sha256": "404d9fb80c8f4c41b9bdcd1986b1be8bdc028a3d96aea7e0e772fe213169d5e4",
    "booking_train_replay.sha256": "00798b0043020da1de6e29b3e394772ecc5e34dbf64471b5f8220d52ca253c6d",
    "booking_valid1.sha256": "988788db53d79668ed909eab3c314b65b8a9994334e70d6d9b5f065e6fe90a69",
    "budget_batches.sha256": "03c6e7a9fba77f5cd589f22b903a7ed376066910c2a06fad13d0d192c4e0ce46",
    "budget_cross.sha256": "21d0bf57f0870e16e8132c48e3b590dbda47a6712f0aac6f1576b535e284f97d",
    "budget_dual.sha256": "e01dc97ba2db902c35a62db3fb7dd5116abb1dc204fdf7c278cd719c7be71d88",
    "budget_gate.sha256": "00a5116b8f51f062e079bbc3e2cef32fab5cb2099527fb9bb8076d1166a7e166",
    "budget_measured.sha256": "cd7b902f243ad86f99698d95603edf3f68c461d53a9458236e99f802b1b5a8fe",
    "budget_plan.sha256": "b2b186aac4038fe866536d848c9ce3075daa3e0b1f69bb1da6a7310327fc973a",
    "budget_results.sha256": "7627b623b0103fc03cd01b47caeac791d63fdbbd475db40ba6e26cdc4189a5ba",
    "calendar_lab.sha256": "7ef8b010851e8cf610d3ab785f006525dc772979007a86e1c6b3f2bfe3ac8d4d",
    "carrier_bound.sha256": "05429d2576fcc1b9f722c93179b75e5c0220a73b245d6dd8b8a5e3c1c448cd24",
    "decision_port_sources.sha256": "5a00ed6b9449f39512883b6e31ce4c373e8f569322cc52d357b3f014e769bfed",
    "delay_bound.sha256": "7cc6f9382a87ecf53302eaadfc04d8f7a1e38d4f53baa1bfd1f59803cbc2e8e6",
    "delta97.sha256": "b07689ae2275a37b13d6b95e403731a1ae425ed4a7d40479ef6c2e08331099e6",
    "depth.sha256": "a9a4f8c52008e50fa2d83ae7af67864eb694b5ed15061ff012b5ceabbd10fe7d",
    "depth_bound.sha256": "507e995da52c49b81e108db0b40964d3dcaccd5901bd2c865b5fd0b896cd1141",
    "depth_delay.sha256": "129d169f3f7506b412a199dfd1a56261edc9d674a091b7e3791fd574fbc6e2b5",
    "depth_register.sha256": "66af267e8cbb5a49ba0f3e2cf6d5866c25facfff05fc1de9c7a82a0f05370cec",
    "district_frozen.sha256": "8b0ade4471ba28e91b89e011e13f262defe55a8b48c8b39e90418c6faf6f08a6",
    "district_hosts.sha256": "8871a7696c317dac0381eba84e343c09233329208f7ce258789b790eb5c80ca5",
    "district_results.sha256": "4d08a322ad8d7275a064e75b889d499a1037d5955332dc3ae6ddae2ca09bcdd6",
    "doc2_bank.sha256": "6f5063fa422a77296935821b83fa61597212bbac9ce8836be8412e6158143d2e",
    "doc2_ece.sha256": "9c8c24708047c4a77bbfcf8818b8bbdd84153ed4971b32d4dc427412ca3e5dd8",
    "doc2_plan.sha256": "0d17ed860e48248b71ec7103dfb441dfab80d8866df7e6682bb82487ef3b8ec7",
    "doc2_results.sha256": "38d31c3c289917eebefcca4b687f3e4be793cbe22ccc974840911fb43905bca8",
    "dogo_calibration.sha256": "e5248c77b2db375d6522e495d780e312c0424d44e7033434a8d73fd80e564d86",
    "dogo_frozen.sha256": "dc67633591a70962cd8f0e0ca443a7c5057f714166cb26839a8f1cbdbd865920",
    "dogo_physical.sha256": "534ea22f28d78620ab5c24bf5ddbd98a8b02f9310f909af663b4797581d89aba",
    "dogo_results.sha256": "905298c793f49f86a53c78a64de8a54179635f4a294c10648dc51cd62bb81263",
    "duet_frozen.sha256": "5490a87b8e4a402b027281e8942abbc0769e92bbb96e958375d123c921277d82",
    "eight.sha256": "ec43cd8c621b3820230d34690443ae5d0b94c27f07520b2abc0a7348acfa1556",
    "eleven.sha256": "ed66543be30ff99e276d94d28b6e83547fb4263d44d9909a222b2a2e4b1082fc",
    "frozen_math.sha256": "2f3675139ce3b45e3870046902ab622e79f79f210928028eaf31e63d29637778",
    "glyph_match.sha256": "99fe71878518920ec04175c29c601c7782f74d7204bd03c2203bfa776a28e987",
    "group_risk_gsc_frozen.sha256": "2092604900ce1c6211f508ff658e010b50ccc95c26943bec2f8a538b5e16f0bd",
    "hia-vm-sources.sha256": "36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48",
    "hia_child.sha256": "a124f630f4ef9f4fe56917c3ef310d8a779b4b77d98aeaf1b39ae778689050dc",
    "hia_compare.sha256": "c8a13595530ed88bb2a203c8b9b14261f09f93ff99d2235390bb48879809f6e3",
    "hia_draft.sha256": "f936fa8e107f2f01f3280b6605edc0732f84a0840a81827604c70f221fc687a0",
    "hia_field.sha256": "1514c20639dda122346ea2137a6e0144d20c9533cb85a77af73eb7d77cf1d173",
    "hia_generation.sha256": "7c6a021565253a1147cd6f6569aca6f55d87d9e0afcd7696ddb87e7a77e57c85",
    "hia_joint.sha256": "cd9e5e4f412cd9cf96d0c2ab1eda6cfa87dd22a6827d3f9e5bc4bf364a6dc816",
    "hia_readout.sha256": "1b063dc7767b0912f240ed861fc40a2b8fe47d7ad048fbb3f35901468861655c",
    "hia_readout_ids.sha256": "c183f00b0124c14560a120c60677bf0ee044ecd042678f4e2999d5504ced568d",
    "hia_stack.sha256": "b8481e1c4ac4c1e9763b7a430448d4861594017633a086d4bbf39ec26cbf7e79",
    "hia_turn.sha256": "f04119c9044998a0408d607cc001070439feb94d152abfaab5a90c6880299798",
    "hia_v11_sources.sha256": "110f993f33aafa85cc1108ee44204253820cf668ed65288ff9e7857d5607054f",
    "hia_wide.sha256": "be2060f1f6cf4a4184cc2cd59fde0f13d65f80eb874fc20e50bf09af6ced5b01",
    "human_digit_frozen.sha256": "0bf0b9703fcb1a768ed25567de307e1fb161e2b4851d341d7be5591a320c6a51",
    "human_digit_hold.sha256": "9353944c74399424d461ac899650149dae87787e653435a6d66c854e9ed5a0f4",
    "intake_lab.sha256": "6f64a4cf8fee40acd8e8b8651917e360aa1c29582f68e50d582f23a6af507ea8",
    "inventory_extended.sha256": "18a0130a2beb58a84be78296a6dadeee3f3eff0c0bb2dd5bac3bee7ab7d6d34c",
    "joint_adapter.sha256": "632653472d7cab2eaaf22c31f55676e9ded8d1822debdc391a2d48697cbe86b3",
    "joint_physical.sha256": "9a5aebcc7a51068c8db547810ccc209368af9b97026a26c475f0a6340b684341",
    "joint_select.sha256": "cb775e2bbc9394973ed2c45bc7a635ab3d8d3884043a019a8e3103dda692e8c5",
    "joint_typed.sha256": "4746fc6421880049fd2da1b7c713c81bc830c21afee314e8b894dfa27703d9e0",
    "knowledge_attention.sha256": "8644cf83cbd6fe1e31cb28c050430a7722a8c53b8120a3ff0a6749f3d2c7eacf",
    "knowledge_frozen.sha256": "573b90aa4b34ffbf69be4c489d7c81ad95e9b45d91e769f5fa0f60c879ab847b",
    "knowledge_physical.sha256": "92971c48fd4b115456bae2478c0a36b518ea15a86bd52bb807aebf8be9d2ae60",
    "knowledge_reach.sha256": "c585f99767be2c0bc0d30621e1df1743c58036dd0087c7b0c03581347254510c",
    "knowledge_reverse.sha256": "ac1a556532a5a7ef862b7f1439b6534e0f1b56055ecf4f84a80fc7e36ddfae4e",
    "knowledge_typed.sha256": "f69db7aa9798a65a2bff1b57f84a56fa4c2aae4d572caa345c8d200f1eb7a041",
    "lag1.sha256": "527428b549a473f23edc7fa4750a6f3c2b5aaa0d0e8c5819f82ef3ae98dbc6ae",
    "late_optic.sha256": "a31d949fd84233d46514c05c63fd95609b844b74d940d0aba733471e355dbbfa",
    "late_pred.sha256": "7fee65965fd562a08d9724d18efee9d23125030375110ce713a88f4f4aa0c18e",
    "lifetime_frozen.sha256": "d19bd8e176f983b7019fd6d35b9f73532a9ffd5315e9df5fea687c4aa8da9dbe",
    "lifetime_mix.sha256": "0f9b89a2999f7cdc846ab3aa02ab119a453e502d288059939f90fa06d51930cb",
    "lifetime_results.sha256": "9990692a789a4b5e699cfadf4fbeb5afc9ac528c4d9b669e50c8ef83853cab7d",
    "main_delta.sha256": "5964f8b34569f894c4d5ff1a3ef70642cb3499910e22af572c294ef55351de33",
    "margin_frozen.sha256": "76e32aee628719cf8e11acf36c59d5733d29f47c86fdf5ac6eb2b3717df4a1fb",
    "meta_hybrid.sha256": "e1bb0ec4a483f5007e7f9e1ab4688e1a7c6e3c5cae956be6ee077a3087feef50",
    "meta_ja_plan.sha256": "7008569eb9b2d9724b8e31009d44072b0eff20b3f42036ab881d345fe54dc2b6",
    "meta_ja_results.sha256": "31b3ceaa77a2ab237cde3837be8a736fdf3afa809e11e8340e044c0d7530f75d",
    "meta_physical.sha256": "69f9547b31c5791e1c45456ab2e3bf5fd412bf6f4486d2ac928adc001c240491",
    "meta_routes.sha256": "81260f5900829cd20961cc58f9273b98eef2b0835c48d436135d717f7bae7972",
    "mobile_alarm.sha256": "23df0bc223a70d5975693ea543017fc4fa43338082988daaad56885891dc69eb",
    "mobile_alarm_bridge.sha256": "4242067a0b46c1c9678880c4ffa936705e30998a4b69e794717d12d9ca4a559b",
    "mobile_alarm_run.sha256": "1359fd4d7bb01fdbedbaa261a426b72450e6d0f449b75bca0a7d51c253690350",
    "mobile_next_frozen.sha256": "928e3033eed159d64bf1f5e07d5210766c8b48223750ef19855e94efcbb4e9e8",
    "mobile_next_nl_frozen.sha256": "a47aae19a15cc5193c72cdb4bd72ef59264c2e480bfe4e4c14a3d45eaa9fb508",
    "mobile_next_nl_results.sha256": "58ef07df58f6b091dbba98e94d9d66cef6fe25cd6844c548b1468eabac7cfc10",
    "mobile_next_nlx_frozen.sha256": "66a64ac9efbb15287a9d53f8de500d0becb91939baec645fd14b494a065e80f9",
    "mobile_next_nlx_results.sha256": "2762e2927884bad6f2e76de65ce88254d65be1b5386e3cf15b50663332f5fea5",
    "mobile_next_quantity_frozen.sha256": "1b2f37c8a1d6b45e84920cd6eacfb12f3c7189db2f1c8c33e595b7dd7872e00c",
    "mobile_next_quantity_results.sha256": "c6468ed1323195d54b9b71b15d9be7387f7b7afadfd605b14cdb890b345b5c78",
    "mobile_next_results.sha256": "b0117bc910f5cb5cd389326f151f0cbca04bdead0fac1eeb538d44f4f9fddc70",
    "mobile_scope.sha256": "3d69e9411cfcb1a09d1ae26c94cd9111210f2ab1fcdd3959859fcc7d592be494",
    "morph_frozen.sha256": "f71ecbfe87f2ffa2b115f30870ae2a6ca8b28f5304160afe93b22f9d92bd5236",
    "mw.sha256": "ade06daacc853438fe310a4bf7a8fa5d113ffc7e57405908fd2579be2b310077",
    "nine.sha256": "70105e67dfab7824d12fcfd73220ad8cb3eb6b82e528398c98bed6aff9bbce7a",
    "nine_frozen.sha256": "838ca1ac2e791b94c78ee620df869f18213f679a2f5f0d28655a053a8a8f249c",
    "noise_read.sha256": "f121eae3a17b2fff786bee0dd0a3ba5117aae81b65dcb45c6c23f99120241406",
    "optical_frozen.sha256": "dcc14b2cf43561b77ed2bf57e3b8dbb8aebeba55cff4d78f40c42ead93119e4c",
    "organ_loop_frozen.sha256": "eef4846477a9b704f315e9ad983e7d9e3e9f636fde56a825b659d2c64e322795",
    "organ_loop_results.sha256": "c37d80de9fa7daa2e6c43b0113bb4a86db31eb79db7310a286a31567cd1042a1",
    "organ_out_frozen.sha256": "8f1b9cb341b880e119086ec0faf4bb800f8f0f13e11bc7722ca3ff9653883077",
    "organ_out_results.sha256": "764f325d08923e5ff6092cad21cb7e67405688d256141fc7b155af3b9a73349d",
    "packet_distance.sha256": "832a39dfb7389afe047dcc709691fa1f4e90a11dabc4115cee2a941c1e811e64",
    "packet_distance_confidence.sha256": "331cdd523577188563c1b9672b816fbcd9fb7c14c2f0c56b55f436769312a797",
    "packet_distance_sync.sha256": "cba8755debcc0fa7d7a3f19ece4842bc0d491357ffb56e12600f67da66b46637",
    "packet_physical.sha256": "3474341bf07c303ed3ecec68d42c6496e6e47916b8bfdc4c4ba586ca6daaf20b",
    "peer_release.sha256": "73efcc5ac25923e03291b58acbd3deb96b8b0536d27f8bc68b164fecaee46107",
    "pen_frozen.sha256": "3e4024d7eab3c6e6ae79c7f5860686276f85c5ca9d6e4f524add204cbf3df97b",
    "plastic_fast.sha256": "c82a46a277583c7a11b0387c004c8be5065588aa3c592eb544fc40bf8994b6ec",
    "plastic_v3.sha256": "8dc21f323c5fdd9717ad276fa9304563b35c07864752ebbe448893650b27940a",
    "plastic_v4.sha256": "830dc74d7090985944fc719aaf951866fe7479f8943f05269b82829140a1ce5c",
    "plastic_v5.sha256": "d4544791e1627e5429d3c6809170bf22907752e6cb6bfcd5e41655443d1685bd",
    "plastic_v5b.sha256": "1ee49251aa3967b5a829cb3e7ec5bbfea03c1441dbce53fb48e4ea95973c9524",
    "predictor_lab.sha256": "c96008edeb8066066c1bc2f2e56ffb69b42a0a4efdd9e4d0e80cdd7aafa0d2ad",
    "predictor_revision.sha256": "2806b0b6fb5e813be488538efbf3f5cd30bc985ed436410fe187bbfaadbacefb",
    "predictor_revision_main.sha256": "8687d1abb369d7acce9aa638367bc05ba07b581e5cfbcdf8c7dab127cf2e4303",
    "progress_frozen.sha256": "bfc15532f6491e3eb10a57b3c9cd1346e1b794db0751eed18283bb3ab39350af",
    "progress_group.sha256": "02e27cc52d4ee776f6696d3b578a5185d0b4ca0e3d65ee629942475ea0348e76",
    "progress_physical.sha256": "7b7e46e7b37096037cdc6b220c40d9316fff6c50b37f438dd327d04641c42da7",
    "progress_repeat.sha256": "d76ec9d83e81f0ffc13b1ee54ad5e7451f66bd21dae9b03b76aa9fcfab0c841f",
    "progress_results.sha256": "c269fb406b6da63e61352e06cbf622ff8a7c977f6d39b1063083a56acc4129ed",
    "progress_select_frozen.sha256": "9aed66a0703af83682c02573faf62b3b6a1428b9438810519429fa94ad73d675",
    "progress_select_results.sha256": "a11c0b6f1260d85412c07da55bf82317708aa774109fa8be4f89b942b78eb9be",
    "progress_step.sha256": "57c7c356973e241b74055f27c6194631ea2b69cbd459984e03d9dfe71f38592e",
    "progress_utility.sha256": "2dfe0056789ac877edff571aa639180ee0252d8fd70df233f4092529d083dc7a",
    "pulse_shift_frozen.sha256": "593ab439796c777d2775f75dbecce317d80ac65cbe5f9d5c3cd5d8833a0a695f",
    "receipt_audio.sha256": "132e5a7945c3e952bc2898e45bb93bf374e917f0a3c038edff51f5412fe8511b",
    "receipt_frozen.sha256": "ffb68a5b651cc7325e036eaa07b243e230514c6b8316917144d5337724667745",
    "receipt_physical.sha256": "5ecbcc234aea9fa0fb924e53d6f25827ca0e08a9f6661d3373ccb6124167600a",
    "receipt_results.sha256": "fa374707bd3821867f853ee01abe460f98d7362f5bf3d7e35d2d7f3c27e2769e",
    "regional.sha256": "381b81a95f4c5c07798fc32b5b7acbda02acb665c200d671c2c34f5f3402fff3",
    "regional_media.sha256": "fd997927d53eb1d44f2e3b33b407791f531a01795641011d2679f77913b2a495",
    "regional_mobile.sha256": "d5a61c3e8fc44a99a5fc74d2dc4cdba2aee51590d6d1c2e8e2102eac60bb4c7d",
    "regional_ui.sha256": "497e12dc88e312df547b9a2d885be6dc74b2d5338189171680e5b48b29d451cf",
    "regret_lab.sha256": "8a60cd9580669da8b0431b17bed7588b74115d77a6dd58bba3c0f1e2a6994b4f",
    "revision_join.sha256": "aa448d45cfc5fef317e0164f24fae05cffeeb3737a27f5cd411db180d7d9d30b",
    "role_audit_sources.sha256": "d38b2b98a3a138254df77d6894f9596c13f66989d1a9762c79a7ca044cb0bfb8",
    "scope_frozen.sha256": "1b98bac5fe9294162b0e372955a60ce2eb8c924adba31d20da12e87b83448bf5",
    "scope_results.sha256": "40b38bc56e5961a825000c1e6fbee7c929645ed5f02d9d6d3079015cfa171612",
    "seqtest.sha256": "6c223deb2264f1398113c495b056883353eefa9e4166e2489953306ade8db224",
    "seven.sha256": "68db467c01030d66181d8c85d27789e2db19118184020757116ff6175379dd2c",
    "sgd_audit.sha256": "c1fd531f6be42c913cc095539c99a6bf4d084e6758c55f53805e0dbf7e1daf08",
    "sgd_frozen.sha256": "839366df01a5651dac50a0880fe270d766c4bd4c9fed9e358a4f8f298e01f0ef",
    "speech_gate_frozen.sha256": "049f513b15a0f0269539cff8103c27b1abbb1b30c960338e88e1ce8ec93d91d0",
    "star_attribution.sha256": "b7c483ab6616ae8bb906ea057c631ec7cc36e5d58b538923617fb3a37742895c",
    "star_bank.sha256": "66d35317708001f3df86086422929ce29e7b177544cabbd8e579c674ff6161b1",
    "star_initial.sha256": "67cfdfac4a4eb96f7631f409a9f9ea4a4c1690990cc6c118d1f3105817f8a0ed",
    "star_isolated.sha256": "120833d825ff6859b16a16c1891650c479b9a73796dfc149da52f5cf2641be35",
    "star_levels.sha256": "bcbc4c35350e950252dc31b552a55028cb5c2686b15994da316d5bb60613315c",
    "star_plan.sha256": "ac7b3e993551cdcd5dd01f7fd43bdc04301ef8938d0aef6855d2ce71718a01fd",
    "star_results.sha256": "8852101d52a33fcc2ea738f5e99821a141ef16aabb47fe3d0811023f75b1964b",
    "star_stage.sha256": "508db41b20884fbd546be09dfd40c547e626c2188b7a62089c8b5312fe27393c",
    "ten.sha256": "d526f0390c7674ee41c2e4b5511f5f4e73f18177cacb030ca8aad983caec31c7",
    "transfer_delta.sha256": "f2752ae1de101f78461a21a5d471127fc28f2435817efcc85129fb64cf5565fd",
    "turn_calendar.sha256": "e3355ccb55564a0a6d38033fd0f130da290e74dfbcaa54e5378c3ff1d213d60c",
    "turn_dev.sha256": "033c043731e9dfda5f06c64748d48625b61585caa5536cedef89344a8b9d1d9d",
    "turn_hold.sha256": "e691a216484b7099b5ca20efcb59b790195460381ac0030182db8a4d4c40d7d4",
    "turn_outcomes.sha256": "f6959469ab6ee0d384e6c2a21af25c6f3fda9bc359e15d731c0dceef5ad29ca1",
    "turn_patch.sha256": "0f34ab9376d8cf717ffe311c445d4f21ec7d47d56aa8a5094af4d3d15960ff6a",
    "turn_resolution.sha256": "4d44889f02b0cf46d406bf8db9f729f46d3b639ddf1f6b755b872822b788c33d",
    "typed_clock.sha256": "d3e940aac7397fb7fcff824f55f1018ecc5cf78ca085b9581f999ec2cda65ef4",
    "unittest_inventory.sha256": "ad589621d305e3cfa3ce370cb0879fbb7f38fe5f39d4adf2cb09e67946398d32",
    "unknown_lab.sha256": "749e235797f50b35705d3dbe194bdf28e58c656333dc4b954be7f2dea3b23d17",
    "utter_frozen.sha256": "daf047f130829e837a0009bdc979649ceb773c6b17b2e862b69d3c60060752ed",
    "venue_edits.sha256": "4c922055526e0e307ebdfd3f8f76416e9a76502d80c6d1af438eaf97d7067045",
    "venue_frozen.sha256": "e8e8dcca667f8dfad36a6e123b649273f8f580275744dd913d0c6edc2363a38b",
    "venue_test.sha256": "cb2675ab71120d18603c6b1d804fd3b5866747ec102078ed940be168506b6fe0",
    "visible_calc.sha256": "082ffe70dbace4d8f0ef0fb008baffc6d07ab31c6f0fd7698a536a0fd474e60b",
    "voice_frozen.sha256": "5c917c5badd61f4b659af8a7431c9c6c3b8bced6e4b48f467c280b76603decc9",
    "vowel_frozen.sha256": "c34e7b7007cf026af0423878cf62496aeb2635b33c2e121b5b6041ff6db772dc",
    "witness_bounds.sha256": "db30fc51def2347c6e6d97d84e7caf1abd47727546fd31c3773d1214e0158ef2"
}
EXTERNAL = {"hia-vm-sources.sha256":"vm", "hia_v11_sources.sha256":"v11",
            "role_audit_sources.sha256":"roles", "mw.sha256":"miniwob",
            "decision_port_sources.sha256":"decision", "frozen_math.sha256":"math",
            "predictor_revision_main.sha256":"predictor_main"}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_manifest(path, root):
    names = set()
    for row in path.read_text(encoding="utf8").splitlines():
        expected, name = row.split()
        require(name not in names and re.fullmatch("[0-9a-f]{64}", expected), str(path))
        names.add(name)
        if root == HERE and Path(name).parent in {Path("parent"),Path("act")}:
            actual = root/Path(name).name
        elif name == "theta_memory/memory.py" and root == HERE:
            actual = HERE.parent/"theta_memory_20261229"/"memory.py"
        elif root == HERE and name in {"../programmed_stem_20261230/stem.py",
                                         "../programmed_stem_20261230/hia_theta.py"}:
            actual = root/name
        else:
            actual = (root/name).resolve()
            require(actual.is_relative_to(root.resolve()), "outside source root")
        require(digest(actual) == expected, f"changed {name} from {path.name}")
    require(names, "empty manifest")
    return len(names)


def load(name):
    return json.loads((HERE/name).read_bytes())


def verify_counts():
    a, o = load("android_results.json"), load("organ_results.json")
    require(a["freeze"] == PINNED["ANDROID_FROZEN.sha256"], "android snapshot")
    require(o["freeze"] == PINNED["ORGAN_FROZEN.sha256"], "organ snapshot")
    require(a["device_actions"] == o["external_actions"] == 0, "external effect")
    for key in ("steps", "tasks"):
        require(a["total"][key] == sum(s["counts"][key] for s in a["summaries"]), key)
    require(a["output_sha"]["compact"] == a["output_sha"]["direct"], "direct output")
    for arm, r in a["arms"].items():
        require(r["steps"] == a["total"]["steps"] == r["joint"]+r["wrong_proposal"]+r["abstain"], arm)
        for key in ("steps", "joint", "joint10", "abstain", "wrong_proposal", "verb"):
            require(r[key] == sum(s[arm][key] for s in a["by_type"].values()), arm+"."+key)
        if arm != "compact":
            for table, field in (("paired_steps", "joint"), ("paired_tasks", "perfect")):
                pair = a[table][arm]
                require(pair["compact_only"]-pair["other_only"] ==
                        a["arms"]["compact"][field]-r[field], table)
    for arm, report in o["paired"].items():
        r = report["overall"]
        keys = ("correct", "wrong", "no_click")
        require(sum(r[k] for k in keys) == o["events"] and r["mismatch_plan"] == 0, arm)
        require(r["correct"]/(r["correct"]+r["wrong"]) == report["accuracy_on_click"], arm)
        for k in keys:
            require(r[k] == sum(v.get(k, 0) for v in report["by_true"]) ==
                    sum(v.get(k, 0) for v in report["by_sound"].values()), arm+"."+k)


def verify(roots):
    require(sys.flags.optimize == 0, "source verifiers require assertions")
    # Predictor sources live at repository root, separate from the historical role tree.
    roots = dict(roots, predictor_main=roots.get("predictor_main") or HERE.parents[2])
    for name, expected in PINNED.items():
        require(digest(HERE/name) == expected, "manifest changed "+name)
    counts = {}
    skipped = []
    for path in sorted(HERE.glob("*.sha256")):
        source = EXTERNAL.get(path.name)
        if source and not roots.get(source):
            skipped.append(path.name)
            continue
        counts[path.name] = verify_manifest(path, roots[source] if source else HERE)
    VERIFY_TREES.verify()
    require(verify_related.verify()==16438,"related coverage")
    sys.path.insert(0,str(HERE))
    try:
        import verify_delta97,turn_dev_check,turn_pairs,verify_seven,venue_decision
        require(verify_seven.verify()["ordered_edits"]==9,"seven-hour trace")
        require(venue_decision.run()==load("venue_decision.json"),"first BiToD test decision")
        require(verify_delta97.verify()==dict(all=16727,novel=244,hcsn=33,theta=5,pft=0),"later main")
        require(turn_dev_check.verify()==dict(dev=196,probe=10,passed=False),"dev first")
        require(turn_pairs.synthetic()==load("turn_pairs.json")["late"],"blind case order")
        for split in ("dev","test"):
            record,turn_counts=turn_pairs.at(split)
            pairs=load("turn_pairs.json")[split]
            for k,a in pairs["vs"].items():
                require(a["win"]-a["loss"]==turn_counts["theta"]["exact_target_turn"]-turn_counts[k]["exact_target_turn"],"turn delta")
        import mobile_alarm_bridge_verify as bridge
        p=(HERE/"turn_late_theta.json").read_bytes()
        ref=(HERE/"turn_late_blind.jsonl").read_bytes()
        outcome=bridge.verify(ref,p,load("mobile_alarm_run_trace.json"))
        expected=load("mobile_alarm_run_checks.json")
        require(outcome=={k:v for k,v in expected.items() if k not in {"mutations_rejected","trace_sha256"}} and
                expected["trace_sha256"]==digest(HERE/"mobile_alarm_run_trace.json") and
                expected["permit_sha256"]==digest(HERE/"mobile_alarm_run_permits.json"),"device replay")
    finally:
        sys.path.pop(0)
    verify_order.verify()
    verify_plastic.verify()
    require(verify_ndu.verify()==16483, "new main delta")
    verify_intent.verify()
    verify_role_intent.verify()
    require(intent_ndu.run()==load("intent_ndu_results.json"),"NDU intervals")
    require(verify_intent.negative_controls()==verify_role_intent.negative()==6,"language controls")
    require(plastic_fast_verify.verify()["checked"]==32 and len(plastic_fast_verify.verify_untraced())==2,
            "immutable snapshots")
    organ_out_verify.sources()
    organ_loop_verify.lock()
    out,loop=load("organ_out_results.json"),load("organ_loop_results.json")
    organ_out_verify.check(out)
    organ_loop_verify.verify(loop)
    require(organ_out_verify.negative(out)==organ_loop_verify.controls(loop)==6,"organ controls")
    # The published desktop adapters use sibling imports.
    sys.path.insert(0,str(HERE))
    try:
        import semantic_verify as sem, refusal_verify as veto
        sem.sources()
        old, new = load("semantic_seen.json"),load("semantic_fresh.json")
        sem.verify(old,[sem.OLD,sem.NEW])
        sem.verify(new,[sem.FINAL])
        require(old["physical"]==new["physical"] and old["relations_digest"]==new["relations_digest"],"semantic change")
        require(sem.negative_checks(new)==5,"semantic controls")
        veto.check_source()
        old,new = load("refusal_seen.json"), load("refusal_fresh.json")
        veto.verify(old,veto.FINAL)
        veto.verify(new,veto.NEW)
        require(old["physical"]==new["physical"] and veto.tests(new)==4,"veto checks")
    finally:
        sys.path.pop(0)
    # Published arithmetic and role traces. Imports are confined to local research code.
    sys.path.insert(0,str(HERE))
    try:
        import verify_massive, verify_peer, verify_bind, verify_alarm, alarm_bound
        import hia_readout_verify, hia_readout_ids_verify
        import mobile_next_verify as views, mobile_next_nl_review as first
        import mobile_next_nlx_eval as second, mobile_next_nlx_risk as impact
        require(verify_massive.verify()["n"]==2974 and verify_massive.negative()==6,"four languages")
        require(verify_peer.verify()==dict(commits=11,passed=False) and verify_peer.negative()==8,"peer edits")
        require(verify_bind.verify()==[[4,0,1],46056,False,False] and verify_bind.negative()==8,"task transfer")
        require(verify_alarm.verify()==dict(transfer=False,specialist=False) and verify_alarm.negative()==7,
                "external sources")
        require(alarm_bound.run()==load("alarm_bound.json"),"policy ceiling")
        v9=hia_readout_verify.audit(load("hia_readout_results.json"),load("hia_readout_controls.json"))
        ids=hia_readout_ids_verify.audit(load("hia_readout_ids_results.json"))
        require(v9["rows"]==ids["rows"]==46056 and ids["weights"]==58920 and v9["scores"]==2763360,
                "sixty-class VM")
        data=load("mobile_next_results.json")
        require(views.verify(data)["plans"]==30 and views.negatives(data)==6,"Android controls")
        def materials(prefix):
            return ((HERE/(prefix+"_predictions.json")).read_bytes(),(HERE/(prefix+"_blind.jsonl")).read_bytes(),
                    load(prefix+"_scores.json"))
        p,t,y=materials("mobile_next_nl")
        require(first.review(p,t,y)==load("mobile_next_nl_checks.json"),"original mobile scoring")
        p,t,y=materials("mobile_next_nlx")
        require(second.evaluate(p,t,y["prediction_sha256"],y["reference_sha256"])==y,"second mobile scoring")
        # The sensitivity report uses numeric case IDs as JSON object keys.
        require(json.loads(json.dumps(impact.risk(p,t),allow_nan=False))==load("mobile_next_nlx_risk.json"),"mobile collision")
        summary=load("unittest_summary.json")
        manifest=HERE/"unittest_inventory.tsv"
        ids=[line.split("\t") for line in manifest.read_text().splitlines()[1:]]
        require(digest(manifest)==summary["inventory_sha256"] and summary["passed"]==len(ids)==
                len({item[1] for item in ids})==449 and all(item[2]=="ok" for item in ids),"test list")
    finally:
        sys.path.pop(0)
    verify_refresh.verify()
    require(verify_alias.verify()["words"] == 142, "incorrect lexical archive")
    verify_panels.verify()
    verify_sparse.verify()
    desktop_verify.check_sources()
    for key,shard in (("desktop_seen.json",desktop_verify.OLD),("desktop_fresh.json",desktop_verify.NEW)):
        desktop_verify.verify(load(key),shard)
    require(check_results.verify() == load("checked.json"), "web summaries")
    verify_live.verify()
    verify_counts()
    for link in re.findall(r"\]\(([^)]+)\)", (HERE/"README.md").read_text(encoding="utf8")):
        if not link.startswith(("http://", "https://", "#")):
            require((HERE/link.split("#")[0]).is_file(), "bad link "+link)
    return dict(pinned_manifests=len(PINNED), checked_manifests=len(counts),
                checked_entries=sum(counts.values()), external_entries_skipped=skipped,
                new_manifests=sorted(set(counts)-set(PINNED)))


if __name__ == "__main__":
    parser = ArgumentParser()
    for name in EXTERNAL.values():
        parser.add_argument("--"+name, type=Path)
    print(json.dumps(verify(vars(parser.parse_args())), indent=2, sort_keys=True))
