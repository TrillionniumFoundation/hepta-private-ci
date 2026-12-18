# 真实 encoder 准备：五次运行结果、四份完整归档与固定依赖闭包

本次把实际环境失败、依赖诊断和原件接收落实为可追溯输入。V1–V5 均未完成环境准备；固定官方元数据观察已成功。V5 的真实终态已收回，固定 wheel 顺序下载达到 360 秒命令窗口。模型权重、首十二次 encoder forward、自然数据训练尚未运行。本报告不将安装元数据通过当作模型或 NDU 收益。

## 1. 四次实际失败及修复依据

| 身份 | 实际停止位置 | 完整原 stdout | 原件 ZIP / 成员 | 已形成的具体修复 |
|---|---|---:|---:|---|
| V1 / 1a289a5275b-774e-5a36 | 浮动 pip dry-run 在下载大 Torch wheel 时达到 360 秒命令窗口 | 8,828 B | 138,197 B / 14 | 显式复用已有 CPU 依赖，保留旧安装字节检查 |
| V2 / 1a289b6ae50-774e-5ac0 | ONE_RECORD:setuptools：宽后缀把 vendor 的 RECORD 也算入 | 5,958 B | 186,092 B / 18 | 只识别该 distribution 顶层两组件 dist-info/RECORD |
| V3 / 1a289cae9c0-774e-5b79 | RECORD_PATH_OR_OVERLAP：SymPy 的一份外部 manpage | 6,274 B | 297,951 B / 20 | 只排除实际四元组匹配的该文档条目，全部其它路径/字节检查保留 |
| V4 / 1a289d4b509-774e-5be4 | 14 包已复制，浮动 resolver 在 Transformers wheel 下载起点达到 360 秒 | 13,624 B | 1,555,144 B / 27 | 按真实 METADATA 固定完整 wheel 闭包；一次下载、实际 wheel 核验、离线安装 |

每次实际终态为 exit 1，外层 timed_out=false；这是原命令/守卫失败，不能把 SSH 接收错误当作科学失败或重新启动许可。
各阶段 [stdout](v1_environment/stdout.original.json)、[V2 回执](v2_environment/stdout.original.json)、[V3 回执](v3_environment/stdout.original.json)、[V4 回执](v4_environment/stdout.original.json) 与各自状态、启动、源写入原件共同保留。
正常组清理和未启动命令按各原回执报告；不补造未执行的 install、ABI、model 或生成结果。

V4 实际逐 RECORD 验证并复制 16,608 个文件 / 839,264,166 B；父与已回收子进程 CPU 合计 53.91835 秒，whole wall 827.9463822580874 秒。
[原 resolve stdout](v4_environment/03_resolve.stdout.original.txt) 保留浮动 Typer / pydantic / typing-extensions 选择及最后下载行；尚无完成的 resolution report 或安装。
V5 移除逐文件 fsync 后仍逐文件核旧源 stat/hash 和新副本全 hash；每包 ledger 同步保留。该改变没有掉电持久性主张，也未预先宣称提速幅度。

## 2. 四份失败原件的独立接收

全部 ZIP 已从正常工具取回，并逐页核版本、offset、chunk SHA、完整 SHA，随后核 ZIP CRC、确切成员集合与每个原成员 SHA。
对应 ROOT_RECEPTION：[V1](v1_archive/ROOT_RECEPTION.json)、[V2](v2_archive/ROOT_RECEPTION.json)、[V3](v3_archive/ROOT_RECEPTION.json)、[V4](v4_archive/ROOT_RECEPTION.json)。
原压缩包分别见各 archive 目录的 evidence.original.zip。没有用重新执行环境来替换原件。

| ZIP | 完整 SHA256 |
|---|---|
| V1 | 187de7e8e0c6271c502e329ce010679f09b5c91169866993af7a8fe6c4fe4099 |
| V2 | 2a53145df572ee72d76c5b94c72fa55b27cdc5ce49a560d8fad42ae308aecf93 |
| V3 | b6bd8959e14cd6d812222738e6a8820076ed72b434657da16973278e64dfde50 |
| V4 | 112f3f904fd2862704a8abd289586a28b595192ff5c190decef41d40644f72fd |

V4 原件共 4,003,697 B 未压缩数据，environment_receipt.json 与原进程 stdout 的 13,624 B 逐字相同。
其 SHA256 为 7911377d306e8d9b35f0efea6797d73301e648ecdecb36c170c03aac4184c764。
本地独立读取器也随本目录保存；它们只接收/验证已有数据，不执行包、模型、随机采样或科学实验。

## 3. 固定官方元数据闭包实际通过

正常 desktop 任务 1a289f11e3e-774e-5d0a 实际 exit 0、stdout 112,477 B、stderr 0、完整持久输出；elapsed 37.954535144381225 秒。
[原元数据回执](metadata_v1/stdout.original.json) 的 SHA256 为 3433c17dcd3227874871c29297f5e015c2eaccb33bf62028024d5b9f84b2653c，Git blob 为 604b926f698ea01cf91c3df9a8b420cf1a2a66ed。
Root 分页按原 bytes_hex 重新拼接、核完整 Git 内容身份，并读回 Git 内容确认逐字相等。

38 个包中，14 个现有版本保持，24 个新 wheel 的公布总量为 55,350,765 B；全部活跃 marker / Requires-Python / Requires-Dist 在该实际环境下满足。
metadata_complete=true、dependency_closure=true、failures=[]、dependency_violations=[]。这一阶段只读取官方 JSON / wheel METADATA 与既有 METADATA，没有下载 wheel body、安装或模型调用。
62 份元数据/API 原件共 970,959 B；其原件归档任务已实际返回 complete，下一份独立接收回执单列后续提交，不在本版本提前声称接收完成。

## 4. V5 实际失败，原身份与部分产物保留

V5 使用源码 f339243012fe0b7375f57d26f5718e371c3d6f5b 和锁 428f7aa039ed5ad9874e94c6322aece579628b19。
Root 全文审阅 491 行源码与协议，并逐项将 24 个 wheel、14 份 METADATA 与上节原件比较，将 14 份 RECORD 与 V4 实际原件比较；全部相同。独立审阅见 ../desktop_encoder_cpu_v5/V5_INDEPENDENT_PEER_ZH.md。
正常 create-only 写入的实际 SHA 与冻结身份相符，随后启动 job 1a289ff905b-774e-5d99；request digest 82b4c56390ae576b36d626faddeedf67563cea9f05cec0ef4a051f9a121e385f。

保留原 900 秒 / 4 GiB / 100% CPU / nice 5 请求。840 秒是命令与复制检查点，download 和 offline install 各最多 360 秒且受剩余窗口限制。
所有新 wheel 必须先过完整 bytes/SHA，再核内部唯一 METADATA 与此前原字一致；随后离线 hash lock 安装、pip check、实际 39 个 distribution 集合及十个 Transformers 源文件身份。
旧 Torch / TorchVision 不重复下载，不改变现有运行环境，不冒充资源预留或全流程硬 840 秒保证。
V5 实际 failed / exit 1，外层 timed_out=false；完整 stdout 13,709 B、stderr 0，whole wall 401.29886235529557 秒、parent+reaped child CPU 29.982498 秒。三个子组均 group_absent=true，unsafe=false。
[实际回执](v5_environment/stdout.original.json) SHA256 d1b0ffe39cf8175ec51ac016e75745691cfc953042093b923d0357ead704e369，14 包、16,608 文件和 839,264,166 B 复用完成；03_download 在 360.0214825151488 秒停止，leader 收 TERM 后为 -15。
[原下载日志](v5_environment/03_download.stdout.original.txt) 完整 5,945 B，SHA256 faa36fcb88402a143ed26ed7559e2a1ebe36425165bd636994843facb81aa35d；最后到第 17 个 rich wheel 的 Downloading 行。该行不证明临时文件已完整保存。install、pip_check、inventory 未执行，没有 runtime_lock，不进入资产或模型执行。
下一修正先在同一失败任务的 tmp/wheelhouse 内只读辨认完整原件，再按固定 SHA/METADATA 明确复用合格文件并采用有限并发下载。新源和预算尚须冻结；本提交不声称修正已执行。V5 六份主要原始回执/日志已保全，全部 environment evidence 的归档接收仍待后续完成。

## 5. 与多模态 NDU 主目标的关系

本轮依赖闭包是实际 encoder 初值路径的前置工程条件。已提出的神经媒体训练接口另见 ../NEURAL_MEDIA_TRAINING_TARGET_AND_INTERFACE_ZH.md：
训练共享 adapter、forward 状态、真实四媒体 heads 与反馈 policy；完整生成字节经 codec 后进入下一决策；用真实联合有限树和严格 CE 区间接受整组参数。
目标区分真实固定模型的有限反馈最优、共享神经策略近似差与外层生成权重优化差；不把非凸训练或有限自然样本升级为全神经总体全局最优。

自然候选的 16 个原视频/参与者隔离、官方标注和一秒时间合同已形成单独文件；实际 MP4、音轨、PTS、干净目标、encoder bank、decoder 训练仍需按冻结输入完成。
当前 cache V2、固定数值 owner、observed Agentd/Bellman 的正常 CI 工程任务最后观察仍排队；已发布工程源不能计作新测试通过。
本报告保留这些真实待办，继续推进固定依赖、真实媒体、模型执行和 owner 接线；没有设置周期自动任务，也没有以等待或长计算代替推导工作。
