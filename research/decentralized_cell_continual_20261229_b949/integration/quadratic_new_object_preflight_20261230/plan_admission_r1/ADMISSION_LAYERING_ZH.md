# 新 r1 对象的分层准入：仅正式 plan 已获授权

本文件补充 8957f55e91f8fdaf76e1005fffd1bda972535b75 的前置包，不改写其当时观察，也不改变任一冻结科学源文件、输入包、方法或资源限制。根代理在核读实际调用顺序后批准：使用既有正式 CLI 对新 r1 对象作一次准确 CPU600 readiness/plan；execute 仍须等根核对真实 plan。当前 run_admitted=false、execute_authorized=false，目标运行时的数值 imports、18 控制、encoder 前向与自然文本 solve 全部未执行。

## 1. 两个层级必须分别记录

第一层是外层独立对象的一次完整尝试授权。只有正式 plan 的新 request、原源 SHA、完整原输入、27 个科学输出名与服务追加的 attestation、账户所有权、封闭 CPU600 profile 和精确资源合同都经过末审后，才可允许正常 execute 进入 create → bind → submit → run。这不是对旧请求重发，也不是仅 provision 的操作。完整尝试可能在依赖导入、18 个有限控制、四 seed 原身份 replay 或实际求解阶段失败；失败保留首错和已有输出，不能因尚未 fit 就自行重新执行。

第二层是冻结科学代码内部的 fit 资格。它只能在实际受限运行内取得，不能由 plan 的 ready、软件发行 metadata、历史环境或新 ID 预先认定。原 18 控制不导入 Torch；其中包含有限合成输入的 fit/solve。随后四 seed 逐一通过真实模型前向形成 cache 并核对身份，全部四 seed 的 passed 屏障仅先于首次自然文本 quadratic fit/solve。合成 solve 与这些模型前向的时间、CPU、内存、输出都纳入原 600 秒外层、570 秒内部及其它冻结限制，不能放到不计成本的“资格阶段”。

## 2. 原执行器的确切顺序

1. cloud_entry 在入口就记 monotonic 开始时间；核实际私有输入 attestation、两包长度/SHA，受限解包并验证原 EXECUTOR_MANIFEST，才导入 supervisor。传入同一 started 时钟。
2. supervisor 先运行同一解释器的 unittest 命令，模块依次为 test_quadratic_readout、test_replay_identity、test_execution_contract。静态声明共 18 个测试方法；实际执行数量和顺序必须取运行日志，不从声明当成已通过。
3. 三组控制导入 NumPy 和冻结 helper；replay 控制只恢复原 corpus/ridge 模块以及 AST 提取的 array_digest，没有 Torch 或真实 encoder。quadratic 控制有合成 fit/solve；execution-contract 控制有实际短命子进程。任一测试或此子进程资源验收失败，supervisor 不启动 run_diagnostic。
4. qualification 接收后 supervisor 先设置 science_started=true，再启动 worker；该字段是开始尝试/派发标记，不证明 Torch 导入、模型调用或 fit 已经发生。
5. run_diagnostic 模块顶层先 import NumPy 及本地 helpers。main 的 try 内先核 Linux、原 570 秒同一时钟及完整 28 文件 gate，然后 import torch、from threadpoolctl import threadpool_info，设置原线程/确定性/no_grad，并加载原模型模块、核真实 BLAS 池及 Torch 线程数，记录实际环境。
6. 固定语料读取、章 1–10 与验证批 53/26149 核验后，按 2941、2942、2943、2944 顺序执行 preflight_seed。每 seed 先核原窗口/ledger，再创建并加载原 checkpoint，冻结参数，核 state digest；随后 cache_hidden 调用真实模型取得训练和验证 hidden。这些 forward 已在四 seed 总屏障之前。
7. 每 seed 再核 train/validation cache exact digest、原统计 dtype/shape/bytes、原 affine 形状/固定 lambda、相同已保留 head 的原验证损失控制及模型仍冻结。全部四 seed 的 receipt 必须为 passed 且顺序完整，才写 passed PREFLIGHT。
8. fit 循环在每个 seed 开始再次核全四 seed 屏障。fit_one 在真正 stats.fit 前先将 fit_attempts=1 持久化；这表示进入求解尝试，不是求解成功。原每 seed 只允许一次固定 solve，不能因为失败改 lambda、重试、选择 subset 或重新生成原 checkpoint。
9. 完整接收还要求四次 fit 尝试、四条完整结果、四 seed 状态、27 个完整科学输出、资源/监督/实际 provider 终态共同一致，单一 exit 0 或摘要不足。

## 3. 失败出口

NumPy/顶层 helper 导入失败可能先于 worker main 的 try，因而没有 worker RESULTS/PREFLIGHT；supervisor 保留 worker stderr/非零退出和自身 failure/inventory。Torch/threadpoolctl 导入、28 文件或后续 replay 失败处于 main try 内，写 failed_not_complete、traceback、partial progress；若尚无 PREFLIGHT，写 failed_or_incomplete，fit_attempts 可以为 0。forward_attempts、science_started、fit_attempts 都不能冒充成功计数。

supervisor 的资格拒绝、worker 非零/超时/RSS/工作文件拒绝、缺少完整产物均是失败，不得映射为 NoUpdate 或训练收益。传输和创建失败单独描述，不能等同模型失败。原 provider 上传/运行行为仍按原服务所有权、重放和 retry 规则执行；本文件不授予新的循环尝试。

## 4. 正式 plan 与资源边界

新 request 固定为 b949-quadratic-independent-colab-20261230-r1；原 b949-quadratic-frozen-four-seed-20261230-v1、旧 claim/ledger/profile/chunk 不改、不重投。原 cloud_entry 及 EXECUTOR_MANIFEST 内旧 ID 仅作源身份，外层新 request/attestation 必须明确绑定，不能重贴旧历史 receipt。

plan 使用 /home/qian-qi/.local/bin/hepta-compute 原入口、qiqian、colab、cpu、timeout=600、private-ml-cpu600-as16g-art96m-v1、--colab-private-inputs-cpu600-v1、原入口与两包。新私有 manifest 仅 owning_task 对齐新 request；文件字节、路径、许可与总量不变。原 18 控制和四 seed 科学源没有任何替换。

实际 router plan 内部使用该准确 600 秒请求重新 evaluate；无 ready 候选则 NO_READY_ACCOUNT，不创建新的 PLANNED record。成功 plan 冻结新 source/manifest、创建 PLANNED 且 effects={}，不会 create/bind/submit/run。它不是数值依赖 READY，也不保证随后 allocation。若原账户 busy 或存在其它 runtime，保留拒绝，不绕锁、不释放其它任务、不换账户。

原封闭 profile 外层 artifact 容量 96 MiB、输出容量 8 MiB 是服务运输上限；科学自身仍 32 MiB 总结果、4 MiB 单文件、128 MiB 工作/数值、每 child 和 supervisor 分别 1 GiB RSS。CPU soft/hard 550/560 秒、AS 16 GiB、NOFILE 64、nice 15、单 CPU affinity、线程 2/1/2、570 秒内部/600 秒 provider 保留。工具端承载 plan 的限额不是未来科学运行的资源证明；真实 plan/执行 attestation 才可支持相应声明。

## 5. 当前准入状态

- 正常正式 readiness/plan：已获根代理明确授权，尚待该次实际结果。
- 完整 execute：未获本阶段授权，必须把真实 plan 及资源合同交根终核。
- 目标数值依赖 import 与科学资格：NOT_OBSERVED / NOT_RUN。
- dependency_installation=false；不增加准备安装阶段，不转 CPU1560，不延长任何科学窗口。
- 旧对象恢复结果及首个上传失败继续按原33件恢复原件保留。
