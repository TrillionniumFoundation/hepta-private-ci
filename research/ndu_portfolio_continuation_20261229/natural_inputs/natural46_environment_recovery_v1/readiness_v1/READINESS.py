import hashlib,json,os,resource,selectors,signal,stat,subprocess,sys,time
from pathlib import Path
C=json.loads('{"environment_expected":{"cuda":null,"executable":"/home/qian-qi/.local/share/ndu-natural-residual-env-ca8ebade3ce1-v2/bin/python","model_forwards":0,"model_instances":0,"numpy":"2.3.5","numpy_file":"/home/qian-qi/.cache/uv/archive-v0/eyh179b1n3fuujha6ccb6iwx/numpy/__init__.py","prefix":"/home/qian-qi/.local/share/ndu-natural-residual-env-ca8ebade3ce1-v2","python":"3.12.3 (main, Aug 31 2026, 10:18:26) [GCC 13.3.0]","scipy":"1.17.0","scipy_file":"/home/qian-qi/.cache/uv/archive-v0/wz2kznfrdpzr0kjw9663iqqa/scipy/__init__.py","scipy_special_file":"/home/qian-qi/.cache/uv/archive-v0/wz2kznfrdpzr0kjw9663iqqa/scipy/special/__init__.py","torch":"2.9.1+cpu","torch_file":"/home/qian-qi/.cache/uv/archive-v0/yuknjcqyixzwrsvckt5osyyq/torch/__init__.py","torch_threads":1,"training_calls":0},"environment_rows":[{"bytes":8020928,"owner_required":false,"path":"/usr/bin/python3.12","sha256":"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"},{"bytes":223,"owner_required":false,"path":"/home/qian-qi/.local/share/ndu-natural-residual-env-ca8ebade3ce1-v2/pyvenv.cfg","sha256":"13af43b3cdc922e3fba8fd7543bf6a9e20a60a1171d7ef72adb86a2ed22e4a21"},{"bytes":263,"owner_required":false,"path":"/home/qian-qi/.local/share/ndu-natural-residual-env-ca8ebade3ce1-v2/lib/python3.12/site-packages/00_frozen_dependency_roots.pth","sha256":"8999151f467733b36b8e682d9eeb12ed106a022aa6bc3a6cdd87216293d4b40e"},{"bytes":25919,"owner_required":false,"path":"/home/qian-qi/.cache/uv/archive-v0/eyh179b1n3fuujha6ccb6iwx/numpy/__init__.py","sha256":"93924ac4b793328947dfd9eb9355e54eccdfd26a92c8dd52188aed2e52c7eb38"},{"bytes":4063,"owner_required":false,"path":"/home/qian-qi/.cache/uv/archive-v0/wz2kznfrdpzr0kjw9663iqqa/scipy/__init__.py","sha256":"335bc6e0a9909dc7534f9569a3685a92dc8001cb8c63a6da4c239849ff02d4d0"},{"bytes":31817,"owner_required":false,"path":"/home/qian-qi/.cache/uv/archive-v0/wz2kznfrdpzr0kjw9663iqqa/scipy/special/__init__.py","sha256":"31c74ccca8f9f6d8dce1960d50b9df7eb3acab2e6a5f69327a9823b92200fe56"},{"bytes":102969,"owner_required":false,"path":"/home/qian-qi/.cache/uv/archive-v0/yuknjcqyixzwrsvckt5osyyq/torch/__init__.py","sha256":"3caf7f40140ede2465bde40b9003af10cbbc8f7bcf436fa1de026471daa1b288"},{"bytes":138,"owner_required":false,"path":"/home/qian-qi/.cache/uv/archive-v0/wz2kznfrdpzr0kjw9663iqqa/scipy-1.17.0.dist-info/WHEEL","sha256":"ac90a994678616346852fc495a154e351832198199a0e921c9e8f4b372b28e82"},{"bytes":62142,"owner_required":false,"path":"/home/qian-qi/.cache/uv/archive-v0/wz2kznfrdpzr0kjw9663iqqa/scipy-1.17.0.dist-info/METADATA","sha256":"6a5fbbbd6ccb4bedd34782730dd78cb840429a82e2f69e55390af1b51bf7999b"},{"bytes":4742,"owner_required":false,"path":"/home/qian-qi/.local/share/ndu-natural-residual-env-ca8ebade3ce1-v2/ENVIRONMENT_RECEIPT_V2.json","sha256":"d17d269e5bc0df431e57e80caba3487d4f2b3c36907b42ac73a63b61ec5aeb06"},{"bytes":10808937,"owner_required":false,"path":"/home/qian-qi/.cache/uv/archive-v0/eyh179b1n3fuujha6ccb6iwx/numpy/_core/_multiarray_umath.cpython-312-x86_64-linux-gnu.so","sha256":"ba96467ae494babaf7c3458b09cc03c4200c2e10010860d80e452ffb8b01c8cd"},{"bytes":1532001,"owner_required":false,"path":"/home/qian-qi/.cache/uv/archive-v0/wz2kznfrdpzr0kjw9663iqqa/scipy/special/_ufuncs.cpython-312-x86_64-linux-gnu.so","sha256":"a57b55e4910a6d7155d7b6d35395b3ac3521ba5a44edf84becfde8f7ae56d3b7"},{"bytes":1654984,"owner_required":false,"path":"/home/qian-qi/.cache/uv/archive-v0/wz2kznfrdpzr0kjw9663iqqa/scipy/special/_special_ufuncs.cpython-312-x86_64-linux-gnu.so","sha256":"6dfa3fcabac8d89d15df4f005b667741841dd9054713bbca93267f5249d2fb57"},{"bytes":25137,"owner_required":false,"path":"/home/qian-qi/.cache/uv/archive-v0/yuknjcqyixzwrsvckt5osyyq/torch/_C.cpython-312-x86_64-linux-gnu.so","sha256":"2a4e075c33f292a709006fe69bca669e681351fad1fcddd7c957fcf96362d1a8"}],"historical_report_blob":"7f9d363416055c9d4a9be56290a0bec6fcdfec5f","import_command":["/home/qian-qi/.local/share/ndu-natural-residual-env-ca8ebade3ce1-v2/bin/python","-B","-I","-c","import sys,json,numpy,scipy,scipy.special,torch; print(json.dumps({\'python\':sys.version,\'executable\':sys.executable,\'prefix\':sys.prefix,\'numpy\':numpy.__version__,\'numpy_file\':numpy.__file__,\'scipy\':scipy.__version__,\'scipy_file\':scipy.__file__,\'scipy_special_file\':scipy.special.__file__,\'torch\':str(torch.__version__),\'torch_file\':torch.__file__,\'torch_threads\':torch.get_num_threads(),\'cuda\':torch.version.cuda,\'model_instances\':0,\'model_forwards\':0,\'training_calls\':0},sort_keys=True),flush=True)"],"known_directories":["/home/qian-qi/.local/share/ndu-natural-residual-transport-ca8ebade3ce1-v1","/home/qian-qi/.local/share/ndu-natural-residual-env-ca8ebade3ce1-v2","/home/qian-qi/.local/share/hcsn-probability-r2-20261230-v1","/home/qian-qi/.local/share/ndu-natural-residual-actual-ca8ebade3ce1-v1","/home/qian-qi/.local/share/ndu-natural-residual-launch-ca8ebade3ce1-v1"],"limits":{"affinity_cpu":0,"cpu_seconds":30,"file_bytes":16777216,"h_memory_bytes":2147483648,"h_seconds":60,"import_seconds":25,"import_stream_bytes_each":65536,"metadata_seconds":45,"per_process_as_bytes":17179869184,"stdout_bytes":262144,"total_read_bytes":67108864},"metadata_request_id":"ndu-natural46-rog-readiness-ca8ebade3ce1-v1","minimum_free_bytes":536870912,"mode":"READ_ONLY_METADATA_NO_AUTH_INSTALL_NO_MODEL_NO_SCIENCE","old_scientific_key":"ndu-natural-residual-two-seed-rog-ca8ebade3ce1-v1","old_scientific_key_remains_revoked":true,"old_scientific_request":"ndu-natural-residual-two-seed-ca8ebade3ce1-v1","parent_sources":{"identity_mechanism":"4fbc3c0f552433713fc5dd5dea64c6a1f7865f2f","import_mechanism":"4342350f864b53ebe762192c1dcdd78129131a6d"},"private_rows":[{"bytes":720350,"path":"/home/qian-qi/.local/share/hcsn-probability-r2-20261230-v1/legacy_private.zip","role":"legacy_archive","sha256":"8668461a54ef227cfb2d61c7715dbd0e3c12faef758dff5f73222c63ebcdb3a6"},{"bytes":174311,"path":"/home/qian-qi/.local/share/hcsn-probability-r2-20261230-v1/alice.txt","role":"book","sha256":"01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e"},{"bytes":648,"path":"/home/qian-qi/.local/share/ndu-natural-residual-transport-ca8ebade3ce1-v1/BINDING_PRIVATE_V1.json","role":"old_binding","sha256":"ffbcdafddd516971c1cdaea89973c34e6b865ecf76fe69632f36a94f244e2810"},{"bytes":1835,"path":"/home/qian-qi/.local/share/ndu-natural-residual-transport-ca8ebade3ce1-v1/EXECUTION_AUTHORIZATION_V1.json","role":"negative_AUTH","sha256":"419faabec765683065964287d9e8f92d8fd90adbf12e6eb22ffcee30b73bbcf0"}],"schema":"hepta.natural46.rog-readiness-input.v1","source_packet_blob":"f54e387b3f2962c38a29e7704af9e4714d98c01a","source_root":"/home/qian-qi/.local/share/ndu-natural-residual-transport-ca8ebade3ce1-v1","source_rows":[{"bytes":9845,"git_blob":"f89aebab8cc1e08557e766e382a19126a500fa90","path":"BUILD_RUN.py","sha256":"5f75daaa3392fc72b43ec0f98efb2bdfce84d70f0bc4d02da3cfc73294b08ed1"},{"bytes":10833,"git_blob":"2684bb5916462feb5baaed727cbe3974e5c31cde","path":"ORCHESTRATE_ONCE.js","sha256":"064b30d900931a65df85cdc343a26dcf97c00288fc7a5c952e944a8eb346960a"},{"bytes":4204,"git_blob":"6fb59101d1ff7ff9131476be138495e80cad8f00","path":"RUN_PROTOCOL_V1_ZH.md","sha256":"186ea0b340b77ebb010f4bb1bcc6366641e6e721f61dca2d9fe0be5bff083d33"},{"bytes":3934,"git_blob":"a1ac3eaffa317ea1d1776d107948c2e0b8caa061","path":"basis/ENVIRONMENT_BINDING_V2.json","sha256":"1a724ebced7935be35769702296af46c03bc4e3bf6a44fc12e09921bb85774e0"},{"bytes":18310,"git_blob":"7ce50b37a1557931bec71e3f5ccad4780459eec3","path":"basis/MATERIALIZATION_RECEIPT_V1.json","sha256":"a5a813e25477ac9e9d4816513c9c03f258ae3830bb77c1e72cd77d598d386096"},{"bytes":4924,"git_blob":"43953d7a18602c8836589b3dd2468b505a814b0e","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/corpus.py","sha256":"62eddb7af667ad14783b1a55980739dfb5e336128d7ecf241d21435043fa2285"},{"bytes":21152,"git_blob":"ae9701e0f1666f9f36f06c667b082bf0a03288af","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/AUTHOR_SOURCE_REVIEW_V1.json","sha256":"01cc373b528b10a78b2ba76c31ce0664bac5f0447d412c3ad91cda912fffc288"},{"bytes":74443,"git_blob":"0573f06444254cdddf7b7a8fdffa4157b3aa7452","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/BEFORE_AFTER_V1.json","sha256":"7f8fcdb24719da7cd86a9bc1546e521dfc0512e4e562ba6417c227d85c944e8a"},{"bytes":309,"git_blob":"1e7198380b78f3472d36e46b5b4025737d0edd91","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/BINDING_TEMPLATE_V1.json","sha256":"ade18123376da638adf006b840bc76bdad1fed63775c27091e3c49d12ea65cc9"},{"bytes":9950,"git_blob":"acb63d08e31ad987a059e98e4513c64d14106266","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/METHOD_AND_SCOPE_V1_ZH.md","sha256":"a506aea3b1766e5bcc9202a9eb48be9f02448bfa59a4e79a75ab6c8862efab58"},{"bytes":6432,"git_blob":"a24713ff353cc27a94000736ace0478f01846308","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/PRE_RUN_PROTOCOL_V1_ZH.md","sha256":"a59c83bc628457811eedabf7572c5ea5ea5da130f66564a017a787608a2c44d3"},{"bytes":1683,"git_blob":"8902224e8456dd2a7952e8c8394351a17c001f50","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/PUBLIC_OUTPUTS_V1.json","sha256":"6ad4d0823cb1050fcec604d7d395de21dc43ff3ef90cb0ef6ae9b62e9ba09239"},{"bytes":1448,"git_blob":"9c7ced5b6ca2057e550143c83e908a059f73d61d","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/REFERENCES_V1.json","sha256":"79ecb26ec8f237a75a6e60ae2ae49fb1a079551c73a6bf96869a824eb2fc8912"},{"bytes":15076,"git_blob":"0d6192b9afb85eb08f12e75bef0adde29ea91623","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/SOURCE_FREEZE_V1.json","sha256":"964dea20672209d45e0fdc85cc92540b22d64d50589eac3f161ed4189eadf131"},{"bytes":7669,"git_blob":"6bd582727abc2d2ea7a5757cd340ab685b72d0fd","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/SOURCE_LAYOUT_V1.json","sha256":"c1e73cf9435363b56b8f1c47ec795e90eaa13b9cba15b31fa83d2fe1de1cbd91"},{"bytes":69,"git_blob":"b9af8960acba544b829a9d35025ef2ad4df11f01","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/__init__.py","sha256":"04ba985bed0410cf188f78d6cf67b408ad333eb8b4effca9bf18d000ce34d492"},{"bytes":22519,"git_blob":"faa57cc0db48123e1011f1eb47692cd3bbbcfc3a","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/basis/AGENTS.md","sha256":"c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480"},{"bytes":8638,"git_blob":"a1be185d37aed8464d7f69e224f87d57fd2da2f2","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/basis/GENERAL_NATURAL_DATA_REVIEW_V1.json","sha256":"f1ab59462fdc4dd05bf8ac5bdc3f6ef5811142e42cb30aff25f8c50ae1f0ba67"},{"bytes":6181,"git_blob":"793b549b31f9298c1628e8c1d2858d919ea322e3","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/basis/GENERAL_ZERO_RESIDUAL_DESCENT_V1_ZH.md","sha256":"9b626bf6fdf4d44e84c4b98ae2814f92ef6e58c8251e6b26fb46a0150c5b1751"},{"bytes":14605,"git_blob":"e855fc644a6a0667782a8488b1a81cde2daf9005","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/basis/ORIGINAL_INTEGRATED_RUN.py","sha256":"75131f860f2eca1c03eeb11607af1d86a842e339cc9a8f6e3a9ed597a4d3bf6c"},{"bytes":2072,"git_blob":"bf617e8631f8a943f20ca486fec11582689c9612","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/basis/ORIGINAL_PRIVATE_ARCHIVE_INTEGRITY.json","sha256":"bf02b4e3d9a7a96e1bb2932c3337ad4913c36d658b2c97df78c9751d9508697e"},{"bytes":6596,"git_blob":"b095d7e3fd01c4e495f017de91863dc9bff55f20","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/basis/ORIGINAL_RECOVERY_SUPPORT.py","sha256":"541fab1a427c81dbe82672f8f157e8cca769350c0a3fba5b2b1276fe2b80bb07"},{"bytes":19622,"git_blob":"dbe051566756a48d5945e7512345b18bd965829a","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/basis/RESIDUAL15_COHORT1_ROOT_LOSS_V1.json","sha256":"b5d8e5bdf90231fca8133abf7fd014f06398d04676e59dccd5683aa064c250d4"},{"bytes":8622,"git_blob":"5c79e2b3de1354dfe303beb27837d82dbedc36ee","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/basis/RESIDUAL15_COHORT1_RUNTIME_TRANSFER_GAP_V1.json","sha256":"e805c1d33f934c73169ff02999b66b9cd3dc4139330ebaf7215bc3c97fb25741"},{"bytes":3826,"git_blob":"805712e4a2ede77256a60badf29c5af8b5b0e3a1","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/basis/RESIDUAL15_COHORT2_ROOT_COMPLETION_REVIEW_V1.json","sha256":"27a12f4539cc37dfa62af74650a64fff6ee22c8a353f1e562b206b9655b7819c"},{"bytes":4314,"git_blob":"01cec14f5ac12fba22cda407427a8f007aea02c4","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/basis/RESIDUAL15_ROOT_ACTUAL_REVIEW_V1.json","sha256":"bc7bdcb1315f1fc62483605f8ebd18cff7a12f339ee3ca71f7628d171fb63d1d"},{"bytes":65825,"git_blob":"419213b63e439cf95ffee4486fddf711d5de6447","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/basis/RESIDUAL15_SOURCE_FINAL9_PACKET_V2.json","sha256":"c291bb19a7b0d740c2374c6f1a532daa7b87ceeab65dd3c681daad02b61af245"},{"bytes":10027,"git_blob":"661213d8ebf07fd91937eab9ce1e07a66bc5ee32","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/natural_contract.py","sha256":"baa2a80c9b6e43f35dc94cbbf0b24a6af2294698c63aaec95464f6a1522e910d"},{"bytes":6800,"git_blob":"1bda25073c3887b76760a866339f41bad076315a","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/natural_evaluation.py","sha256":"eed34ebf3520bd3df15fc8a555398b6a0681b729b51ea10f9e7d2f8a74eb3ed8"},{"bytes":11235,"git_blob":"efbc9ecad24b5b69f2c8076674883177291ac72e","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/natural_features.py","sha256":"aa4e20d8be4f850dd0b289135b20674906dcb7c5586ba8e5806f8e8a241c353e"},{"bytes":4565,"git_blob":"38d827470de2d3dc4f8985673fb3b787187ac75a","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/natural_inputs.py","sha256":"d270f4522c88e25abc424f789e28988635e18ceda40b1218fc40530563ed1ec5"},{"bytes":8408,"git_blob":"2e8a51b842d1ba6f13b85e1f7c21033575a6eaca","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/natural_io.py","sha256":"f32212dad661d88d509704f3766128f4a6d882630531320b05d50a2e2d429822"},{"bytes":3998,"git_blob":"8402745dd806ea2518abc933d6cdf56a49d7bd0e","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/natural_training.py","sha256":"f00920d3211cfe454ce48b2862622feb27c951a10e9ce2b1d727f5a3d7183425"},{"bytes":20249,"git_blob":"b3f2b661bd31dc60b2bcddb1c7fb70d5a64bf369","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/patches/01_BASE_CONTRACT_AND_RETENTION.patch","sha256":"937357ab9d9f8e20e96f2c89ba9d9a864a6df89ca97fa964167ad6f1918e2d4c"},{"bytes":16996,"git_blob":"6296993ec9b51ee7b1504c44f164a3207b45e262","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/patches/02_ORIGINAL_INPUTS_AND_FEATURES.patch","sha256":"3e9d631badcea20266a7be07e4d3b6261e9c9f58d88b5aef12431512d701948a"},{"bytes":11908,"git_blob":"0a9d64bbf51a4ebbf1d79cf7273c4e791f050a50","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/patches/03_FIT_AND_VALIDATION_SELECTION.patch","sha256":"fa923fdf018ad254e624f4c7227c1351ecdeb53aa535209167284a3f84edebd5"},{"bytes":15490,"git_blob":"373081ee13f06f2584ba13b4ed1a7b68e1bb3830","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/patches/04_FINITE_ENTRY_AND_ACCOUNTING.patch","sha256":"790835596fe0ea47d3b0618f7a1d7a648ce6964f5c61d2cf8ddbf21969ff19f9"},{"bytes":14773,"git_blob":"20ab13ba84617fdc49af67291a5da59cf0f68160","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_natural_v1/run_natural.py","sha256":"0e3103bf9a24ed7ae42e940d8c2b916d8b7e52c682945b9a119e5bb6903f7640"},{"bytes":6229,"git_blob":"101f83e381ab01eb8b34fd22aaa16c311194151e","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_v1/METHOD_ZH.md","sha256":"ce00659edd7275312c35a20a303f557b91148927cd1a7f5d6b33a48e843b2ea0"},{"bytes":3729,"git_blob":"68b8b7b0b487d1377626c9bd953e1ff214403cf7","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_v1/PRE_RUN_PROTOCOL_ZH.md","sha256":"d84e8acfd91b5af2cb7806ceb3f771e78e79b22927a0544a3c0902593c96c99d"},{"bytes":11493,"git_blob":"3910d80d7f3ee7f0c64517a764c893dac2131336","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_v1/convex_residual_head.py","sha256":"ff23601bd9a2f43fdca2381593a2c9eae6d51ad4b4ad80d63fcef4551b7a3493"},{"bytes":6777,"git_blob":"567b26288159a4a4728ed2d0958f4fd8775a9089","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_v1/qualification_support.py","sha256":"23681efe8a5f0fd87bdb0c6bff562e35370a50854916983ba54f310d1f762c05"},{"bytes":11696,"git_blob":"67c4c06f3ecbaea0c71b06d7b89f92aa9c39a635","path":"science/research/ndu_portfolio_continuation_20261229/natural_inputs/hcsn_categorical_residual_readout_v1/qualify_residual_head.py","sha256":"553dfb8256047699da75217f68c02701bc5bda002abf5da732e80002cda68b5f"},{"bytes":11926,"git_blob":"509a4811d9f6ac9b96ef8933e82bd8ad6045f040","path":"science/tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py","sha256":"1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6"},{"bytes":3032,"git_blob":"3ad1e14da0d8ed0fafde1c54ad4e205d10408132","path":"science/tools/hcsn/hx_opposed_20261229/model.py","sha256":"85124fc421ab388e5e14336a5a4be2d81eeb9759904915334debd692b40c8a99"},{"bytes":7743,"git_blob":"e5b51df43b62437990803d17732fc302db7724a2","path":"science/tools/hcsn/hx_renewal_20261229/model.py","sha256":"8401fcc3379d07ad098cc1c9d8ee3964285e0df01e9546024c9b262287c7ce49"},{"bytes":3263,"git_blob":"dbaf63d4df0f3d2715f9ca4134f3395694012248","path":"science/tools/hcsn/integrated_operator_20261229_r2/metrics.py","sha256":"717f4b0fa06ec7946a28194196453486648b956494656637b3c4930006e38e44"},{"bytes":9759,"git_blob":"91637a2891732695fad9aef0a2187a16f4976c4f","path":"science/tools/hcsn/integrated_operator_20261229_r2/model.py","sha256":"ea541d6f86582b2484487cbc3326b5262bb4c95228a4d1313e95214715c9d239"},{"bytes":6318,"git_blob":"2faed2071f1a38e21528f4ca77d952941825aaf5","path":"science/tools/hcsn/renewal_risk_20261229/model.py","sha256":"70c25323f95c5befa5a5ba13ee00797b4e243f27b93f02d61187ca7019c7f4ce"},{"bytes":13747,"git_blob":"b65e4ad9439284301ed2e1b6d898b758874d5517","path":"science/tools/hcsn/theta_memory_20261229/memory.py","sha256":"e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b"},{"bytes":7130,"git_blob":"da657b41854b7a69cb48e432234a4a27bd949eca","path":"science/tools/parameter_field/observable_readout.py","sha256":"9781cfd4c316bdbbf7148be2c65e3351c85c43008bcc58fe9f053ae7c2f18487"},{"bytes":5916,"git_blob":"da8d0451b90ad4895cacb4386ee0d79c1696f596","path":"transport/CAPTURE_ONCE.py","sha256":"5da267fc6a50236378cfdf374ca1dbe7b6d6dcdf5e14f3a077809cefbc281013"},{"bytes":7524,"git_blob":"be0e82078814667e7feb7ba764068e63ecfe2e1a","path":"transport/LAUNCH_ONCE.py","sha256":"84f092ced44b2eb32085044e53e89db620386137000ac2aafdd506c394455ae3"},{"bytes":3798,"git_blob":"f2c9a791c840d29db2b4cc89cf433c61d24185f0","path":"transport/RECEIVE_ARCHIVE_BATCH.py","sha256":"4c2eb2a03640623c8092f95d7d6529290a3a13a77dc6a1691cf9b1684f7b379b"},{"bytes":5833,"git_blob":"fed09e4e7d84d566e3f1d34e567ef88bbf2e3f30","path":"transport/actions_io.py","sha256":"6385e03de8bad5a80b522133eedebf9f1d59e39299d9ad32fa66ecf642e1aba2"},{"bytes":8486,"git_blob":"c36ddb13781bb884aa4ebc0f56a321d308fd4cba","path":"transport/archive_delivery.py","sha256":"356b4b87f0613a90dc5f36ad396186a2989b9a07e60cd6f53ea64f66df32cc14"},{"bytes":10622,"git_blob":"4d631fc1e7190986d2f28c96ec6970544e095f9e","path":"transport/completion_supervisor.py","sha256":"acb21fda4d9f7b9c8bc6ab4ef8d1224dc808c6b61f2ebb364002a450e9841048"},{"bytes":13960,"git_blob":"2ff73bfe9aeeb8dd64868007989eb4303533a3ce","path":"transport/result_checks.py","sha256":"cd6b3a792cd445cf8770c31e281fd3366b0328115328b5e9b1ea08966b73d3c0"},{"bytes":8847,"git_blob":"344634592a05e30081db639775dbbb8377559c00","path":"transport/route_support.py","sha256":"ed7e43cdad9ca981530b429845d2c7c9e0b7e95ec079cc78e580346fa1d006c1"},{"bytes":1900,"git_blob":"5d1f857ffcd6b7c15dae2258bdb77a8284237f2a","path":"transport/science_child.py","sha256":"a6a933e05493de477607c2baa70de0eae62530688835246f9609400433ae21e8"},{"bytes":185,"git_blob":"95792f0b6bbb093dc61acc9b60553c4b08ba51f0","path":"transport/transport_limits.py","sha256":"dc2030706c946372dc71193bbbe098eef8a44e482553f3ed00a85305793af103"},{"bytes":4970,"git_blob":"45f0b3cb7d1a34edd075212a52470b88aae8af0d","path":"BUILD_RECEIPT_V1.json","sha256":"38bd0e7fb74ff4fcc3d255681fc1916c4f53990b998e8dca8f8b9bed2bb5eeee"},{"bytes":1165,"git_blob":"01140d9112f2a8023ac865e6435c6a96f0a02710","path":"ROG_INVOCATION_V1.json","sha256":"3ae64b342a74b92ccfdd25d5a2890e9f578ecd6fdb0f4521bca0554948a336f8"},{"bytes":8146,"git_blob":"2c72f88514242c0b48bb22ccd125e411b0a17bd0","path":"RUN_V1.json","sha256":"9f6023ac1097b9f61d83eba9d1b68b405ec72fd572ff582e9054cfa5bc5ea3d6"},{"bytes":18490,"git_blob":"b0ba492fe227194dbe8a8f1eafef8e2d3436d3b0","path":"SOURCE_FREEZE_V1.json","sha256":"42d489f8d071f83270014a86ea04d7e4f6511c7bebfd7e2a51dafb78ad33e908"}],"space_paths":["/home/qian-qi/.local/share","/home/qian-qi/.local/share/ndu-natural-residual-transport-ca8ebade3ce1-v1","/home/qian-qi/.local/share/ndu-natural-residual-env-ca8ebade3ce1-v2"]}')
START=time.monotonic()
LIMIT=C["limits"]
OUT={"schema":"hepta.natural46.rog-readiness.v1","request_id":C["metadata_request_id"],
     "old_scientific_key_remains_revoked":True,"historical_report_blob":C["historical_report_blob"],
     "science_submissions":0,"candidate_calls":0,"model_instances":0,"model_forwards":0,
     "training_calls":0,"provider_calls":0,"authorization_writes":0,"filesystem_writes_requested":0,
     "imports_submitted":0,"first_error":None,"secondary_errors":[]}
READ_BYTES=0
PROC=None
def error(label,exc):
    row={"label":label,"type":type(exc).__name__,"message":str(exc)[:1024],
         "errno":getattr(exc,"errno",None)}
    if OUT["first_error"] is None:OUT["first_error"]=row
    elif len(OUT["secondary_errors"])<256:OUT["secondary_errors"].append(row)
def deadline(*unused):raise TimeoutError("READINESS_45_SECONDS")
def check_time():
    if time.monotonic()-START>=LIMIT["metadata_seconds"]:deadline()
def attempt(label,fn):
    check_time()
    try:return fn()
    except (TimeoutError,KeyboardInterrupt,SystemExit):raise
    except BaseException as exc:error(label,exc);return None
def read_bytes(path,cap):
    global READ_BYTES
    check_time()
    p=Path(path)
    if p.resolve(strict=True)!=p or p.is_symlink():raise ValueError("SYMLINK_OR_NONCANONICAL")
    fd=None
    try:
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:raise ValueError("REGULAR_SINGLE_LINK_REQUIRED")
        if before.st_size>cap or READ_BYTES+before.st_size>LIMIT["total_read_bytes"]:raise ValueError("READ_CAP")
        data=bytearray()
        while True:
            block=os.read(fd,min(65536,cap+1-len(data)))
            if not block:break
            data.extend(block)
            if len(data)>cap:raise ValueError("FILE_CAP")
        after=os.fstat(fd)
        fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
        if any(getattr(before,k)!=getattr(after,k) for k in fields) or len(data)!=before.st_size:raise ValueError("READ_CHANGED")
        READ_BYTES+=len(data)
        return bytes(data),before
    finally:
        if fd is not None:
            try:os.close(fd)
            except BaseException as exc:error("read_close:"+str(path),exc)
def pin(row,relative=False):
    path=C["source_root"]+"/"+row["path"] if relative else row["path"]
    data,s=read_bytes(path,LIMIT["file_bytes"])
    got={"path":row["path"],"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
         "git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest(),
         "uid":s.st_uid,"mode":stat.S_IMODE(s.st_mode),"device":s.st_dev,"inode":s.st_ino,
         "mtime_ns":s.st_mtime_ns,"ctime_ns":s.st_ctime_ns}
    exact=got["bytes"]==row["bytes"] and got["sha256"]==row["sha256"]
    if "git_blob" in row:exact=exact and got["git_blob"]==row["git_blob"]
    got["exact"]=exact;got["owner_matches"]=s.st_uid==os.geteuid()
    if not exact:error("identity:"+path,ValueError("PIN_MISMATCH"))
    if not got["owner_matches"] and row.get("owner_required",True):error("owner:"+path,ValueError("UID_MISMATCH"))
    if row.get("role")=="negative_AUTH":
        got["authorized"]=json.loads(data)["authorized"]
        if got["authorized"] is not False:raise ValueError("NEGATIVE_AUTH_REQUIRED")
    return got
def rows(label,items,relative=False):
    result=[]
    for r in items:
        value=attempt(label+":"+r["path"],lambda r=r:pin(r,relative))
        result.append(value if value is not None else {"path":r["path"],"exact":False,"read_failed":True})
    return result
def small_text(path,cap=65536):
    with open(path,"rb") as f:data=f.read(cap+1)
    if len(data)>cap:raise ValueError("SYSTEM_METADATA_CAP")
    return data.decode("utf-8","strict")
def system_snapshot():
    cgroup=small_text("/proc/self/cgroup",8192)
    entries=[line.split(":",2) for line in cgroup.splitlines()]
    own=[row[2] for row in entries if row[:2]==["0",""]]
    cg={}
    if len(own)==1:
        parts=Path(own[0]).parts
        if ".." in parts:raise ValueError("CGROUP_PATH")
        directory=Path("/sys/fs/cgroup").joinpath(*parts[1:])
        for name in ("memory.max","memory.current","memory.events","cpu.max","pids.current"):
            value=attempt("own_cgroup:"+name,lambda name=name:small_text(directory/name,4096))
            cg[name]=value
    mem={}
    for line in small_text("/proc/meminfo").splitlines():
        name,value=line.split(":",1)
        if name in ("MemTotal","MemAvailable","SwapTotal","SwapFree"):mem[name]=value.strip()
    spaces=[]
    for path in C["space_paths"]:
        try:
            v=os.statvfs(path);free=v.f_bavail*v.f_frsize
            spaces.append({"path":path,"device":os.stat(path).st_dev,"free_bytes":free,
                           "minimum_free_bytes":C["minimum_free_bytes"],"space_gate":free>=C["minimum_free_bytes"]})
            if free<C["minimum_free_bytes"]:error("space:"+path,ValueError("FREE_BELOW_FROZEN_512_MIB"))
        except BaseException as exc:error("space:"+path,exc);spaces.append({"path":path,"available":False})
    return {"pid":os.getpid(),"uid":os.geteuid(),"python":sys.version,"executable":sys.executable,
            "real_executable":str(Path(sys.executable).resolve(strict=True)),"uname":list(os.uname()),
            "affinity":sorted(os.sched_getaffinity(0)),"rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "cgroup_self":cgroup,"own_cgroup_files":cg,"memory":mem,"space":spaces}
def directory_observation(path):
    try:s=os.lstat(path)
    except FileNotFoundError:return {"path":path,"exists":False,"not_proof_of_no_prior_effect":True}
    return {"path":path,"exists":True,"is_directory":stat.S_ISDIR(s.st_mode),
            "symlink":stat.S_ISLNK(s.st_mode),"uid":s.st_uid,"mode":stat.S_IMODE(s.st_mode)}
def import_versions():
    global PROC
    cmd=C["import_command"]
    OUT["imports_submitted"]=1
    PROC=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,close_fds=True)
    sel=selectors.DefaultSelector();streams={"stdout":bytearray(),"stderr":bytearray()}
    try:
        for name,stream in (("stdout",PROC.stdout),("stderr",PROC.stderr)):
            os.set_blocking(stream.fileno(),False);sel.register(stream,selectors.EVENT_READ,name)
        end=time.monotonic()+LIMIT["import_seconds"]
        while sel.get_map() or PROC.poll() is None:
            check_time()
            if time.monotonic()>=end:raise TimeoutError("IMPORT_25_SECONDS")
            for key,event in sel.select(min(0.1,max(0,end-time.monotonic()))):
                data=os.read(key.fileobj.fileno(),min(65536,LIMIT["import_stream_bytes_each"]+1-len(streams[key.data])))
                if not data:sel.unregister(key.fileobj);continue
                streams[key.data].extend(data)
                if len(streams[key.data])>LIMIT["import_stream_bytes_each"]:raise ValueError("IMPORT_STREAM_CAP")
        code=PROC.wait(timeout=1)
        value={"command":cmd,"exit_code":code,"stdout":bytes(streams["stdout"]).decode("utf-8","strict"),
               "stderr":bytes(streams["stderr"]).decode("utf-8","strict"),"complete_streams":True}
        OUT["import_result"]=value
        if code!=0:raise ValueError("IMPORT_NONZERO")
        parsed=json.loads(value["stdout"]);value["parsed"]=parsed
        value["expected_version_fields_equal"]=parsed==C["environment_expected"]
        if not value["expected_version_fields_equal"]:raise ValueError("IMPORTED_ENVIRONMENT_CHANGED")
        try:os.waitpid(-1,os.WNOHANG)
        except ChildProcessError:value["ECHILD"]=True
        else:raise ValueError("UNREAPED_IMPORT_CHILD")
    finally:
        if PROC is not None and PROC.poll() is None:
            try:PROC.kill();PROC.wait(timeout=2)
            except BaseException as exc:error("import_cleanup",exc)
        if "import_result" not in OUT:
            OUT["import_result"]={"command":cmd,"exit_code":None if PROC is None else PROC.returncode,
                                 "stdout":bytes(streams["stdout"]).decode("utf-8","replace"),
                                 "stderr":bytes(streams["stderr"]).decode("utf-8","replace"),"complete_streams":False}
        for stream in (None if PROC is None else PROC.stdout,None if PROC is None else PROC.stderr):
            if stream is not None:
                try:stream.close()
                except BaseException as exc:error("import_stream_close",exc)
        try:sel.close()
        except BaseException as exc:error("selector_close",exc)
try:
    signal.signal(signal.SIGALRM,deadline);signal.setitimer(signal.ITIMER_REAL,LIMIT["metadata_seconds"])
    resource.setrlimit(resource.RLIMIT_AS,(LIMIT["per_process_as_bytes"],LIMIT["per_process_as_bytes"]))
    resource.setrlimit(resource.RLIMIT_CPU,(LIMIT["cpu_seconds"],LIMIT["cpu_seconds"]))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    OUT["affinity_before"]=sorted(os.sched_getaffinity(0))
    if LIMIT["affinity_cpu"] not in OUT["affinity_before"]:raise ValueError("FROZEN_CPU0_UNAVAILABLE")
    os.sched_setaffinity(0,{LIMIT["affinity_cpu"]})
    OUT["resource_before"]=system_snapshot()
    OUT["known_directories"]=[attempt("directory:"+p,lambda p=p:directory_observation(p)) for p in C["known_directories"]]
    OUT["source_before"]=rows("source_before",C["source_rows"],True)
    OUT["environment_before"]=rows("environment_before",C["environment_rows"])
    OUT["private_inputs_and_negative_AUTH_before"]=rows("private_before",C["private_rows"])
    env_ok=all(r.get("exact") for r in OUT["environment_before"])
    interpreter=Path(C["import_command"][0])
    resolved=attempt("venv_python",lambda:str(interpreter.resolve(strict=True)))
    OUT["venv_python"]={"path":str(interpreter),"resolved":resolved,"expected":"/usr/bin/python3.12"}
    if env_ok and resolved=="/usr/bin/python3.12":
        attempt("version_import",import_versions)
    else:error("import_admission",ValueError("EXACT_ENVIRONMENT_REQUIRED_IMPORT_SKIPPED"))
    OUT["source_after"]=rows("source_after",C["source_rows"],True)
    OUT["environment_after"]=rows("environment_after",C["environment_rows"])
    OUT["private_inputs_and_negative_AUTH_after"]=rows("private_after",C["private_rows"])
    OUT["resource_after"]=system_snapshot()
except BaseException as exc:error("outer",exc)
finally:
    signal.setitimer(signal.ITIMER_REAL,0)
OUT["read_bytes"]=READ_BYTES
OUT["elapsed_seconds"]=time.monotonic()-START
OUT["passed"]=OUT["first_error"] is None and OUT["elapsed_seconds"]<LIMIT["metadata_seconds"]
OUT["scope"]="Current metadata only; selected dependencies, not all transitive code. No science AUTH or launch. Old UNKNOWN unchanged."
wire=(json.dumps(OUT,sort_keys=True,separators=(",",":"))+"\n").encode("utf-8")
if len(wire)>LIMIT["stdout_bytes"]:raise ValueError("METADATA_REPORT_CAP")
sys.stdout.buffer.write(wire);sys.stdout.buffer.flush()
raise SystemExit(0 if OUT["passed"] else 1)

