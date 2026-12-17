# Desktop 自然图像实验准备审阅

本提交发布迁移合同与依赖准备源，科学结果尚未产生。完整42源bundle已逐件核bytes/SHA256，总597103B；其中19个科学源保持原身份。原始resource probe的普通H launch/status/read全文附在evidence目录，实际MemoryMax4294967296、CPUQuota100%、Python3.12.3及当时free58170519552B。配置草稿source_stage仍为null，不能作为科学准入通过。

root全文审阅dependency_plan.py（188行）、preparation_runtime.py（185行）与原11轮子lock。原Torch2.14.1+cpu及全部11个原URL/hash/version固定；新增torchvision/Pillow/einops先用真实pip resolver报告，验证torchvision METADATA对固定Torch的PEP440约束，再把全闭包冻结为URL/SHA/version。此阶段不安装科学依赖、不导入模型、不触发质量评估。venv bootstrap可安装自带pip。

公开环境白名单不继承LD/PYTHONPATH、代理或凭据；NETRC/PIP_CONFIG_FILE指向devnull，keyring关闭。官方binary wheel源限于PyPI/PyTorch；无猜测版本、临时package shim或降级数学实现。准备进程whole360秒、cleanup2，H外层390秒、MemoryMax1GiB、CPU100%、nice15并实际锁定一个affinity CPU。4GiB准备文件观察上限、2MiB各日志上限，失败保留且不自动重试。

实际已启动唯一job1a28643a517-774e-35d2，key ndu-natural36-desktop-dependency-plan-20261217-v1。其raw launch在本目录，不将running或创建源视为依赖通过。自然科学后续仍要资产完整哈希、实际五依赖import/precision、120秒准入以及原300秒科学上限。原cloud失败、ROG未知job及Colab缺失19输出均未被此迁移闭合。
