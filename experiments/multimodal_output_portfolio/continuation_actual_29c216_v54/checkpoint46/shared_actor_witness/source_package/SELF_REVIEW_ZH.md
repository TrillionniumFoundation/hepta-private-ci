# 作者交叉自审与明确未审范围

本记录是作者源码自审，不冒称独立同行或实际 PASS。

## 原字保留

`COPY_MAP.json` 逐件记录冻结 DS 运行依赖与依据、原 gate 的完整绝对来源、bytes 和 SHA。复制的运行模块只有原 inert graph/word/tuple decoder、I/O、whole archive/segmented reader 与固定 namespace；没有导入 parent value、codec、模型、native 或完整物理 reader 的数学入口。CLASS_REGISTRY 原数据依赖完整在目录内，原 hash 门保留。

旧 gate 完全原字。它使用自己的 pairwise variance 和 square-check 实现，不读 generator 的 centered variance/isqrt 函数，也不以新 RESULT.passed 字段为证明。

## 主动核查的调用链

`EXTRACT_DS → wa_admission → 原 Archive/SegmentedArchive → 原 Retained/GraphView`：根实际 flags 是必要前提，不替代完整字节、normal、source-close、member/ACK/CAS 读取。metadata 采用 Python 保留大整数；完整 H content text 原字落盘。

`MAKE_ACTOR → infer_current → features`：只允许当前资源与过去历史；五个 head 的同一矩阵对所有请求复用。不会打开含 hard 的 GRAPH 或 teacher 文件。完整 source-tree 字节检查会读源码文件，不会把这件事误写为“actor进程完全不做其它文件读取”。

`MAKE_WITNESS → Work`：对三表分别递归，所有 flow 使用同表孩子；Q 费用和 root/initial 分开；全动作 optimal 与原动态 teacher 值逐分式连接。baseline/proposal 是新 fixed policy，没有借用原 actor/teacher 的选择。

`VERIFY_ROUTE`：另写九特征与五 head 分数计算，逐节点/每可行动作核 first-max；所有 graph 值、费用、p、history 与 gate 输入全等。没有读名为“passed”的摘要就跳过文件。新 scalar work 计数按实际 flow action 个数重建；没有把 isqrt 说成 0。

`wa_io / wa_chain`：create-only、预写不可退款、UTF8/depth、完整 namespace、全部原 bytes、source before/after、输入 token close、work 和不能被异常处理吞掉的 hard-close。任何源码/原件/时间/资源失败均保留现有前缀，不覆盖、不重试、不自动 dispatch。

## 限定或仍待实际的事项

- 新 source 没有实际运行；没有动态 import 测试、风险函数测试、gate 测试、模型调用或 H 作业。
- 当前 scalar extractor 继承原独立完整 DS reader 的物理与 codec 资格；未重复全物理/ABI/目标门语义检查。它重新读全部 archive 字节，并独立连接所使用的实际 scalar records。
- 900秒/2GiB 提取帽是有限 fail-closed 合同，不保证最高51GiB archive在所有文件系统上必能成功；输入/资源不足必须真实失败。
- `ALL_ACTION_Q.json` 仅是完整生成显示；route 不声称已独立逐Q验证该显示。权威数值准入是原 gate 对 GATE_INPUT 的独立重建。
- 三个 actor case 是固定 source prototype，未训练、未测真实在线 rollout；输入省略信息可能造成不可避免 regret，不能冒称 Markov充分性。
- 所有数学结论仍限于已证明不变盒、固定合法图和 fixed μ。没有 hard-codec/IEEE 导数资格、全参数全局最优或泛化声称。

## 本轮未冻结草稿中发现并修正的边界

1. 增加 CLASS_REGISTRY 原件和完整 inert import 闭包，避免只复制 Python 漏掉 import-time 数据。
2. root actual admission 增加本包 source MF，不能用同一原DS准入静默批准另一个新实现。
3. 允许真实合法 Stop-only 图无 flow/law；不靠预期完整211形状制造不必要失败。
4. 完整 child-map 返回、前驱 identity、target release 和 hard/value ACK 顺序同时接回，未仅按字符串 key 推图。
5. actor 只有 `VISIBLE_GRAPH`，实际 reward/teacher 文件由后继评价入口另读；source-only 设计不伪装实际访问隔离已测。
6. repeated-read 与末次 input token 检查、source closure、stage namespace 有显式有限扫描帽，失败写预算不会退款。
7. 原 `Retained.decode(record, validate=True)` 的真实返回是 `(value, typed_report, dense_report)`。本包显式解包三项，要求两个报告 passed，并保存每个重新解码的完整报告。只检查 ACK/header 而不重新 materialize 的原物理记录另列 `ACK_only_sequences`，不称全部 selected entries 已重新 typed 解码。

上述修正均发生在本包首次冻结之前；没有改动任何此前冻结来源。

