# 首张真实 PNG：完整 renderer 资产准备

本阶段仅下载完整模型文件，0模型调用、0依赖安装、0新MUNI调用。固定repository sd2-community/stable-diffusion-2-1-unclip-small，revision c4fa2c555799f276765c4b293c8ff5672d388948，API元数据原件ac49b537d20c6a2f8006d24bcabbb1ca07032114。19文件共6,391,916,119B，最大3,478,155,168B；5个safetensors共6,390,316,654B。完整保留模型声明的所有组件；旧CLIP文件不替代该image_encoder。

建议desktop普通HeptaRuntime process与既有Python3.12.3 stdlib。独立namespace为 /home/qian-qi/HeptaRuntimeTasks/ndu-stable-unclip-c4fa2c55-81f0-v1，sources存冻结文本，assets必须create-only。源内1700s、外层1800s、512MiB、CPU100%、nice10。资产上限8GiB，每文件前检查剩余总量+8GiB空间余量；读取现有FSIZE，不调整soft/hard limit。

2026-12-18T15:42:26UTC实际desktop快照：可用磁盘58,548,170,752B，MemAvailable44,408,053,760B，FSIZE(-1,-1)，48CPU。quota命令不存在，不能声称无磁盘配额；这些数量也不是预留。GPU有RTX4060、空闲6910MiB，但原Torch2.14.1+cpu不能使用CUDA，因此当前拟选独立CPU float32科学profile，避免假定GPU环境已有。

下载器对固定HTTPS URL逐文件写入完整普通文件；无人工拆分、内存代理、账户/额度修改、自动重试或覆盖。LFS文件核实际SHA256，普通文件核完整Git blob；所有文件另产实际SHA256。失败保留原部分文件、实际网络收到字节/完成写字节、当前文件size及fsync journal。RESULT complete之前不准入模型。清单固定19项，执行前后必须原样核对，不缩减image_encoder。

后续科学候选：现有learned-native OUTPUTS.npz（SHA256 5f18ae4949688139adccb6ea58757e0ef7084f4ac26bfe8a94cb1cc838b78b87），terminal成员sample0，配已有mean/std。原2次MUNI feature FINISH是已闭合旧owner；renderer另建费用合同，旧14额度不重开。空prompt、CFG10、noise_level0、PNDM原配置，20设定步、768×768、CPU generator seed20261218、一张PNG。官方0.37.1源码推得timesteps 951,901,901,851,...,1，21个U-Net batch2调用即42sample调用，另text encoder2、image encoder0、VAE decode1；需逐项entered/completed账本，不能混成同一MUNI NFE。VAE slicing开启。CPU float32不宣称等同上游float16逐位结果，反标准化dtype顺序另随科学源冻结。无质量评价或按target挑seed。

先取得task-private依赖wheel/hash与实际模块身份，保留原venv不变，再离线from_pretrained(local_files_only=True,use_safetensors=True)。科学候选8线程、CPU800%、16GiB、900s仍需完整科学源独立审核；本文件不授权推理、也不保证性能。普通Colab私有输入能力仍按当前provider分支核对，用户并未禁止必要合法下载；若该分支无正式大输入，则这条普通host路径不改变云FSIZE边界。

network_received_bytes仅统计应用层read()实际返回的payload字节，不是TLS、HTTP headers或重传在内的总网络费用。所有文件验证后、生成complete RESULT前再次核1700秒deadline；超出记失败并保留原件。
