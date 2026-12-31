# 固定 8 图的显式 ROG 后继

本包是新的本地运行身份 `ndu-natural-image-two-action-rog-29c21622-v2`。它不是 Colab 运行，也不生成或继承云 attestation。所有本包科学 actual 为空；已完成的 stdlib 探测仅证明登记 venv 能启动以及 Python、Torch、NumPy 版本元数据可读。它没有 import Torch/NumPy，不能代替本次实际导入、扩展或模型资格。

## 不变的科学范围

保留原 8 个已曝光 test 样本、同一完整已知 28 行输入、同一训练权重、两层完整 HCSN state、14 行立即 decode / 再处理剩余 14 行后 decode、独立重载 whole28 control、MLP、零和常数基线。6 个阶段、36 次实际 Linear hook、6,000,008 dense forward MAC 是固定实验计数；质量不利结果全部保留。这里是输入编码进度控制，不是编码完成后输出 portfolio，也不是随机新观测或已训练推理策略。

单策略的每图成本分别为 HOLD 185,600 MAC、CONTINUE 312,832 MAC；同时审计两个分支的共享 prefix 成本为 371,200 MAC。全分支枚举计全部成本只是事后对照，不自动成为策略净效用上界。MAC 不含非线性、scan、加载、保全及其它运行开销；wall/CPU/RSS 分列。

## 来源与明确差分

原 ROG 包 163772 的五个执行文件从 root 在冻结后保存的完整读取中恢复，本包保留五份原字及逐字 diff；不声称未恢复的原整包已重新全量资格。4 个真实模型源和所有资产成员表逐字继承已冻结、实际安装的云 v2 ae7b 包。它们的 checkpoint 和输入来自原已授权私有原件，无下载或重建权重。

`nir_contract.py` 仅新本地 schema/key/root 和新资产物理位置；数值、环境要求和原两角色资源不变。`nir_entry.py` 删除解释器退出前的 disarm，保留 hard timer 至进程真正退出。`nir_model.py` 在版本校验前写完整已导入的环境观察；`nir_saved.py` 对该观察与正式环境作严格对称连接。原数学、state/输出/质量及 MAC 路径不改。两个 RUN 入口和 COPY_ASSETS 是明确新增适配；`nir_io.py` 原字。

## 依次执行、不得重放

1. root 审 source ZIP / installer / normal，以 create-only 安装到新 ROG namespace；只 AST，不 import 项目。
2. `COPY_ASSETS.py` 从已登记云 v2 的 `prepared_inputs/files` 精确五原件读回。三资产按全 SHA 合并为本地 private.zip、公有 ZIP；旧 ROOT_PLAN 只留作历史来源。它不改旧目录，不执行模型。若旧目录内容或完整字节有异，拒绝，不扫描替代文件。
3. root 单独签本地 producer review，填新 source/ZIP 身份和三 flags，执行 `RUN_PRODUCER.py` 一次。解释器为 `/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python`。版本实际导入不符或加载失败即留原始失败，不换环境重试。
4. root 收取该次完整 H normal/start/终态 status/全部 logs 原文，完成三项 reader review。reader normal 保持独立 stdlib 保存算术进程；不重跑模型/权重反序列化。它保存 H 原文、完整 source ZIP、每个 raw/ZIP 成员并核 source/input 前后同 generation。H 调度语义依赖 root 对完整原文的准入，reader 明确不把日志当独立模型执行证明。

全部未知 launch、失败、部分文件保留；没有自动重试或删除。曾经失败的云 plan/bind 不被这里冒认成功，也不作为本地 actual。

## 资源与边界

producer: work120 / close30 / absolute150 秒，CPU90/120 秒，AS3GiB；reader 同 wall/CPU，AS768MiB。各自单 CPU、nice15、NOFILE64，work/close 绝对期限不因重入延长，退出前不关 hard timer。H normals 分别180秒/4GiB和180秒/1GiB。metadata copy 为60+15/75、CPU30/45、AS256MiB，H90秒/512MiB。

producer raw≤16MiB/128 names、单件≤8MiB、ZIP≤24MiB；reader raw≤8MiB/64 names、单件≤2MiB、ZIP≤12MiB；metadata raw≤8MiB/24 names、ZIP≤12MiB。写入先预留，失败不退款。源安装另≤4MiB写入预算。以上逻辑上界合计84MiB；不是已预分配的磁盘 quota、内核级聚合存储保证或时限内必成功定理。SIGKILL、断电等不可捕获外因只保留实际已经 durable 的前缀。

新本地运行仍须 root 审核、执行及全原件收取。所有模板 flags=false / actual=null；本次制源没有 H 调用、Torch import、模型或数学程序执行。
