# Decimal 条件响应接线：独立数学与合同静态审阅

## 结论与固定范围

结论：**STATIC_MATH_AND_CONTRACT_REVIEW_PASS**。未发现阻断以下有限资格实验的数学或调用合同错误。这不表示实验已运行、经验条件律已校准、原 native interval 已恢复，或完整全模态 NDU 目标已闭合。

审阅绑定 R4 候选：

- source freeze SHA-256：`10b06c7bb48167d704bc54c218fcab846c08e8ccc92df3a512c4fe9d3737224f`。
- source generation：`e986ee352a0f9e217f7b491adde585516d64320942994610fbfcac52ab474603`。
- 113 个源/合同文件，合计 801,431 B；独立逐文件读取后，113/113 的大小与 SHA-256 均匹配该 freeze。
- 102 个历史依赖保持原字节。新 8 个 Python 文件及 `INPUT_SPEC.json`、`BASIS_PINS.json`、`PROTOCOL_ZH.md` 构成本增量。身份核验不被表述为对全部历史文件重新逐行审计。

已完整静读新 predictor、response、adapter、session、boundary checks、qualification cases、入口与装配器；并复核直接关联的原参考、付费查询、catalog、critic task/query/response、JointForward、owner、费用与有界 I/O 合同。没有导入模型、求新根、运行资格脚本或改变冻结候选。已核对 R1→R3 的 codec/生成覆盖修正及 R3→R4 的 exact environment 元组增量。

| 新核心文件 | SHA-256 |
| --- | --- |
| `response_contract.py` | `de57a7d4c625d9113b3540ac7da9c2b259c305d1f15d7bbb8a66d390075997a9` |
| `decimal_predictor.py` | `a9e166de88da7724d6cf20d4f229943fd2ed2a6e7986068b7c70dcd6c4c6952a` |
| `live_adapter.py` | `aa93aea87af604a60e914b9786ba4a7c8c02a97abb1efb89173a0ed4427a721e` |
| `live_session.py` | `ef21238a79412d1deeeb866e9d63a77863e0125e8ddc86bb27d230e7947c07a8` |
| `run_qualification.py` | `d12fe86a10b76e8c894da0a1e51d13f4ddf82e25acb36db1d20c0f72e2cb2247` |
| `PROTOCOL_ZH.md` | `0dead6a2f79c544c55ff8bcc457f35e99d98fd0c030144bdf3583613741779b0` |

## 1. 原目标、setup 外层与固定计费

原参考保留六元 profile 的实际 binary64 数值，通过 `Fraction.from_float` 转成有理数，再在 precision 90 的 Decimal context 求值。没有将原二进浮点参数静默换成相似的十进字面数。其 `dt=1`，所以原 backup 为

\[
H(u)=(1+\rho)u+\lambda\log\cosh u,\qquad
\Phi(Y)=\mathbb EY-\beta(\sqrt{1+\operatorname{Var}Y}-1),
\]
\[
v_k=H^{-1}\!\left(\Phi(v_{k+1})-c_k\right).
\]

每个八槽计划，原 `fixed_value` 在最后一槽对经验终值 law 求一次 backup，再沿七个确定性前驱各求一次，共八根。新 predictor 逐项核对实际 plan 的八个 generation fee 与原 `independent_rates` 相等。

对目录中的 \(n\) 个计划，生成根数为 \(8n\)。原 `inverse` 的成功路径固定执行两次 bracket residual、280 次二分 residual 和一次最终 residual，每根正好 283 次。再为共同 setup 外层预留一根：

\[
R=8n+1,\qquad
F=1{,}000{,}000+283R+3\cdot100{,}000\quad\text{ticks}. \tag{1}
\]

当前十计划目录给出 81 根、22,923 residual calls 和 1,322,923 ticks。代码在求 setup 根之前按固定迭代数将该根计入费用，然后求

\[
V_{\mathrm{setup}}=H^{-1}\!\left(v_{\hat j}-F/10^{10}\right). \tag{2}
\]

成功后重新统计 `iterations+3` 必须与式 (1) 相符，response 门再核根数、eval 数和费用。价格不依赖 setup 根的数值结果，故没有自指的自适应计费循环。

由于 \(H'(u)\ge1+\rho-\lambda>0\)，对共同 \(F\) 的精确实数候选，

\[
\arg\max_j H^{-1}(v_j-F/10^{10})=\arg\max_j v_j. \tag{3}
\]

因此无需给每个计划再求一个 setup 根。实际实现先将保存的 Decimal 点值转为 binary64，再按最大点值及目录先序选 \(\hat j\)；不同 Decimal 值可能舍入并列。式 (3) 不将该有限点值规则升级为精确实数 argmax 或认证最优性 gap。三条实际轨迹的最高工作为 243 根、68,769 residual calls，没有将恢复后缀重复算作第四条完整预测。

经济 ticks 是新 objective identity 下预声明的实验价格。真实四轴模型成本、owner 操作、host 秒数、读取、序列化及 storage 分别记录，不冒称经过校准的硬件全成本。新 Decimal backend 不继承缺失 native 的算法身份、区间证书或原 work 计数。

## 2. 有限域、固定任务与失败成本

原 profile 的 \(M=4\)、\(\beta M<1\)。在声明 child 盒 \([-4,0]\) 上，\(\Phi\) 单调且保持常数，故位于 child 最小值与最大值之间。当前非负 generation fee 满足原有限费用门 \(c_k\le1/32\)，而

\[
H(-M)\le-M-(\rho-\lambda)M,
\qquad 1/32<(\rho-\lambda)M.
\]

setup 费 \(1,322,923/10^{10}<1/32\)，所以式 (2) 仍有盒内根。这里费用是父节点已知量，不是 child 随机 receipt fee，没有把更大净 child spread 错套成 \(\beta M\)。代码保留 bracket、有限值/域检查及成功 residual 不超过 \(10^{-70}\) 的门。

固定 Decimal 运算和二分残差记录不是向外舍入的全值 interval，也不包含真实条件律误差。正确声明是固定参考的高精度点计算及 residual 诊断。

早期独审发现过真实 profile 漂移问题：一般 `TaskPreferenceManifest` 允许另一组合法 rho/beta/价格，但参考仍固定原 profile。现已在 `EmpiricalVersion` 加入与 `TaskPreferenceManifest.from_frozen_catalog(resource_digest)` 的精确相等门。新负例先构造自洽 task、bank、objective，确认 `target_for` 可通过，再要求固定 profile 门以专门错误拒绝；没有用早已失配的旧 bank 冒充这项修复的验证。

predictor 一次 attempt 后不得重试。失败保留已完成的根记录数量、错误和主机时间；未完整返回的 residual 工作记为 unknown，不能按成功路径的 \(283R\) 反推所有失败计算，更不能填零或退费。实际失败进程的 ledger/history 是否保留完整，仍须由运行原件确认。

## 3. 内容、信息时钟与恢复

查询发生在 controller 与 decision 两张票已准入之后。原 `_paid_query` 核真正 pending batch、四成员 bindings/frontiers、余额及阶段，再读绑定 past 字节并重新导出整数内容特征。求值后再执行一次真实 `_paid_query` 与四成员 snapshot，接受前核同一 query 和 owner versions；两次读取有独立尝试、完成及用时记录。

bank 仅支持 initial-past-cell：保留其他 capture 的四帧 video 误差联合原子，image 使用原 cell 均值点，排除本次 capture。它不含生成后的观测核或在线未完成时长信息。接口拒绝 generated-prefix/pending conditioning；生成内容摘要仅供审计，不能充当重新条件化后的概率证据。相邻 [pending/receipt 理论](PENDING_RECEIPT_INFORMATION_CLOCK_ZH.md) 没有被本同步路径假称为已执行能力。

response 随 decision/controller 同事务提交。每个后续槽从已提交计划取动作，核真实模型 action index、四轴剩余量、已花 owner operations 和 unchanged decision state，再经原 JointForward 请求新 admission。响应元数据本身不授予执行能力。

恢复区分两件事：旧响应不能作为新 epoch 上的 fresh response；已提交且被 controller 收据引用的策略，可在真实 restore 后的新 frontier 继续。代码核原 plan batch 已 committed，且其 pending 形态摘要仍等于原 paid query 绑定，然后继续核实际四成员新 epoch。新进程没有 raw IMAGE/PAST、train bank 或 predictor，不重新决定原计划。八槽完成后才允许原 cleanup/close，停止尾项未被删除。

R3 的 codec 修正将含 float 用时的 controller 审计记录编码为 canonical JSON 字符串，符合原持久 state codec 的支持类型。最终比较模型/decision payload、输出、费用和计划；不要求带真实时钟/epoch 审计信息的 controller 与正常进程逐字节相同。

## 4. 实际资格的边界

预声明两个正常请求，以及 bear 一次真实 after-commit exit 77 / fresh-process resume。独立 hooks 要与真实 owner 四轴预留一致；outbox 重放不得新增模型调用或预算扣除，ack 要为 true/false。四成员是 controller、decision、image、video，不等于已运行四种内容模态。

最大工作为 30 个神经 root、7,518,720 dense MAC、1,428 stem events、156,864 逻辑输出字节。entry 240s，子进程各最多 120s且受剩余时间收紧。外层整树监督和聚合内存限制由执行器另核，逐进程 16 GiB AS 不能冒作全树 2 GiB 证据。

R4 只接受预观察的 exact CPU 元组 `(Python3.12.3, Torch2.9.1+cpu, NumPy2.3.5)` 或 `(Python3.13.18, Torch2.14.1+cpu, NumPy2.4.6)`。它记录实际三版本；恢复使用同一 interpreter，正常/恢复输出只在本轮同环境比较。扩展到 Colab 不继承旧环境的数值资格，不证明跨版本输出相同，也没有重建原经验银行的统计校准。

若合法策略没有神经输出，资格门保留已有 paid value 与失败证据，并报告未覆盖所要求的真实生成路径；不能换策略制造通过。内容点值是否不同、动作是否相同均按实际结果报告，不要求动作改变或经济优越性才算功能资格。

本审阅接受的是这次已冻结的有界功能资格。实际通过、原件完整性、正常/恢复一致、真实输出和费用须由执行回执决定。统计校准、后生成内容反馈、随机耗时/失败控制、自然质量与全局 NDU 最优性仍不由本静审闭合。
