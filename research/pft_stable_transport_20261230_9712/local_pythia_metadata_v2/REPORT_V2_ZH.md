# 本地授权范围内的Pythia/ML metadata

此前两次exec-server离线请求均在创建进程前拒绝，原失败保留。Root确认恢复后，本次两项只读检查均exit0。

任务目录/workspace/scratch/9712401570d1内，rg --files -g '*.safetensors' -g '*model*' -g '*checkpoint*' -g '!**/.git/**' .仅返回3个Python源路径：
- hepta-private-ci/research/pft_stable_transport_20261230_9712/controlled_belief_inverse_v1/forward_model.py
- hepta-private-ci/research/pft_stable_transport_20261230_9712/hcsn_phase_event_bridge_v1/vendor/tools/hcsn/parameter_flow_20261230/model.py
- 同vendor/tools/hcsn/phase_network_20261230/model.py

该默认可见、非ignored清单未出现safetensors/checkpoint资产；没有扫描无关用户目录、隐藏/ignored/private cache，不作其全局不存在的声明。

已知解释器为CPython3.12.16/x86_64：
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python。
importlib.metadata查得numpy2.3.5；torch、transformers、safetensors、tokenizers均PackageNotFoundError。五模块调用前后均未导入。没有模型/分词/下载/安装。

此环境不满足原云CPython3.13.18及固定ML/参数文件的合同，保留retention64为待原授权路线执行；不得绕过guard或把本地metadata充作科学完成。若另建backend，必须新绑定解释器、软件/参数原SHA、逐算子差异及完整128配对成本，当前未创建或执行该替代实验。
