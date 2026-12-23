# Pocket4 当前 catchup 状态：只读投影定位到 E5

## 结论

在 **2026-12-22 19:14:23.418611 UTC**（**14:14:23.418611 America/New_York / EST**），一次获审的只读诊断完整读取当前固定配置来源及 OMS journal，首个业务拒绝条件为 **E5：accepted submission 没有合格完整 execution，也没有合格零成交取消**。

原 H `1a29f2cfe56-d253-c42b` 为 **durable success / exit 0**，表示诊断完成；诊断得到的业务结果仍是 **E5 拒绝**。这不表示生产 runtime 已通过或服务已经恢复。

本次没有调用生产 `Replay/Init`、服务、broker 或行情接口，没有模型、训练、配置/账本写入。账户、现金、订单标识和 journal 正文只在 Pocket4 进程内存中用于比较，没有输出或上传这些原值。

## 保存记录具体说明了什么

固定 journal 共 **53,092,563 B、47,519 条记录**，完整流读、解析后，按原源码的 checkpoint、来源、合约和五类生命周期事件规则选中 **3 条**，所保留字符串合计 **763 B**。

| 保存投影项 | 数量 |
|---|---:|
| submission orders | 1 |
| acceptance records | 1 |
| accepted orders | 1 |
| execution records | **0** |
| status records | 1 |
| completed orders | **0** |
| 合格 zero-fill cancelled orders | **0** |
| E5 evaluations / violations | **1 /1** |

E1–E4 和 E6 的 evaluations / violations 都为零。前四项没有合格 execution 可进入，E6 则在 E5 提前返回后没有到达；零计数不等于分别完成了反证。submission / acceptance 的先行身份门已经走过，原输出没有记录缺字段或 execution 跳过原因。

因此，当前保存证据中的一条 accepted order 尚未满足这段恢复逻辑的终结证据要求。**不能由此断言现实中没有成交。** 选中范围以外的历史、未持久化 callback、实际 broker 状态和订单当前状态均没有在本任务中新查询。那条 status 为什么没有形成合格零成交取消，脱敏输出没有细分其状态值或关联字段，不能补猜。

## 与原错误码的源码对应

固定安装来源为 heptatrader `9682ccade08f936c1ffe48952e3036d06244a684`。`ApplyIbPaperFxCashRestartCatchUp` 在最后遍历 accepted submissions：若不在 `completedOrders` 且不在 `zeroFillCancellations`，设置 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`。本次独立程序保留原顺序及这一条件，结果定位到这个赋值点。

- [原 E5 条件](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp#L303-L309)
- [原输入筛选和最终调用](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_execution_runtime_state.cpp#L383-L444)
- [六个同码赋值点、安装身份边界与原 v1 保留失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/34e0255ed59aa47567c3c1f86d365de43942d8ae/research/wsp_pocket4_catchup_source_diagnosis_20261222_0b80/README.zh.md)

原 CLI 只打印顶层 reason 并返回 exit 6，已有短服务日志没有分支或原调用输入摘要。本次结果能说明当前固定配置来源的完整投影，**不能追认为某次历史 exit 6 的同批输入**。它也不是完整原生 parser / runtime 的形式等价证明；代码限定正常 binary64 输入子集并对不支持格式停止。

## 当前文件身份与稳定性

| 角色 | 完整读取字节 | 本次完整 SHA256 |
|---|---:|---|
| execution.env | 1,162 | `75380e4d6fc9496b5b8300e96f7f09d50e2baebce03739ec5232151d9db88e5a` |
| HFX baseline | 119 | `ab063e6158c1a81f6399aa0ad39c6b0e6dda2e2e39e40966a30b5699936603d1` |
| restart checkpoint | 192 | `d8cd76d6474bd318bbc30b7be80399fbb017f58cd8ec755bb9f942b17e57b447` |
| OMS journal | 53,092,563 | `1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80` |

物理正文总计 **53,094,036 B**。journal为 plain JSONL，非 gzip；decoded 字节数与 journal 物理字节数相同。四个描述符及原路径均通过本次前后完整 stat 相等检查；多个文件分别稳定仍不等于全局原子快照。

前三个完整 SHA 与 v1 已读值完全相同。journal 相比 v1 的 dev / ino / size / mtime / owner / mode / nlink 都相同，**ctime 不同**；本次前后 ctime 本身稳定。没有观测到修改 ctime 的主体或操作，不能据此认定它是某个服务动作。旧 journal 当时没有正文 hash，旧 ctime 不作为内容身份或准入依据；本次首次完整 SHA 只绑定当前读取内容。

源仍从固定 `execution.env` 解释必要 context 和两个目录，不读取当前进程 environment，也不宣称重建完整 systemd 覆盖规则。`historical_exit6_input_identity_proven=false`、`current_process_environment_reconstructed=false` 和跨文件非原子边界均原样保留。

## 为什么有独立 v2

原 v1 H `1a29f22796c-d253-c33d` 在读取 journal 正文前，因 53,092,563 B 超过冻结的 16 MiB 帽而 durable exit 1；0 journal 字节、0记录、0谓词。该失败已在固定提交 `34e0255e…` 完整发布，没有被本次成功覆盖。

根据这个资源发现，经完整静审后另冻独立 v2：物理帽改为64 MiB，decoded64 MiB、记录数65,536、单行256 KiB、选中8,192、选中字符串16 MiB、输出64 KiB等仍有限。journal仍要求原已见精确size；前三文件再核原SHA。旧stat只比较输出，本次前后全stat严格稳定。

v2也保留了一个**未执行**的早期草案：它曾把历史完整stat向量当作准入门。ROOT指出旧ctime不能绑定未知旧正文后，该门在执行前修正，相关最小差分一并保存。没有先运行这个草案，也没有用失败反馈改变业务谓词。

`classify`、`journal_events` 和其它业务解析/隐私函数与原获审 v1 的AST相同。只有资源检查、输入身份/历史比较、流读后旧hash核查和main资源设置有变化。源文件名仍保留准备期的 `.DRAFT.py`，实际执行绑定其完整字节；授权和运行身份以 `PROTOCOL_FROZEN.json`、根审阅及原H回执为准。

## 实际成本及原终态

| 项目 | 保存值 |
|---|---|
| 唯一新 key | `wsp0b80-pocket4-current-catchup-predicates-once-v2` |
| 原 H | `1a29f2cfe56-d253-c42b` |
| 原终态 | succeeded / exit 0 / durable=true；非取消、非超时；automatic_retry=false |
| 原输出 | stdout 5,850 B；stderr 0 B；完整、已同步、无截断 |
| 自 CPU | **1.735322532 s** |
| wall | **6.981593739707023 s** |
| 单进程峰值 RSS | **21,032 KiB** |
| 业务副作用计数 | 服务 / broker / quote / Replay / Init / 模型 / 训练 /生产写入均为0 |

冻结资源为CPU40/41秒、成功CPU<39秒、成功wall<180秒/alarm190秒/H210秒；单CPU affinity、25% CPUQuota、nice19；AS384 MiB/H MemoryMax512 MiB。终末数值在 RESULT flush 后采样，后续 TERMINAL flush 和预算检查由原 durable exit0共同闭合。没有把低实际成本当作新重跑理由。

## 交付与复核

- 实际源：32,994 B，SHA256 `eace95d6f03c46c6a0155c140fc82dbe2655758030ccf801cae65ac38e69133c`。
- 冻结协议：7,773 B，SHA256 `fb75a0f52e2ca203671bfebe9fca8902b3fe0117d20ddb6918addb8e7228ba22`。
- 原 stdout：5,850 B，SHA256 `ecefe361ca1908642835658cf36a1fda0d4f13080283fe12aeb6cb7150c091e5`。
- `RESULT.json`：7,152 B，SHA256 `fcdc9c2615cf28204a7ac5cbb7e8f6ec1724fe85c3a8c14d4cf6bf3ad858fa90`，为原 stdout 的完整格式化RESULT，原stdout一并保留。

公开文件包括源码、协议、差分、审阅、脱敏结果和原H控制记录，不含env/HFX/OMS原文。本地恢复核验只核保存字节，没有重新执行predicate。Library配额限制仍在，本次不宣称新增Library保存成功。

ROOT另行直接读取同一个原H的完整status、5,850 B stdout和0 B stderr，确认E5计数、四文件本次完整stat稳定、journal新SHA及历史ctime差异。该独立回执 `ROOT_ORIGINAL_H_READBACK.json` 一并交付；没有发起第二次诊断或重算业务谓词。

本项停止在只读根因缩小：当前 accepted order 缺恢复逻辑认可的终结证据。现有材料不足以安全合成成交或取消、改现金基线、删订单/账本，或放宽准入门；本次没有执行这些操作，也没有继续服务修复或追加读取。
