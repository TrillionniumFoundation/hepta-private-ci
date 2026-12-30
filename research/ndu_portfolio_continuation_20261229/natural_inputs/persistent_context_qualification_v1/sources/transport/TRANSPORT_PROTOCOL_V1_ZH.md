# 持久上下文 C：一次资格执行运输协议 V1

状态：SOURCE ONLY。本文件、stdlib 打包器及公开 payload 的构建不导入 Torch、不构造模型、不求 NDU 根、不执行科学入口。实际准入和一次运行由 runtime 唯一执行，仍须 root 末审。科学21源、原8输入、六先决原件、样本/种子/调用数/误差门均不修改。

## 1. 原件与入口

科学源根为 continuation-20261229/persistent_context_qualification_source_v3。SOURCE_FREEZE_V1.json 为 e1d698ad475fd3d048c6ae5eba869faea4debca962fbb1bb11662ff37b8d83ca；SOURCE_LOCATIONS_V3.json 为 63b7d5cb8589b17d4eb13c6566a30607fff865dbfe2228a06dcff688b746a3fb。原先决 ACTUAL_DEPENDENCIES_V1.json 为 3a88c0f9324bd916583ecf86b60f1d53b9a0fc08dad4e6598e6fdc2c36151301，逐字复制，不重写其历史 SOURCE ONLY 元数据。

入口是 research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/qualify_context.py。8个输入直接复用 Initial54 的原始 train 输入，manifest 为 3e555ab3b57b123e918a5c1f2b06b1c407fbe97aec383adddc525f208dc08b6b。六个先决报告为已实际通过的 scalar、content、Tensor audit 各两件。14项均按 INPUT_IDENTITIES_V1.json 原路径/字节/SHA 读取；打包仅复制，不反序列化权重或重新准备样本。初态 Initial54 的语音终端弱信号失败作为原结果保留，不是修改 C 门限或重跑它的理由。

PUBLIC_ENTRY_TEMPLATE 只展开有界公开 packet，并启动一个独立 OS driver；不在 notebook 常驻进程调用 setrlimit、affinity、subreaper 或 Torch。driver 再启动原 ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403 supervisor，其科学 child 为 SCIENCE_CHILD.py。child 验证资源和明确 Torch 2.9.1+cpu / CUDA=None 后，恰一次 runpy 进入原冻结科学入口。原入口未显式拒绝别的 Torch 版本，因此新增门在独立包装，不改科学源码。Torch build/git 原文及版本、导入成本单独保留，不据字符串推断所有环境字节一致。threads/interop 的设置仍只由原科学入口执行一次。

## 2. 真实资源与一次性

driver 在任何 Torch 导入前固定1个实际 allowed CPU、软硬 RLIMIT_AS=17179869184。它直接读取本进程的 cgroup v2 membership、memory.max=2147483648、cpu.max 以及 cgroup.procs 中自己的PID；child与原科学入口再读回同一合同。不从 H 请求值、AS 或旧任务推断整树2GiB。若没有真实符合的 cgroup，拒绝在模型前启动。runtime应使用独立本次 H/job cgroup，不能把其它工作纳入或修改它们的限制。

原科学活动截止180秒；qualified supervisor 覆盖 import/runpy/finally 等全部科学进程树240秒。driver正常等待248秒，异常先请求 supervisor 收尾，再在7秒后终止其进程。只有原 supervisor 报告 ECHILD 和 complete_tree_quiescent 后才读取/哈希科学结果和日志；否则保留 QUIESCENCE_FAILURE_RECEIPT 并失败，不进行归档。外部 H 固定不超过600秒，包含包装、私有复制和归档。没有自动科学重试。科学异常、弱信号、取消、超时或部分产物都不能变成0成本成功。

准入优先使用正常 Colab/Kaggle 能力。任何 route 必须同时满足真实整树2GiB、AS16GiB、1CPU、Torch门、时间与原始 artifact 合同。当前已观察的特定 encoder profile 不是通用替代品。只有当前正式能力观察和执行回执可声明满足，不挪用别的 lease，不以安装/多job/改profile绕过限制。

## 3. 原门与真实费用

完整运行固定 image/speech 各19梯度 episode，加功能等价、reset、45接口拒绝和两个终端越界保护。期待38 implicit forward、2 implicit backward、2 explicit chain backward、3040 scalar iterations；16双步长方向对。实际 learned 计数固定为 projection56/head54/block3870/decoder48，16200 block events、125575168 dense MAC、3747840 output bytes；model.forward/stem.forward入口均0。完整计数不是总CPU或反向运算费用。host验证、编码前检查、Torch导入、Tensor保存、包装/归档时间分别记录；无训练、无native执行。

transport只检查原报告类型/计数/完整集合及身份，科学通过仍取决于原所有功能、链、弱信号和拒绝门。完整运行出现弱方向时保留48PT与全部后续固定案例，状态为 COMPLETED_WITH_FAILED_GATES；不得删弱方向、换种子或放宽误差。结构性异常可提前停止，实际已尝试/完成/未知成本按原报告保留。

## 4. 原件、私有交付与完整cap

公开科学文件恰 PARTIAL.jsonl、HOOK_ROWS.jsonl、EPISODES.json、IMPLICIT_TRACE.json、QUALIFICATION.json，失败时追加实际存在的 FAILURE.json/BOOTSTRAP_FAILURE.json。另公开21源、运输/输入身份元数据、资源、child preflight、supervisor和运行回执、stdout/stderr。原8输入及六报告经私有输入通道提供；任何权重、raw batch或48PT不得混入公开ZIP。

48个PT按 parameters 8、functional 2、episodes 6、四FD组各8分组。实际普通异常已写出的同名不完整PT也保留；缺失项必须报告，不能凭预期列表虚构。原科学私有单文件8MiB、总128MiB预写/实际写门不变。归档精确校CRC和逐成员bytes/SHA；所有原文件及原ZIP保留。未知路径不公开，记录并保留在原目录。

ROG拟定本地交付合同：每交付文件≤8MiB、全部交付文件（包括最终manifest）≤128MiB、总文件数（包括manifest）≤128。超过单文件的ZIP可按4MiB纯字节分卷，但必须逐字重组为原ZIP、所有卷仍计入同一次job总字节/数量；不是绕过provider合同。manifest以有限固定点核自己的真实字节数，失败形成的残留分卷也计入并私有保留。若任一原provider单文件/总字节/数量/保留artifact规则更严格，必须在同一次job内全部满足；否则该route不兼容，保留失败和原件，不删承诺证据、不拆多个job规避。归档完成、运输门和科学门分别报告。

## 5. 冻结与零执行准备

TRANSPORT_SOURCE_FREEZE_V1 绑定新增包装源、原ff8 supervisor、输入声明与本协议；SOURCE_HISTORY保留 Initial54 的原包装四件。BUILD_BUNDLE仅使用stdlib读取原件、AST解析、逐字复制、压缩和生成 source.py/PACKET/RUN_FREEZE，绝不调用它们。公开packet不包含14个私有输入正文。RUN_FREEZE在packet/source.py之后生成并绑定它们，避免把自身哈希放回payload的循环；运行前由runtime核对该外部冻结，packet内部继续核全部科学和运输原件。

末审前没有 allocate、Torch导入、native/模型调用或科学运行。一次 actual 后由独立代理只读核验，不重跑模型，所有失败与未知项保留。

## V2 运输计时修订（科学源不变）

完整保留未执行V1。V1继承的 stdout whole_transport_seconds 起点在监督启动前，因此遗漏源解包和输入复制；不能把该标签当全部host成本。V2从driver的run函数入口计时，分别记录资源建立、源解包/校验、私有输入复制/校验、命令准备、监督inclusive、ECHILD后身份/清点及归档交付区段。归档manifest记录写manifest之前的累计时间，最终stdout记录driver_run_function_seconds。原科学自身elapsed仍属于科学入口；supervision_inclusive_seconds不冒称纯模型时长。薄entry解包及driver初始import、最终manifest写入/进程退出等边界由本次外部H/job完整wall回执覆盖，不能仅求上述phase之和声称完整端到端成本，也不能将未单独测量项记零。此修订不改变任何科学门、资源上限、输入或重试规则。
