# V11：真实质量判断与同一事务内的原生逆写

## 已完成的实证

一次正常执行完成两条隔离事务。修正后的 guard_rn32_v92 通过重新计算的质量门；原 naive_rn32_v91 产生真实质量不合格结果，随后由同一条事务的原 owner 自动调用原生逆写。两条事务都恢复了完整 E6 父工件原字节，原代码 lease 正常释放。

每条事务的正向参数操作、fresh Actor/PMF 评价、费用预留和逆向操作共用该条原 owner。两条事务各有独立参数对象和账本，共享一个新 HIA 代码 authority/lease。未复制旧 owner，没有通过新 key 重置单条事务的累计预算，未更改 Pocket4 生产模型。

原控制器权威退出码为 0。[RESULT.json](actual/RESULT.json) 为 70,249 B，SHA256 51da33214cf1bc8717291fd04c50e63c018dcae1f762a744e2aedd8e5da6f090。它记录 completed=true、acceptance_passed=true、两条 FRESH_COMPLETE 和真实负例拒绝。此处不宣称是整个仓库中首次实现类似机制；其他分支已有不同范围的原生质量拒绝及 owner 工作。

## 两条路径

| 项目 | guard RN32 | naive RN32 |
|---|---|---|
| 数值端点 | V92 冻结的修正候选 | V91 冻结的直接 RN32 候选 |
| fresh Actor.predict | 153,968 | 153,968 |
| fresh 完整 PMF | 708 | 708 |
| 真实质量结果 | qualified=true | qualified=false |
| 逆向原因 | QUALITY_PASSED_ISOLATED_TRIAL_RESTORED | QUALITY_FAILED_AUTOMATIC_INVERSE |
| 结束状态 | 完整父件恢复，generation 0 / epoch 3 | 完整父件恢复，generation 0 / epoch 3 |

两端点的 147 个 Q 参数均以完整 binary64 字搬运；RN32 数值是此前已冻结的 F32 舍入值在 F64 中的精确提升。本实验未再次求解候选，也未增加梯度步骤、世界或独立确认集。

完整父件 SHA256 为 da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d，原 Q147 中心为 1683cd02a039d9d16d714418496a2aa9c5694cef270740bef3df2b49da54d38d。两条逆工件均逐字恢复这些身份。guard 完整候选为 a7e7a611a340de372884e12b6225774e0a253b557130bdf9ec590e14fb5173ec；naive 为 9832dfe478c6ea229095a04de79b2257d6f04c22abd36f9f1a0a9ee4910c6236。非编辑区域及容器字段沿原 binder 完整检查。

原半径平方保持 501547100544088579179142412049/1267650600228229401496703205376，两端点原中心的精确整数半径门均通过。通过端点的恢复属于明确的研究收尾，不作为质量失败自动回滚的证据。真实负例来自 naive 的完整 fresh 评价及随后同 owner 的原生逆写。

## 重新计算的质量

固定 177 个已曝光世界，在 independent 和 learned 两套原法则下，分别重跑父件和候选 Actor，并构造完整 PMF。历史 RESULT、摘要、布尔值或 SHA 不足以满足本次质量门。父进程只接受该次已确认终止的唯一子进程原件，并以精确有理数重新核算完整 PMF 的均值、调用次数和混合分布上尾 CVaR95。

| 端点 | 法则 | 平均收益：E6 → 候选 | 期望调用数：E6 → 候选 | pooled CVaR95 损失：E6 → 候选 | 质量门 |
|---|---|---:|---:|---:|---|
| guard_rn32_v92 | independent | 0.212457411 → 0.218585690 | 4.435783278 → 4.386482977 | 1.217000434 → 1.214117528 | 通过 |
| guard_rn32_v92 | learned | 0.204138300 → 0.210308836 | 4.435873961 → 4.386549432 | 1.217711219 → 1.214773092 | 通过 |
| naive_rn32_v91 | independent | 0.212457411 → 0.207077692 | 4.435783278 → 4.317189028 | 1.217000434 → 1.231527568 | 拒绝 |
| naive_rn32_v91 | learned | 0.204138300 → 0.198310340 | 4.435873961 → 4.317027322 | 1.217711219 → 1.233161444 | 拒绝 |

表中小数仅供阅读，精确 Fraction 字符串保留在原 RESULT。质量门要求两法则的均值严格提高、期望调用数和 pooled CVaR95 损失不增加，同时满足 BAD/root 与逐世界收益条件。naive 虽减少调用次数，但平均收益下降、尾部损失增加，因而被拒绝。超时、协议失败或未确认终态不能充当此处的科学负例。

## 操作和费用

正常代码准入用了 2 次 native 和 2 个 VM case，单独记账。参数事务用了 4 次 native，每端点一次正向和一次完整逆向。总计 6 次 native、2 个 VM case、2 个 fresh 子进程、307,936 次 Actor.predict、1,416 次完整 PMF。

首个原生效果之前已预留两条完整事务。每条包括 91,000 ms fresh 子进程 CPU 上限、15,000 ms 宿主上限及两次原生页上限，合计 108,000 ms；两条合计 216,000 ms。**这是收费/保留上限，不是实际消耗时间。**

实际外层墙钟为 22.830127559 s；父进程 CPU 为 1.606683650 s，已等待子进程 user/system CPU 为 19.942873 / 0.240559 s。子进程汇总还包括编译和准入，不能全部标成模型前向时间。新增 solver、训练和新世界均为 0。

## 资格、来源和原件

此前唯一一轮 host 资格实际 14/14 通过，CPU 2.882022058 s、wall 3.105727781 s。它覆盖来源/中心、预算、质量阈值、PMF 重算、未知保留、防 caller 注入及累计费用防重，使用明确 fixture；自身 Actor、PMF、HIA、native 和子进程调用均为 0。其后真实双端点运行另有独立审批和原回执。

[PROTOCOL_PUBLIC_PROJECTION.json](provenance/PROTOCOL_PUBLIC_PROJECTION.json) 保留数值、科学及费用合同，明确为非可执行公开投影。原协议 SHA256 为 cabc76629073adad751469dc3a78fab796f9cb40d57735e2c101cc5efff12201。机器配置、私有模型原字及 staging base64 均未列入公开白名单。公开模块和 driver 为实际冻结源原字；复用模块和私有输入由 [SOURCE_AND_PRIVATE_INPUT_IDENTITIES.json](provenance/SOURCE_AND_PRIVATE_INPUT_IDENTITIES.json) 绑定。缺少私有输入时不能将公开包称作完整可独立复现的模型实验。

原执行全部 502 件文件共 20,672,678 B，另经 after-only 过程只读封存；原文件写入和新增 owner/native/model 调用均为 0。私有 ZIP 为 9,707,443 B，SHA256 30f7cf2db4fb6c8f12c33210412b6410de744d49c7686da38b66b52707ceb5ac，远端完整 CRC 和逐件 SHA 回读已通过。该 ZIP 不在本公开白名单内。本地完整回收有独立凭据，不能用远端归档成功代替本地完整性验证。

## HIA 与 Python 的边界

| 工作 | 本次实际执行方 |
|---|---|
| 有限 F64 原字参数页操作和逆向输出 | HIA 生成的原生函数 |
| 完整 checkpoint 组装、原中心精确整数范数 | Python binder / owner |
| durable 事务、成本预留、代际和质量接合 | Python owner |
| 实际 Actor、精确 PMF、统计质量判断 | Python 子进程及父进程复核 |
| 编译、准入、原代码 lease | 固定 HIA 公共 API / runner |

本次闭合了真实 fresh 质量结果驱动的同 owner 原生逆写机制；Actor、PMF、完整 NDU 优化及整个事务系统仍未全部 HIA 原生化。固定 177 世界属于已曝光开发集，不是盲测或独立确认。隔离工件恢复也不代表已完成任意崩溃下的生产热替换、优化器状态恢复或 Pocket4 部署。
