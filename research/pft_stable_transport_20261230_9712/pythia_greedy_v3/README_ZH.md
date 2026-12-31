# Pythia-14m V3：正常 Colab 实际完成与公开证据

## 已发生的结果

本包记录一次新的、正常准入的 Colab CPU 实验。固定 checkpoint 为 EleutherAI/pythia-14m 的指定 revision；文件为 28,143,920 B，SHA-256 为 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1。原始科学结果报告 completed_passed，正常控制通道确认 REMOTE_TERMINAL succeeded、cloud_execution_stopped=true，随后 COLLECTED，且资源释放得到确认。

原运行报告中，父模型自由 greedy 命中 0/4 个目标序列，候选命中 4/4；32/32 个用于拟合的保护前缀通过。实际 forward 共 112 次，全部返回并验证，共处理 900 个 token 位置。本文所称“通过”来自原运行记录；收取工作只独立验证整包与各成员的字节身份。新的独立数组数学审计另行冻结、执行和发布，不能由本包提前代替。

## 科学对象与边界

这是固定公开模型上的有限输出头编辑。构造使用真实 encoder 的 hidden、原模型输出及 32 个拟合保护前缀，编辑输出头 3 行，每行 128 个 F32 参数。它保留原 encoder 和共享基础模型，不能解释为仅凭一个初始输入和最终输出就恢复全部权重场。保护集参与拟合，不是独立持出集；quality_admission 为 NOT_EVALUATED，独立持出读取为 0。

本轮有一次候选构造、一次保护 SVD、一次目标 SVD，以及一次 F64 全词表参考批。autograd 调用、优化器更新和生产权重写入均为 0。实际报告还记录了比较过的 hidden 逐位相同、完整参数字段符合预期、恢复父参数逐位相同。整包未包含全部父输出头，后续独立审计必须区分可直接检查的数组和依赖原参数哈希及冻结源支持的记录。

CANDIDATE_PATCH.npz 为 3,862 B，其中新行 1,536 B、原行 1,536 B、行号 24 B，另有容器开销。这不包含基础 checkpoint、特征取得、验证日志或完整分布式通信成本。本轮没有多节点物理网络训练，也没有通信加速或泛化能力结论。

## V3 修补与实际加载

V2 在模型初始化前被 lineage_protocol_exact_additions 拒绝。V3 对三个新增协议字段逐值、逐 JSON 类型验证；验证后只移除这三个指定字段，再保留原科学字段、原两个合法扩展字段及完整字段集合的精确检查。未知字段仍拒绝。

V3 将 greedy_core 的导入推迟到真实标准库元数据链之后，早期源清单仍验证 core 字节；晚导入后把 core 加入最终身份集合，同时保留其余四模块的早期身份。两份最小差分及修改前的两份文件均在 review/，科学算法与阈值未变。

本次真实 checkpoint 和 expected roster 各有 76 个张量，原张量 dtype 为 F16，目标为 CPU/F32。观察到唯一 legacy head 名称差异；按冻结门把 embed_out.weight 一一映射到 lm_head.weight，保持原 tensor 对象，随后 strict=True 加载成功。getter 必须是已注册 lm_head 模块，且唯一参数键一致。原始 LOAD_SCHEMA 是严格复制前的准入记录；真正严格加载 1/1 由 RESULTS 的 load_counts 证明。

V1 原 RuntimeError 的详细文本曾未被保存，该历史诊断缺口仍然存在；V3 的观察不能补造旧异常原文。V1 和 V2 的失败、已发生的下载和执行成本都继续保留。更早的 fetch 请求仍为 UNKNOWN，本轮成功没有关闭或重放该旧身份。

## 新资格的实际范围

本轮只新增并运行一次 8 组、38 case、434 断言的准入资格，全部通过。包含 23 次真实 lineage 调用、11 次真实 perform 元数据前置链调用、3 次真实输入校验拒绝，以及 1 次静态晚绑定接线检查。perform 的正例在已验证的 import greedy_core 行执行前由 trace 停止；它只证明前置链通过，不证明模型加载。末尾绑定检查是静态检查。

该资格没有模型、权重、数值模块导入、网络、子进程或旧套件执行。实际解释器为 Python 3.12.16；单核、30/35 CPU 秒、45 秒 wall 加 5 秒清理、512 MiB 地址空间等限制有实际观察记录。资格 whole-child wall 为 1.942486371997802 秒，CPU 为 1.905584 秒，峰值 RSS 为 21,948 KiB。生产实际使用另一已冻结并实际检查的 Colab 环境，不能把本地资格版本当作云运行版本。

## 原生成本与正常控制流程

| 范围 | wall 秒 | CPU 秒 | 峰值 RSS KiB |
| --- | ---: | ---: | ---: |
| 一次公开 checkpoint 获取的完整子进程 | 1.0504360099999985 | 0.428458 | 26164 |
| 一次科学执行的完整子进程 | 23.695860627000002 | 19.932622 | 590720 |
| 外层 operator 自身、写最终回执前 | 25.136595706000037 | 0.485857957 | 111444 |

外层 wall 包含等待子进程的时间，不能与子进程 wall 相加。RESULTS 内部 main 的 21.885544133999986 秒是科学子进程的子范围，也不能重复计费。正常 provider 启动、调度、收集和本地字节收取不等于上表科学 wall。云币价、完整线上 wire 字节和未观测的旧 UNKNOWN 成本均为未知。

真实云环境为 Python 3.13.18、NumPy 2.4.6、Torch 2.14.1+cpu、Transformers 5.24.1、safetensors 0.8.0、tokenizers 0.23.3；具体官方类文件 SHA 保存在原 operator 中。没有安装包，加载后无网络尝试。正常使用 public-ml-600s-work1g-art32m-v1 及冻结 contract，未修改 runtime 限制或指定账户。565 秒是外层阶段准入期限，不是所有最终哈希与打包步骤的单独硬中断；全任务仍受正常 600 秒 profile 约束。

## 文件身份、投影与隐私

production/ 保留全部冻结的 29 份生产材料原字节，其中 source/ 是嵌入源包的逐成员副本。旧测试文件随原源清单保存，不表示本轮重跑了它们。qualification/ 的控制源码、freeze、完整实际控制与 operator 记录均保留原字节。冻结文件中的 PREPARED 状态是执行前历史状态，不覆盖后来的实际回执。

只有资格协议中的私有绝对目录被投影；QUALIFICATION_PROTOCOL_V3.public.json 明确保存原文件 SHA 和修改字段，不冒称投影仍是原冻结文件。NORMAL_ROUTE.public.json 只保留正常 stage、plan、execute、collect、资源合同、原 stdout/stderr 字节 SHA、完整终态和释放事实，去掉账户、endpoint、host、job 和私有路径。原始控制回执及完整私有源均另存。

native/ 的 JSON/JSONL 是原字节，包括 112 次 forward 的事件记录；原始 NPZ、checkpoint 和任何 provider 私有控制材料不在公开白名单。完整私有结果 ZIP 为 23,020,326 B，SHA d229f2aef6c4417fc213a426ccbe70aeae3494fc6c5068fb02470dc0e34f7484，22 个成员均与原 operator 和 ARCHIVE_CONTENTS 的清单一致。

字节收取发生过两次错误，原件保留。成功返回的非连续分块从已有回执恢复，未重复获取；提前取得三个元数据成员产生额外 290,994 B 范围读取，这一成本明确另计。收取、解包和公开整理没有 NPZ 反序列化、模型执行、候选构造或 collect 重放。

