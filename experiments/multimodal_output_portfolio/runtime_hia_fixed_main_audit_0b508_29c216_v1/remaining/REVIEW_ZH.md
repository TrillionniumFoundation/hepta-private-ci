# 固定 main 0b508：剩余 118 份正文审阅与保存证据读回

## 结论与准确范围

已补齐固定 main `0b508458f7fa0d5b6ac3345eae5100e21929410f` 相对 `c185339f0bdc1cfcd72ea3b63c2d217d32781984` 的全部 176 个变更路径正文。前一份报告完成 58 个变更正文及 9 个未变接口依赖；本包新增 118 个变更正文，3,694,248 字节。两包并集是 185 个完整文件、5,189,309 字节。固定树的 172 新增、4 修改、0 删除与正文并集逐项相等。旧 67 文件报告、其原来的 118 未读清单和所有原证据均未改写。

这里完成的是这一个固定提交差量，不是全部 main 的 22,030 文件，也不是今天最新 HEAD、其他分支全部正文或 main CI。根先前取得的 `f62e010` 是审计材料的发布边界，不代替 main 源码；本批全部 118 件均由正式 GitHub connector 按上述固定 commit 取得原文，核完整字节、SHA-256 和 Git blob 身份。单件最高 772,634 字节，未碰到声明的 2 MiB 上限。

本批 21 个 Python 文件全部全文静读并 AST/compile-only 检查，包含 62 个静态测试函数定义；这不是执行 62 个测试。另完整读取 8 篇文稿、52 个 JSON、1 个 patch、3 个 stderr、1 个 SVG、20 个 NPY、10 个 NPZ 和 2 个 ZIP。正文分类与每件 pin 见 READ_LIST.json。对归档内的嵌套原件作标准库完整读取：92 个 ZIP/NPZ 容器、1,019 个成员、919 个 NPY、74 个 JSON；NPY 共 568,930 个元素，其中 556,750 个数值或布尔词。解压成员累计 7,440,699 字节，所有成员完整 CRC/EOF 和 SHA 均核验。

新增保存证据检查 15,697 项通过，版本/身份/元数据补充检查 569 项通过。这 16,266 项是文件、类型、保存标量和聚合关系的只读核查数，不是新科学试验、forward、物理轨迹、训练或资格案例。没有导入项目候选，没有调用 NumPy/Torch、模型、原生算子、H、Rust、CI 或写 Git refs。

## 一、预算控制器：确实改善了一个有限平均值，但不能抹去 12 个负例

`budget_controller.py` 新增的是明确已知植物模型上的有限常指令近似控制器。它读取 compact 的实际 CTRL 字段，利用当前有噪声/延迟的观测位置、当前目标、剩余冲量和自己的因果历史差分；它没有 Scenario 句柄，不接收真实速度、未来目标或外扰。sensor quality 经 compact 输入门验证，但没有作为已校准后验使用。

离线直接赋值由固定二阶离散植物矩阵计算各剩余时域的二次跟踪与 L1 冲量费系数；5×64 个系数加 4 个 runtime 参数为 324 个 F32 参数，另 1 个 horizon buffer。三份 NPY 共 1,684 字节，所有词、非零计数、连续偏移和 manifest payload SHA 已读回。和原 compact 的 1,438 参数合计 1,762。JSON 赋值记录的 325 个词与 NPY 原词相符。运行时消费这些已保存系数，不调用数值优化器或重新构造矩阵幂。固定算法是在忽略未知未来扰动、将当前目标保持不变、使用常指令近似的前提下求闭式 soft threshold，再按实际剩余预算 pacing；F32 保存与后续滚动执行并不是原真实受扰任务的全局最优解。

新 16 seeds 为 62027101–62027116，与原任务 62027001–62027016 不重合。freeze 明确记录设计已知道原负结果与模型/成本公式；不是不知道旧结果的独立方法选择。一个候选在新 population 前冻结，五臂均 16×64 步。

| 新 population 比较臂 | 保存平均总成本（越低越好） |
|---|---:|
| budget_constant_horizon | 0.168090669640927 |
| zero | 0.1689762863303112 |
| parent_compact | 0.1971743126788611 |
| paced_pd | 0.21247154954294195 |
| observed_pd | 0.254935950792767 |

候选对 zero 的平均差为 **−0.0008856166893842065**，但配对胜/负为 **4/12**，中位差 **+0.03061184560198711**。它对 parent_compact、observed_pd 各 13 胜 3 负，对 paced_pd 为 15 胜 1 负。保存的质量门明确为 none：运行完整性通过，不等于采用决策通过，不声明显著性、跨任务泛化或根 NDU 优势。

本次对 95 成员 `budget_controller_raw_traces.zip` 的五份报告、80 个逐场景 NPZ 和十份完整流全部核对；80×64=5,120 个保存步骤均被解析。按保存词核对各臂相同 exogenous arrays、每行输入 freeze SHA、时间顺序、状态连续、目标/外扰字段、真实施加指令与费用聚合、残余冲量、CTRL 消费记录、64 行候选诊断和全部配对差值。没有调用原 `plant_step`、`audit_trace` 或控制器；没有生成新轨迹。原作者自己的动力递推审计是本包核对的保存事实，其独立物理数值真值未在本轮重算。

五个进程原终态均 exit0、无 timeout，空 stdout/stderr 的完整 SHA 与 index 相符。原编排至报告墙钟 5.61575341400021 秒、全部子进程 CPU 5.420619 秒，包含导入、工件完整读取、轨迹、审计和写盘；不是纯算子延迟，OS cache 未控制。

## 二、旧三档四维参数场的成功和失败仍须分开

这些 `foundation_20261227` 工件是 4 坐标到 14 通道的三状态数值组件，与 `direct_stem_20261227` 的 32 输入、两状态 dense event 模型不同。名称都写 0.1B/0.5B/1B，不可相加或互相替代资格。

| 旧参数场 | 实际参数词 | 保存 field 最大误差 | 保存单头编辑最大状态变化 |
|---|---:|---:|---:|
| 0.1B | 99,550,567 | 0.0006438806360454796 | 0.10634011288444006 |
| 0.5B | 498,550,119 | 0.0002712235038417332 | 0.10634020839554881 |
| 1B | 998,191,653 | 0.00018853204939178747 | 0.10634017844305388 |

本包完整解析每档保存的 1,694×14 actual/reference 字段词，逐项核原 atol=rtol=0.002，核全部通道最大差以及已保存参考的身份。每档另有 128 输入的 LEARN 编辑结果：期望 drive 增量为 0.0625×已保存 uncertainty，实际增量绑定 before/after；CTRL 原字及其余 LEARN 通道保持，64 步保存状态确有变化。这只读重算的是保存数组之间的关系，不是重新生成参考函数、改头或运行原物理 solver。

原报告的每档 56 条、2,688 步完整 field-to-physical 轨迹数组不在这个固定差量中；其聚合报告已全文读取，不能据聚合报告称本轮重验全部物理轨迹。大基座 NPY chunks 也未下载，manifest 全部读取不等于重新扫描约 6.385 GB 原模型。

原 Cell 闭环任务每档七臂、每臂 16×64 步完整运行，aggregate 与 source-before/after、protocol/freezes、30 份配对差统计均核对。**三档全部都是 zero 的保存平均成本低于每个非零比较臂**：zero 0.17113601625981295，原解析 drive 约 0.20120644，格点 drive 约 0.20121，原解析 phase 约 0.32593748，格点 phase 约 0.32594。不能用 field 数值准确或后来新 cohort 的微小平均改善覆盖这些负结果。原 Cell 逐场景 NPZ 在作者主机，未包含在本批 Git 对象；本轮的 80 条完整轨迹来自后续 budget 实验，不冒称原三档 336 条轨迹均已读回。

原小网格 smoke 的 field 和 trajectory error gates 失败，`compact_smoke_comparison.json` 仍为 false。紧凑 1,438 参数/6,392 NPY 字节的实现更快、更准确，只支持这一固定解析任务上的容量选择。SVG 展示的是这套旧 4 维字段/状态基准，不是 dense event stem、GPU 吞吐或整体 NDU 训练性能。

## 三、稀疏规则：真实局部写入，不是自动学得的多模态知识

`sparse.py` 在 compact 上增加最多 64 个有明确领域的 tent/shoulder 规则，轴、范围、方向和 14 通道增量有准入门；只允许边界 shoulder，至少一维严格局部化。对同角色、相交 support 的相反符号规则拒绝；仅接触边界的零激活情况允许。增量总绝对值有保守上界。输入仍是原 4 维，规则来源明确为 programmer-specified。没有训练或新目标获取。

实际候选为 3 条规则，60 参数、9 routing buffer、12 NPY 共 1,812 字节；与 base 合计 1,498 参数。已逐块核所有词和 manifest。保存输出包括 282×7=1,974 个样本；本轮读回 actual−base−expected 最大差 2.220446049250313e−16。1,846 个零 support 或无关角色样本的 base/sparse 输出原字完全一致。64 步保存状态最大变化为 0.1315242087632763。没有重新运行规则计算或状态更新。

activation/cold reload/old-state rejection/rollback 均有明确模型身份路径，源码拒绝错误 base、routing、shape、dtype、provenance。其 version/revision 是研究本地语义，不等于生产 Cell owner 授权。规则外单步不改字段不能推出走过激活区域后的整条状态轨迹被“撤销”；状态的历史依赖仍存在。它也没有完整 NDU 目标的全局反向端口。

## 四、事件 stem 与会话历史：新取得的证据补齐了什么

25 成员 `direct_event_reports.zip` 包含完整四档 manifest、三档功能 JSON、头 metadata 和流；已完整 CRC/EOF/SHA。可与前包 canonical 对应的 9 件全部逐字相同。三份实际 `head_edit.npz` 的四个 F32 数组均完整解析、绑定父 manifest 和 `arrays_sha256`；其他三个 head 行的原字保持，目标行实际改变。没有三档完整 hidden/forward NPZ，所以不通过这四数组重造锚点输出。

历史 v1 头安装代码的部分“bytes_exact”字段来自 `np.array_equal`，此谓词一般不区分 +0/−0。本包对保存的未改头行使用了原始字节比较；这不能把历史安装函数提升为任意 signed-zero 场景的强逐位证明，也不否定已经保存的有限功能通过结果。未来强逐位接入应另版明确 dtype/shape/raw bytes，保留原结果。

session v1、v1.1、v1.2 的报告和 test stderr 均已全文读取。v1 原门是数值 array_equal；v1.1 改严格 dtype/shape/raw bytes 并拒绝优化模式；v1.2 再将旧 v1 来源合同改为显式固定 current reporting-v2 的 5 数值文件和 6 支持文件。旧两版在旧来源栈上的成功不自动承认当前 v2 stack；当前兼容性由独立 v1.2 实际记录支持。

三组保存 metadata 均为 baseline、prefix、resume 三个不同 PID，7 事件分 3+4，generation7、未编辑 head。十输出比较和十身份拒绝字段、原日志与全阶段 exit0 均一致；历史总墙钟 35.69158398699801 秒、子进程 CPU 106.71301500000001 秒。相同 snapshot/raw 哈希是三组报告的交叉一致性；约 198 KiB snapshot 和各 output NPZ 本身未在本批取得，不能称独立重新解码其状态数组。

12 项 failure-recording 单元测试的原记录通过；另有真实 CPU smoke 正常返回与实际 CPU forward 后注入 RuntimeError 的失败。该失败保持 failed/false，报告显示 10 份累积数组落盘、NaN 测量采用 JSON 标签，traceback 保留。两个 NPZ 仍仅有原报告中的 pin，本轮未重新取其正文。不能把故障记录器测试等同三个大模型在 reporting-v2 下重跑。

## 五、保全与执行边界的可修项

本批没有发现会使这些**已保存成功原件**互相矛盾的确定错误；但下一步应用不能从成功档案推导以下未具备的能力：

1. `budget_task.worker` 和 `cell_task.worker` 的 source/freeze 前置失败在主 try 之外；单场景完整计算、独立审计及多项 assertion 都在 `_save_scenario` 前。`qualify_sparse` 也是计算/断言后才统一保存数组。因此异常时已产生的数值前缀可能不完整。其“保留所有成功/失败”文字不能解释为每次算子返回均先持久化。新部署若要求全返回保全，应先保存请求/原返回、再断言；不能回填旧失败。
2. budget/cell 的 child timeout 是父进程 wait/kill，线程环境有设置；这几份源码没有同时建立完整的 AS/CPU 硬上限及每次返回持久 frontier。原成功耗时不是将来完整 NDU 矩阵能在固定 quota 内完成的保证。
3. qualifier/report 文件有不同程度的 file fsync、普通写入、NPZ fallback；只有 session snapshot 的特定原子发布明确包含父目录 fsync。不能把一个 snapshot 的掉电语义推广到全部实验原件或 owner commit。
4. 来源哈希、冻结 JSON 和模型标签约束本次载入与记录，但不是绝对无先验接触数据的外部认证；本审保留源码和原件能够证明的边界。

这些属于未来 profile 的实现或表述要求，本轮未修改作者源码、门限、预算或旧证据。

## 六、NDU 多模态训练和 CPU28/N7 的具体接线差距

此前七端口表 `runtime_hia_latest_hia_main_f62e010_v1/INTEGRATION_MAP.json` 仍有效；本批补齐的 118 件没有新增生产 `codex-rs` 调用，也没有直接把 dense event/compact/sparse/budget controller 注册到现有 NDU 和 CPU28/N7 路线。

| 已有真实实现 | 可复用部分 | 仍需新 profile 明确实现并验收 |
|---|---|---|
| compact/sparse 的 4→14 字段 | 完整 F32 工件、局部规则、角色字段、局部版本拒绝 | 将哪四个可见变量映射为字段、单位/缺失性、目标、费用和公平 Direct/static 对照；不能替代 768 embedding/S400 |
| 32 输入 dense event stem | 冻结权重读入、两状态流式/scan、有限头编辑 | 独立 public768/S400→32 投影；返回全部事件 state/tape；明确可训练 blocks 和完整 NDU cotangent 汇总，保持 hard codec 边界 |
| 预算 readout | 原预算施加、实际费用记录、因果观测/history、80 原轨迹 | 真正 NDU 动作菜单和 utility 目标；非恒目标/未知扰动的有限检验；不能将常指令 surrogate 最优称 Merton/NDU 全局最优 |
| session 快照 | 原字 b/ready、cursor、source/profile 绑定 | 原生产 owner 的 writer epoch/CAS/fencing、并发父子 fork、未知调用 reconcile 和真实 RuntimeReceipt；session generation 相等门不提供这些权限 |
| 当前 HIA 三状态 phase | 64B signed-Q24 状态、32 次二分、原 Core/ELF/table | 继续作为独立固定点算子；不能标成两状态 dense event、F64 C0/VJP、所有模态 encoder 或完整 IEEE 图原生 |
| PFT / SharedEncoder / Neuron | 真实 4096 sharing、512 输入、256 representation、16×64MiB V1 owner 门 | 额外投影/分片版本和完整工件 owner；0.5B/1B 不能挤进旧 16-owner 门；不可将 Q24、F32、F64 词按位置重解释 |

当前 CPU28 的固定模型、15 assets、环境 lock、28 公共输入及 N7 的旧数学/费用/target-release 合同均未因本审而变化。是否采用上述组件是新的明确研究目标，不是当前 encoder 运行恢复的前置要求。

## 七、未覆盖、失败保留及交付定位

未覆盖的是：固定 main 其余未变文件；其他三个 branch 的实际完整 diff/实验（BRANCH_FOLLOWUP_INVENTORY 的 capped 300 路径仍只是历史范围）；外部大基座 chunks；三档 event 全 forward NPZ；session raw/snapshot NPZ；reporting-v2 raw NPZ；原 Cell 三档逐场景 raw NPZ；实时 HIA manifest、runtime/toolchain、生产 CI。`compact.py`、旧字段 `model.py`、`program.py` 三个未变依赖在两包 canonical 中未全文取得，虽有原源 SHA，但不据调用处审阅冒称已审这三个实现的全部内部行为。

作者原负结果、注入失败、旧 v1/v1.1/v1.2 区别均原样保留。本审自有第一版读回脚本在 AST 阶段因一处缺括号失败，零核验执行；V2 仅补括号，完整通过。元数据补充 V1 在 350 个已通过检查后因将版本标签 v1.1 当成目录名失败；V2 采用已保存的精确 v1.1→v1_1、v1.2→v1_2 映射后通过 569 项。旧失败脚本、原终态和部分检查均保留，不混入最终通过项，不把它们记成科学失败。

主要机器可读原件：`READBACK_118.json`、`saved_readback_v1/{RESULT,CHECKS,ARCHIVE_INDEX,NPY_INDEX,JSON_INDEX}.json`、`metadata_readback_v2/{RESULT,CHECKS,COMPLETE_BODY_COVERAGE,STATIC_PYTHON_SCOPE}.json`。所有新的 Git 请求/返回在 `fetch/`；全部 canonical 正文与 pinned blob 一一对应。FINAL_REVIEW、READ_LIST、DELIVERY_INDEX 和 HANDOFF 仅索引这些完整原件。repo_audit 本片因根主线任务没有承接 budget 三源同行审阅，本包不冒称获得该 peer。
