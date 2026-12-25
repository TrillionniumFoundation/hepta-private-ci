# 完整两 token 输出边界：唯一候选的注册实现

本目录实现已经审阅并提前提交的两 token 构造方案。它还没有运行真实模型；首次科学执行由 root 在全部源码和 SOURCE_FREEZE 提交后发起。原两坐标 log-prob 实验及其 1e−6 失败门限保持原状。

## 固定研究对象

使用原 Pythia 14m CPU/F32 父模型、原 adaptation_calibration 第 0 行的 128 token prompt，完整新 token 轨迹固定为 `[285, 0]`，第二个 token 是 EOS。只允许修改 untied、无 bias 输出头的 token 0 和 285 两行。只在新生成 EOS 时停止，原 prompt 中的 EOS 不触发停止。未准入 tokenizer，因此只称 token 轨迹，不猜测 token 285 的可见字符串。

原 config 的 SHA 为 `f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17`，明确 EOS0、位置上限2048、hidden128、词表50304。文件中的 `torch_dtype=float16` 不是运行 dtype；实际对象必须通过 CPU/F32、eager、eval、use_cache=False、独立 head/input storage 的检查。

## 唯一构造与真实验收

对原 prompt 和原 prompt 拼接285各作一次 canonical full-model forward，保存同次最后层 hidden 和完整词表 logits。将实际 F32 hidden 与原父 head 精确提升到 F64，另作完整词表参考读出。该额外读出是实际计算成本，不把特征或竞争者得分视为免费。

在物理列 `[0,285]` 上设置正确 token 的提升，以及另一目标 token 在交叉 prefix 上的零变化。只作一次 `solve(H H.T, C)`，取 `U=H.T@solve(...)`。设计margin1.0、实际验收margin0.5、Gram条件数上限1e8、等式相对残差1e−8都已固定。没有伪逆、ridge、精修、目标或样本替换。

这是一组指定四等式的最小范数解；不是所有 greedy 可行更新的最小能量，也不是全模型最优。F64 读出与求解本身有舍入，不作严格实数或有向舍入证明。一次安装执行 RN64(parent_F32+proposal_F64) 再 RN32。实际完整词表 greedy 的第一步若不是285，就不运行第二步，更不会强制喂入目标。第一步正确才追加真实 argmax，并检验第二步 EOS0及两个margin。

固定原 protection_calibration 前16行只用于诊断，不参与构造或筛选。父与候选的完整 `16×50304` F32 logits、对应 hidden、contexts 都保存，各个 NPZ 小于4MiB；同时报告所有逐行 NLL、top1、旧winner margin 和 EOS变化。保护失败不能被目标成功覆盖。

## 完成语义及调用账目

结果分别提供 `protocol_completed`、`target_boundary_solved`、`protected_top1_preserved` 和 `parent_restored`。未测量保护时其字段为 null。`complete` 仅表示固定协议执行和完整父恢复，不代表目标与保护都成功。

| 正常协议分支 | 普通前向 | prompt数 | input-token访问 | 候选安装 |
|---|---:|---:|---:|---:|
| 两个真实greedy步骤均被评估 | 6 | 36 | 4610 | 1 |
| 第一步实际argmax错误 | 5 | 35 | 4481 | 1 |
| 固定Gram可行性门拒绝 | 2 | 2 | 257 | 0 |

第三种分支在完整恢复后可记录协议完成但目标未解，保护未测量。一般异常则保留partial并标记协议未完成。观察调用started/completed、真实model调用started/returned分别计数，输入准备异常不会冒充实际模型调用。原loader的两个合成parity probe单列。新reverse AD、JVP以及原全参数J读取均为0。

每次候选观察后检查两条head行的精确词值、其他参数、所有named buffers、梯度slots/flags及训练标志；最后复用FullParameterIdentity恢复全部父状态。恢复只针对内存模型，不写原模型文件。时间记录包括source/input准入、loader、参考读出和Gram/solve、前向、字值/hash检查、序列化、安装和恢复；最终序列化与启动器/监督开销由外层实际成本覆盖。

## 启动与预算

`launch_boundary.py` 在启动 ML 子解释器前核对15份源文件及已安装 GPTNeoX/RoPE 两份源码。ML入口再次核验并直接编译被核验字节，随后绑定实际模块 `__file__`；输入、原父结果和配置在模型加载前核验。只加载两份原 calibration 文件，模型只评估已固定1+16行及第二目标prefix，不读取final/test/新质量集合。

Linux outer复用原已审进程组监督核心，4 CPU affinity、每进程8GiB address space及采样整组RSS、900秒覆盖preflight余量与完整launcher+ML子组。RSS采样不是内核cgroup硬聚合内存上限。仅向自己创建且保留leader reservation的子组发TERM/KILL；清理最多另有每信号2秒宽限，无自动重试。

磁盘分区为core48MiB、harness（含SOURCE_ADMISSION）3MiB、最终launcher回执1MiB、最多四个监督回执共4MiB，以及两个日志最多8MiB，合计64MiB；每文件RLIMIT_FSIZE为4MiB。至少512MiB剩余空间方可启动。大于预算的artifact在写入前拒绝；任何原完整权重或完整head副本都不落盘。源码bundle和既有模型/输入不计入这份新增科学输出预算。

部署bundle、输出、监督目录分别固定为ROG任务ROOT下的 `two_token_boundary_bundle_v1`、`two_token_boundary_run_v1`、`two_token_boundary_supervision_v1`，必须全新、不能覆盖。审阅后的 `deployment/LAUNCH_ARGV_TEMPLATE.json` 分开列出解包和首次监督启动；本地builder只生成，不执行远端命令。

## 本地资格的范围

`test_boundary.py` 检查独立lstsq最小范数对照、列映射和交叉项、秩/条件数拒绝、RN32丢失margin、真实第一步失败后不teacher-force、EOS第二步失败、保护独立性、异常恢复以及实际尺寸panel的输出预算。

`test_observer.py` 用明确假Torch对象核查mask/position/cache/完整词表路径、准备与真实调用分开的计数，以及精确词值、buffer和gradient metadata守卫。`test_launch_controls.py` 只启动本地stdlib子进程检查源码gate、一次隔离启动和4MiB文件上限。这些测试不构成真实Torch/GPTNeoX资格、模型结果或硬件速度证据。

## 来源勘误

初版定理文稿把loader SHA手抄少了`a7`两个字符。经实际文件重新计算，正确64位值为 `91f2445dd3ae651906fc6712c3d79895e913bbd8fd47919a4a7a7a6550d9a450`。按root授权只修正文稿这一处；原提交和原精确恢复JSON保留，另写revision2恢复文件。机器协议和原loader字节始终是上述正确身份，没有实验源码替换。
