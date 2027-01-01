# 独立 HCSN 架构分支补查：移动端、直接构权与多模态结果

日期：2027-01-01（America/New_York）。这是本轮对既有研究结果的只读补查，未重新执行这些分支的模型、设备任务或旧资格实验。

## 当前分支身份与覆盖

依据原仓 [分支范围审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1510daf1e67a322a6983f7b7cd79adb5b3c2487b/research/hcsn_rollover_review_20261228/BRANCH_SCOPE_ZH.md)确定六条直接相关路线，重新读取实际 ref、Git commit 时间，并分别与主线 `1510daf1e67a322a6983f7b7cd79adb5b3c2487b` 比较。
日期使用实际 committer 时间，不用分支名日期推断新旧。六条均为 diverged；ahead/behind 仅描述祖先关系，不证明代码从未被 cherry-pick 或以其他方式实现。

| 路线 | 当前固定 head | 实际提交时间（America/New_York） | 相对固定 main ahead / behind | compare 返回路径 |
| --- | --- | --- | ---: | ---: |
| renewal-evidence | `9aa6cccb65760ae3d9260a7a61d0a7549063c3fd` | 2026-12-29 10:24:54 | 359 / 3166 | 300，非完整清单 |
| episodic-direct-memory | `1452730c67aef257712ea090267a82aef66c8fe7` | 2026-12-28 17:27:03 | 16 / 3183 | 61 |
| material-inputs | `55cbc64fe18be113759c03a875c8c4f9d48c2348` | 2026-12-28 15:05:31 | 21 / 3183 | 71 |
| direct-programmed | `f96ac595e14585f6d0046560e5a5497211817065` | 2026-12-27 21:29:31 | 85 / 3237 | 300，非完整清单 |
| rsi-stem | `143a05e75e0c2bc3bb2b7d23196316dff5968eb0` | 2026-12-27 09:42:12 | 44 / 3237 | 300，非完整清单 |
| razr-gles | `130c44604691e5fdd91f0ab4fd521f962c58416b` | 2026-12-31 19:15:14 | 55 / 3183 | 300，非完整清单 |

相对旧补查，renewal-evidence 从 `c56e4c4e` 前进 341 个提交；Razr 从 `3c6601d5` 前进 54 个提交；其余四个 head 未变。当前六条分支的比较与全文摘要阅读不能代替全部 6,562 个分支的语义审计。compare 返回 300 个路径且 `too_large=null` 时，未将列表当作完整差异。

## 1. 直接构权大模型与可执行权重程序

[direct-programmed 固定 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/tools/hcsn/direct_programmed_stem_20261227/README.md)已提供三档真实 F32 构造：100,807,692、503,654,412、996,651,532 个元素。十二个受保护规则同时具有紧凑仿射实现；数亿参数来自小型解析描述。CPU 构造与 GPU 前向资格分开，输入仍是已声明的 32 维结构化数值。

其结构化执行保留了被拒绝的 fully_factored 结果，也提供保留原输出矩阵的 fft_dense_out。后者依赖父模型输出张量；不能将其较小因子文件改称独立十亿参数知识模型。本轮复用其“参数程序、真实字节、独立状态与紧凑对照”的方法，不重新生成冗余大数组。

episodic-direct-memory 的当前 ref 未变；原分支审阅记录了 32 维、最多 4,096 行的精确 K/V、来源、到期和撤销。material-inputs 与 rsi-stem 原有 typed loader 和保护锚点工作也仍应保留。此次对这三条路线更新的是 ref 与祖先关系，细部结论沿用已标明的旧审阅，没有虚构新的源码执行。

## 2. renewal-evidence 的新结果改变规模取舍

固定 [PROGRESS_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_evidence_20261228/PROGRESS_ZH.md)及 [README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_evidence_20261228/README.md)记录的后续工作包括真实字节读出、语音、静态图像、可撤销读出程序、原始 Rust 消费和 HIA 数值链。以下是该分支保存的历史结果，本轮没有重跑：

| 任务 | 分支记录 | 对当前架构的影响 |
| --- | --- | --- |
| 新说话人口述数字 | 跨说话人 360 条中原版 193、三档各 269、双指数平滑 269、DTW 276；0.5B 与平滑器在合计 1,080 项选择相同 | 保存时序能力，同时保留平滑器与 DTW 强基线；没有宽度晋级依据 |
| BANKING77 | 3,080 个官方测试输入中直接程序正确 1,928，与紧凑程序相同；已有表示合并的信息无法靠扩宽恢复 | 原始输入表示是独立 blocker |
| 静态图像 | 512 张图的 3,072 次比较全部落后直接 DCT | 不把重建头当通用视觉理解 |
| 七节点循环 | 指定时延、量化域下收缩上界约 0.94475，保存 86,400 对状态转移 | 可研究组织动力稳定性，稳定不等于任务收益 |
| 跨代消费 | 独立进程试用保存 12 次实际提交、6 次去重重放；局部距离改变，最终类别未变 | 可以复用版本切换与回退工程，不能计作下一代能力提高 |
| 普通调用总成本 | 两组 16 路平均窗口约 9.86 / 8.73 秒，8 次均未达原 4 秒门 | 模型外调度、验证与持久化要计入 NDU |
| 多轮改进器 | 后续三序列 6 组均未通过完整收益条件 | 暂不采用开放的自动晋级 |

分支自己的最新结论是以紧凑双时钟做四路决策、以 0.1B 作整网数值参照；尚无需要 0.5B 或 1B 的任务证据。它比“只做了两事件仿射 HIA”更完整：后续链包括 RMS、物理通道、门控、残差及实际改权，但宿主仍承担加载、布局、调度、核验与部分决策。不能以本轮四相组件的有限原生范围描述所有旧 HIA 成果。

## 3. 手机 GPU 与 NPU 必须按具体模型分别记账

### 4092 参数旧模型：已存在一条普通 App NPU 成功

020 的 [实际设备工程报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/130c44604691e5fdd91f0ab4fd521f962c58416b/tools/hcsn/mobile_razr_20261227/candidates/020/npu_notes_business/actual_device_acceptance/ENGINEERING-REPORT.md)与 [结构化摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/130c44604691e5fdd91f0ab4fd521f962c58416b/tools/hcsn/mobile_razr_20261227/candidates/020/npu_notes_business/actual_device_acceptance/ACCEPTANCE-SUMMARY.json)记录一条完整 Notes 任务通过创建、写入、保存、重开和内容回读。使用既有 4,092 参数 HCSN，32 输入、64 状态、28 头；此设备验收没有修改模型权重。

实际普通 App QNN 2.37 HTP 完成 1 次 probe 与 12 次业务 forward，GPU forward 和 CPU fallback 均为 0。6 次声明选择与独立 CPU 重放一致，业务 HTP type 3004 中位为 1,966 微秒。该数据来自一条任务，未测能耗、长期热状态或稳定分布。第二条任务仅验证 idle retire-and-drain，未观察正在执行 QNN 时的并发取消。

因此，完整审计不能写成“手机 NPU 从未用于真实业务”。同时，这一旧模型任务的成功不能归给新的 316 维干细胞、此次四相模型或任意 App。原组件较早的 PUBLIC-NPU020-R4.md 保留当时 device pending 状态；后来的 actual_device_acceptance 才是此项历史验收依据。

### 316 维新状态与独立读出：Adreno 数值验证已做，App 采纳未做

021 的 [GLES 实机报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/130c44604691e5fdd91f0ab4fd521f962c58416b/tools/hcsn/mobile_razr_20261227/candidates/021/leased_stem_phone_gles/README.zh.md)记录 Adreno 830 的 41 行轨迹、451 次 dense 派发与完成、18,163 个标量比较。最大状态误差 `3.8400384594350356e-8`，最大手机读出误差 `4.7448746043343704e-7`，固定 `atol=rtol=3e-5`。518.54651 ms 为包含加载、比较和清理的探针总时间。

原 37,380 个 F32 系数与 30 个 F64 慢记忆参数保留，完整状态为 316 个 F64 值；另加 28×71 的手机读出。只有 CLICK、SET_TEXT、FINISH 三行有监督，其余 25 行为零。原完整成功独立 Notes 留出仅一条，其 5 对动作比较通过；另外两段轨迹是设计数据。状态父节点来自原已验证历史，因此是离线重放与硬件数值资格，尚未由新读出闭环选动作。

[直接编辑 r2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/130c44604691e5fdd91f0ab4fd521f962c58416b/tools/hcsn/mobile_razr_20261227/candidates/020/renewal_phone_readout/masked-readout-r2/README_ZH.md)区分 5 个 target、618 个 protection 和 21 个 unknown 坐标，实际 Java/F32 目标残差约 `4.66e-9`、保护差约 `1.08e-8`。未执行候选没有被强行标成负例；三行合计仍有 159 个未辨识维度。应复用这套输入与保护合同，扩大真正的新任务证据。

### 316 维 HTP scalar 候选：新的设备门仍开放

[Hexagon R4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/130c44604691e5fdd91f0ab4fd521f962c58416b/research/android-background-hcsn/hexagon-dense316-scalar-fp32-r4/README.md)与 [数值合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/130c44604691e5fdd91f0ab4fd521f962c58416b/research/android-background-hcsn/hexagon-dense316-scalar-fp32-r4/RUNTIME_CONTRACT.md)针对新的 316 维模型。R2 的 12 个设备图 finalize 成功，但首个 execute 返回官方 SET_PROFILE 错误 6006，成功执行为 0。R4 改为 BASIC profiling 后完成 HOST 验证；新的设备执行仍 pending。

该路线是独立 scalar FP32，ARM F64 状态与特殊函数仍保留，不是已完成的 HVX/HMX 加速，也不能继承旧 4092 参数模型的 Notes NPU 成绩。

### 当前手机业务缺口

[021 实际安装与失败报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/130c44604691e5fdd91f0ab4fd521f962c58416b/tools/hcsn/mobile_razr_20261227/candidates/021/README.zh.md)保留京东 `GENERAL_APP_CHILD_UNAVAILABLE`、携程 `HCSN_SEARCH_LIVE_PRIVATE_ROUTING_ORIGIN_REQUIRED`。两项均未验收成功；后一项记录的待解决方向是输入准备消耗选择凭据有效期，未发现主屏占用阻塞证据。完整纯源码冷构建还存在继承类／OCR 原稿缺口。

## 4. 对本轮干细胞实现的决定

1. 共享多尺度核、完整状态和版本合同；按任务选择精确 phase、确定年龄或明确参数后验，不强制所有细胞使用同一内部动力。
2. 复用已有真实手机 feature／effect／readback 合同以及 GPU/NPU 宿主接口。新的模型和权重必须重新经过独立任务与硬件数值验收，旧接口成功不能代替新模型成功。
3. 本轮四相组件专门解决完整相位后验、显式物理时间和真实 typed journal 消费；它不是上述手机大状态模型的替代发布。
4. 将已知权重程序、保护约束、实际参数字节和失败记录统一索引。先完成消费者和新任务收益，再决定扩大参数，保留原独立分支，不进行内容不明的合并或删除。

本页只读归并已有证据；统计量和原始原件身份来自固定分支，未计为本轮新增训练、GPU/NPU 执行或成功业务数。
