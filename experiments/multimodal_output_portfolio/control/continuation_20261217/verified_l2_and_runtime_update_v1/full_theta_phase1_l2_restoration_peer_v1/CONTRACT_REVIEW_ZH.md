# L2 Phase I 独立运行合同补审

本附录承接 SOURCE_PEER_DELIVERY.json（Git 6b4837ea8fecc7bb17e7f93449108a58ad04a826）；三份新源的 1848 行、105350 字节保持原身份。本次只读原件、核元数据和作纸面审查，没有执行任何模型、VJP、求解器、接收器、功能 fixture、H 或项目测试，也没有移动 ref。

## 1. 已固定的科学身份与复用资格

新 INPUT 的 12 份源码均与本地全文字节和已审 pins 相等。三个新模块分别为 kernel 542e83a7e44e3110876f9c5a929a052cbdde7fcc、native reuse 32b3f2c1b9c465a4ba8b539fac31897ecd620ad8、driver 0b6ebb753d6eafe05ca356eefe0d5842e24fe317；其余九份模块与原 Phase I 对应源码逐 pin 相同。SOURCE_DELTA.patch 的三个完整段也由实际前后像独立重建相等；段间的两个额外 LF 明确保留，不改任何 hunk。原 bank、checkpoint、输入 bundle、Python/Torch、八个 train 样本、八个 baseline tree、原 baseline assessment、四份旧接收 provenance、选择规则和预算没有变化。新 eval 仍为空。

NATIVE_REUSE_BINDING 用完整 size/SHA 绑定原 105 件实验 manifest、旧 INPUT、NATIVE_GRADIENTS、ROOT 正常负结果接收记录和接收 RESULT。原独立接收证明的是身份和旧端点事实；新代码及本审查都没有把它写成重新证明 48 次 VJP 或重算原 Gram。原 NO_ACCEPTED_RESTORATION_DIRECTION 继续成立。

这次另完整读回旧 restoration_proxy.py（10725 B，SHA 717566bf458899c805c870b4544dcbc794eae70713e7d3bf3fbb15aa97ee5eaf，Git e2fe98c1f1bd987f744150571c7db139699da156）。实际 writer 按 context 0..7、modality 1..3、continuous_q/legacy_cell 排出 48 行；每行 16 块、827123 原生 F32 参数词，None 被明确物化为全零字节。record 的 ordinal/context/video_id/modality/family/dtype/parameter_words/blocks/file、native_before_any_F64_conversion/create_graph/allow_unused，以及 context 的概率归一化、冻结反馈、非 serialized-exact-gradient 声明，均与新 reuse 入口相符。旧 writer 的总计数为 initial 8、advance 64、policy 72、head 608、nontext_proxy 456、VJP_entered/returned 各 48。新任务把这些保存历史与“本次新 VJP 为零”分开。

旧 NATIVE_GRADIENTS 的 201543 字节未在本次本地获得全文语义重审；其完整身份承接 ROOT 正常接收，运行时仍须新 reuse 对原 pin 验证。此限制不能被本段 writer 字段比对消除。

## 2. 一次新运行的实际边界

PROCESS 绑定新 task/unit/idempotency key；INPUT 是固定文件，stdin 为空，driver 通过明确 --input 和 --input-sha256 接收。Python 路径与原 executable pin 相同，-I/-B/-u 及固定线程环境与完整科学源匹配。没有 HOME、home 或 CODEX_HOME 覆盖。

PROCESS 是已审运行合同，不冒充已经发出的 H wire。prepared_only、execute_now=false 描述准备状态；实际 dispatch 仍由 ROOT 在源码/完整 staging/环境和新 unit 缺失确认后唯一发起。原 UNKNOWN 历史不重放，异常不自动重试；没有授权缩菜单、降低完整性条件或宣称缺失产物已完成。

真实 cgroup 仍是 1 GiB、swap 0、CPUQuota 100%、CPU 0、nice 15；work 180 CPU / 240 wall，publication 189 CPU / 250 wall，RLIMIT 189/190，service 255 秒。单文件 8 MiB、总产物 256 MiB、单源 65536 字节维持原值。没有以云端 metadata-ready 替代这些条件。

云优先结论继承 ROOT 已读的当前私有 child 合同：60 wall、45/46 CPU、4 MiB 文件帽、无真实 cgroup，不兼容本任务；Kaggle 当前 HTTP_ERROR/未就绪。这里只核 INPUT 与 PROCESS 的描述逐项相同，不独立声称重新观察过远端 provider。桌面后备使用已有 ROOT 授权，不绕过或修改云 profile。

## 3. 预算与本次数学变化

新运行保存原 48 份 native 梯度身份，不新生成 VJP，也不把 158807616 字节重复输出。实际读取成本明确为四个完整 SHA pass、635230464 字节；范数和 direction 两轮另有 1536 个块 SHA。48 实际范数加 8 个固定 fixture 共 280 次整数 scatter；最大 dyadic 比较数 16060 包含七个非零 fixture 与最多 48 个非零实际梯度。

全 2304 个 GᵀB 重算，202 次流式矩阵块收缩，数学上 1905691392 个乘积项；这不是 BLAS 指令计数或时间保证。2401 个有理 τ 换元等式、74496 次 Hildreth 行访问、cleanup 后原单位的 96 质量及 96 非退化残差均保留。幂二范数、浮点矩阵收缩、有限投影和实际 F32 端点属于不同证据层，任何一层没有被另一层的标签替代。

按已冻结数学 peer，精确系数 L1≤1 与 ρ=127/1024 的名义 L2 界、有限 F64 运算误差和 F32 舍入界支持实际 1/8 帽的先验余量；运行仍保存和验收三个完整真实 F32 edit。没有 F32 字词像包含、固定 cell 全域可行、投影最优或运行必能按预算完成的结论。

## 4. 端点、选择和失败状态

三个 λ=1、1/2、1/4 在任何实际树之前全部冻结 checkpoint/layout/edit；24 树、1824 媒体载荷、216 policy 调用、456 个实际 text 字节检查、三个 cohort 的三 law 和三 profile 均不因早期结果跳过。质量位置总计 288，即每端点 96；原每 law 32κ 与 baseline 全 96 行不回退仍独立检查。

选择仅按实际最大目标缺口、缺口和、实际 F32 编辑平方范数、固定 λ 次序作字典序。NDU 不参与恢复点选择。root 与跨 context child 的 literal 分区先完整保存，CELL_EXIT/PARTITION_CHANGED 独立于真实质量通过/失败；合法域失败的 law/profile 保留不可用和对应位置，不能切分 child alias 伪造 nested partition。没有完整共同可行 θF，不启动目标臂，不使用 eval，不自动部署或追加轮次。

exit0 只说明实验完整发布。资源/数值失败保留已有前缀；manifest 缺失或截断不能改称完整成功。没有实际可接纳恢复点是允许且必须保留的正常负结果。

## 5. 独立接收计划

已全文读最终接收计划。它要求完整 57 件身份、三 checkpoint 逐词更新关系、三 law / 全 96 行质量门、真实媒体和 root/global-child 分区逐层验收，没有把旧“媒体字节完全不变”的特殊负结果接收直接套到新候选。任何新媒体字节变化都需要独立 codec / target quality 验证，不能继承旧分数。

接收计划给出的另一条整数范数路径在合法 F32 域内成立：h=H·2^-22；|θ|≤3 时 H=2^22，|θ|=4 时 H=0，3<|θ|<4 时 H=2^24−Mθ。绝对梯度写成 m·2^(e−149)，其中 subnormal 的 e=0，normal 的 e=exponent_bits−1。于是 Σ(hg)²=Σ bucket_e·2^(2e)/2^342，乘 2^104 就能与生产者的 2^-446 分子逐整数比较。这是独立于 F64 五 limb 分桶的可实现校验思路；本次没有实施 39701904 词循环，也没有为它预填检查数或把它放进小型 first-dual 预算。

矩阵必须另行说明归约舍入模型；保存 2304 个字和 stream SHA 不自动成为独立重算矩阵或 VJP 证明。τ、cleanup L1、direction、F32 更新、真实媒体、风险值各层尚未检查的部分必须分别留空。完整独立接收器仍须另立源码、输入和资源合同并由 ROOT 审后唯一执行。

README 与更新后的 IMPLEMENTATION_PLAN 已消除“旧 receiver 尚未正常”的过时文字，明确已正常接收 57df26… / e0ed…；也把资源失败的正常未完成前缀与 publication 不完整的 UNKNOWN 分开。新算法源与原科学预算没有随此文档修正变化。

## 6. 元数据检查的证据限度

独立检查 f2fc1f 正常 exit0，完成 96 项源、路径、输入摘要、原预算、菜单及计数一致性检查。此前只读元数据 helper 的 5ea600 因把 sources 字典当作字典列表而 TypeError，exit1；另一次 bd0ad5 因 helper 没有计入 patch 三段之间的两个额外 LF 而报比较失败。4351e5 明确定位到段间换行，18375b 按实际格式完整重建后正常相等。两项 helper 失败及其正常后续均保留，没有修改来源文件，也没有执行候选。

本附录不声称新模型已经运行、功能 fixture 已通过、新 native 范数或矩阵已实算、实际 θF 已出现、运行时间或内存已经测得。最终结果必须来自 ROOT 对原唯一运行及完整输出的接收。

