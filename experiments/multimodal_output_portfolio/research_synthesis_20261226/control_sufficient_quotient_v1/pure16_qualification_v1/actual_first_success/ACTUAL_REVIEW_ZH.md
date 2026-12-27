# 商状态 Fraction Pure16：唯一实际运行的完整只读核验

## 结论与来源

冻结的 16 组有限 Fraction 资格实际全部通过，五个预设拒绝均作为预期异常完整保留。没有新增候选、参考函数、资格或模型调用，也没有重放此前的 Pure18、LP、C0 或树。本次只读核对支持本小型纯数学实现的声明范围，不证明自然输入满足商状态充分性，不证明 learned8 的完整 NDU 链或硬输出收益。

实际源为 443 提交 `1254fda40afc5ffceab9281a6b32e033e7b7a161`，source manifest 为 `7c9ea3fda3acc83495d8175841aebfbd89034398667b240e4f56660baa29aab4`。唯一 normal job 为 `1a2b50537d4-d253-3738a`，首次 key 未复用，状态 succeeded、exit 0、complete、durable，stdout 213 B、stderr 0 B，无截断、超时、取消或日志错误。原始请求、START、终态及完整两流均在本包 `normal/`，与远端保存的请求、START、publication 逐字相同。

normal 的创建与终态原时间字分别为 `1798333347796` 和 `1798333348492`；science 自报耗时 `157814656 ns`。normal 保持原 60 秒、1 CPU、512 MiB、nice 15；science 保持原 15 秒协作、CPU 10/12 秒及 AS 256 MiB。上述时间不是普遍实时完成保证，也没有用本次很短耗时扩大资格。

## 原始结果、归档与日志链

| 原件 | 字节数 | SHA256 |
|---|---:|---|
| RESULT.json | 824 | `71d8ab93dbe35d93e0b1085b32a0c53005f6e31a0d6b32c566a89465bb853591` |
| PROCESS.json | 868 | `21969ebc7a8fdd5c5a0aa55dfb1b129b385c126f0c987f29ce03beda9c01c811` |
| RETURNS.jsonl | 49,374 | `de1fa05d17daee98ef3abac3516cac583096d59a66732e5974a69bfdd1f35989` |
| FILE_MANIFEST.json | 924 | `5b7e828a21589c21c23c540634081981f75f6dcbe309f208d3d96cd21f71823e` |
| 完整 original ZIP | 24,954 | `33b9f3b00ba36ff69303ad465482b8bcd2901e48942696bfa20d4e7b64684aab` |

正常 h 原始读取从 offset 0 到完整 EOF；长度、版本、chunk SHA、独立 file_info 整 SHA 和 normal stdout 的 archive SHA 一致。七个成员均完整读至 EOF，逐成员 CRC、尺寸及完整 SHA 通过；FILE_MANIFEST 覆盖的六成员逐项匹配。独立读取的 RESULT、PROCESS、FILE_MANIFEST 与 ZIP 内原文逐字相同。

SOURCE_ORIGINALS 保存全部七份 payload 原文、manifest、actual publication 与解释器身份；七份原文逐字匹配本机冻结源。SOURCE_AFTER、运行前 manifest 与冻结 manifest 逐字相同。解释器绑定原 `/usr/bin/python3.14`，没有把本机只读 Python 解释器冒作科学环境。

全部 92 行原始 journal 的紧凑 JSON、换行、序号与前向 SHA 链逐行通过。尾 SHA 为 `325419a2f44ae59e12f9f6517d26bb2fc62a4d55c0154301d3a2b25fe535321b`。每个 REQUEST 后有对应 RETURN 或 EXCEPTION；CASE_EVIDENCE 先保存，再由 CASE_RESULT 记检查通过。无未配对调用、残缺尾或封口错误。

| 事件／计数 | 实际数量 |
|---|---:|
| CASE_REQUEST / CASE_EVIDENCE / CASE_RESULT | 各 16 |
| REQUEST / attempted | 各 21 |
| RETURN / retained_returns | 各 16 |
| EXCEPTION / retained_exceptions | 各 5 |
| RUN_START / RUN_RESULT | 各 1 |
| 完整 journal records | 92 |

原 RESULT 的 `reference_evidence=16` 指每组证据对象。独立 reference 函数实际返回六份：K01 两份、D02 一份、C01 一份、F01/F02 各一份；它们保存在 CASE_EVIDENCE 内，**不是另外六个顶层 RETURN**。本包导出六份原返回及原行 SHA、seq、精确字段路径。16 组完整原始行、21 次请求及结果也单独保留，均可回到完整 journal。

## 十六组覆盖与独立保存值复核

只读 stdlib Fraction 脚本对保存输出和显式闭式恒等式做 50 项有理核对，没有调用候选或其 reference 实现。连同归档、源、控制和日志，共 310 个只读检查通过；不是新增 310 次科学调用。代码及实际 exit 0、完整两流见 `read_actual_saved.py` 与 `READONLY_EXECUTION.json`。

| 组 | 已保存结果及独立核对 | 范围／反例含义 |
|---|---|---|
| K01 | 非等权 p=(1/4,3/4)；同类概率，C=3/4 与 3，Z=1/2 与 1/4；均值同为 3/4。 | 只保留 P 不足以保留相关创新矩及 C0。 |
| K02 | 合并为同一类别后 P=1、a=0、C=3/4。 | 转移类的 a 与完整创新 C 必须分别保留。 |
| H01 | 条件误差界 10139/14000；整盒裕量 133/40、53/40；Z 缺陷界 27/16。 | 全盒合法 law/参数合同，不是保存点局部导数检查。 |
| H02 | 保守严格门边界等于 0，预期拒绝；另一有效估计给正分子 7/160。 | 保守拒绝不等于真实单调性失败或原问题不可行。 |
| D01 | 提前 Emit 根误差上界 1。 | 不误乘两个 20/21。 |
| D02 | 两次常子值反解依次为 2/21、40/441；总界 40/441。 | 真实经历两次 continuation 才取得两次收缩。 |
| C01 | 矩 5/8 与 3/4，差 1/8，界 13/100；共同正下界给 CE 界 13/250。 | 双方共同正下界不可省；没有新增 exp/log 近似。 |
| C02 | 风险裕量 1/200，比较器余量 1/100，后悔界 21/1000。 | E 与比较／可行域所需 2E 分开。 |
| W01 | 预算 10：4+6 接受、4+7 拒绝；路径 7、11 的均值虽为 9 仍超逐路径门。 | 平均预算不能替代逐路径预算。 |
| W02 | E=1 时估计不超过 9 可接纳；真实 2E 余量可纳入，一份 E 不足。 | 资源可行域与近似 regret 的量词分开。 |
| F01 | floor 顶点矩 17/8、7、95/8；最小 17/8；跨度界参数 5/2。 | 17/8>8/7 严格否定错误的常数 gap 界。 |
| F02 | 同跨度最坏例最小矩 5/2，另两顶点 49/4。 | 正确跨度界可等号成立；不证明共享 logits 可达性。 |
| R01 | 全零质量 ValueError。 | 不可归一的 law。 |
| R02 | 零 rank ValueError。 | 不用退化除法冒充满秩。 |
| R03 | bool 质量 TypeError。 | 防止 bool 被当合法整质量。 |
| R04 | 超过输入 4096 bit 门的有理数 ValueError。 | 原有限算术门未放宽。 |

F01/F02 无须计算 exp/log：用相对指数矩 m=(1,7,13) 或 (1,13,13)。正 Taylor 项给 e^4>1+4+8=13，故相应 Q_i=1-log(m_i)/4 落在 [0,1]。gap 的比较归结为以上正有理数及 log 的单调性。正确一般界是

\[
\frac14\log\left(\frac78+\frac18 e^{4R}\right),
\]

R 为共同动作价值跨度；无跨度不能用固定的 -log(7/8)/4 作收益 gap 上界。闭 floor 多面体的最优值与有限共享参数可达集仍分开。

## 后续可复用范围

已通过的是纯函数的有限正常／边界／拒绝路径和原始证据完整性。learned8、Dense 或 trajectory 要复用其误差结论，仍须独立满足各动作、费用、P/a/C、共同盒、终端和信息滤过合同。本次没有给硬 decoder 质量光滑性、自然分布商状态误差、硬风险可行性、tariff 或生产采纳作证。

科学执行由根代理完成；本审只消费其终态。没有新 h_process_start，没有改变源、结果、Git refs、预算或门限。
