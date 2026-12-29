# Portable controlled raw state V1R2：最终独立增量审阅

## 结论

**ADMIT_SOURCE_ONLY_FINAL_DELTA。** 对 MF `d1af10f8189fbb926662fc2531e655091a427411e1146154ff5cee508c80eaf2` 的完整修订与生成闭包，未发现未关闭的确定阻断。V1 的关闭超时被吞、V1R1 的 guard→executing 窗口、轻量 receipt 获得额外宽限、截止后经异常展开继续归档四项，在最终源码中均已关闭。此前 V1/V1R1 的 HOLD 与原件保持原字；本结论只准入 V1R2，不追认旧版。

这不是数学实验成功、计时夹具成功或云环境已准入。同行本次没有导入候选、调用其任何函数、执行定时器夹具、计算政策/梯度/FD/DP，亦没有 H 或 Git/ref 操作。唯一运行是本包 `verify_metadata.py` 的标准库文件身份、AST 与归档核验；原请求和完整工具返回另存。

## 精确修订范围

以 R1 的 44 个 payload 为基线，38 个逐字不变，6 个改变，9 个新增，0 个删除。6 个改变为 runtime、protocol、source packager 与三份对应生成物 ENTRY、runtime manifest、ROOT_PLAN。完整 before/after 身份见 `metadata/METADATA_RESULT.json`。

五个数学与原件模块 `action_portfolio_solver.py`、`model.py`、`exact_oracle.py`、`experiment.py`、`records.py` 均与 V1/R1 原字相同；bootstrap 也原字相同。protocol 仅 KEY 的 `v1r1`→`v1r2`，packager 仅版本文字替换。新增材料为修订说明、精确差分、来源列表、R1 原件和一个明确标为未冻结的中间 runtime 草稿。新实验没有由这些 provenance 文件导入执行。

本轮全文读最终 runtime、完整 patch、revision、packager、protocol、bootstrap、handoff/manifest/static/template。继承 V1 已全文审阅的数学/记录/入口范围，不把逐字身份核对重新记成独立数学实验。

## 截止与终结控制流

`source/runtime.py` 的 `ClosingBudget` 构造时固定 `D=min(entry_started+540, math_end+60)`，只安装一次 SIGALRM。后续 guard 只比较同一 D，不重置定时器；不再有 executing 状态或“仅置 expired 再继续”的分支。handler 和已过期 guard 均直接 `os._exit(124)`，因此不会进入 `except BaseException`、Python finally、`ZipFile.__exit__` 或 bootstrap 的 fallback receipt。

`stage()` 在函数前后均检查 D。普通未到期异常可保存错误并继续关闭；截止触发的退出不可由此捕获。原 primary failure 的磁盘写入也已移入 `ClosingBudget` 建立之后。原 store close、完整 typed readback、source-after、公开 result、process 与完整归档都通过该 stage。

receipt 的投影/编码、写入、fsync、全字读回以及最后 stdout flush 共用 D，没有 entry+540 的后置宽限；最后 guard 后直接 `os._exit(exit_code)`，没有清除定时器再进入解释器 finalizer 的路径。正常成功须 primary 为空、关闭错误为空、结果通过、typed 全读通过、完整归档逐成员通过、公开 result 保存成功、receipt 写回成功，并最终 exit0。到期只保证此前已耐久保存的前缀和外层非零终态，不承诺事后补齐 receipt 或 ZIP。中途 RESULT/receipt 的单个 passed 字段仍不能替代 normal 终态与完整原件联合准入。

这是对代码路径和固定上限的静态核验，不是实际平台调度、I/O 延迟或首次数据体积的实测证明；根仍需保留真实 normal、两流及最终收据。

## 生成闭包与固定矩阵

独立核验完整 53 payload、55 ZIP 成员及 SOURCE_PACKET 的每份原字；全部大小/SHA、ZIP namespace、CRC、成员 EOF 与磁盘原件相等。14 个 Python 文件只做 AST/compile，不执行。ENTRY 第一条 PAYLOAD literal 解码得到七份完整运行模块，均与 runtime manifest/source 原字相等；其余 bootstrap 全字相等。

原 19 个命名调用标签合计 5,537，10 个快照，合计 11,084 帧，未因修复新增科学调用。2016 forward、1536 reverse、32 update、两项固定 FD、96 个精确 DP 行与各行括区间检查均保持原协议；上限 27 MiB records、29 MiB evidence、30 MiB ZIP、31 MiB 全产品及 480/60/540 秒、CPU500/540、AS512MiB 均未扩大。完整原标签分账见 metadata 结果，不把静态预算当实际达成。

## 数学与比较结论的继承边界

本片继续适用 V1 全文同行的限定：115 词表示同架构/名义容量的信息消融，四 residual 槽是否可见改变有效策略类；不是两个完全相同可测函数类。训练/评价按 input parity 先分 48/48，评价不选择步骤或模型。两臂同零初值、16 次固定更新、同一费用和递归目标，完整 actor 与后继 value 的参数链均纳入反向。两个固定方向 FD 仅是预声明点上的有限方向一致性资格，不是全部坐标、硬字节导数或一般 H2 引擎证明。

精确状态 DP 包含 actor 成本；入口免费 Stop、无 actor 的固定 schedule 和 external hard 净 CE 分列，不能混作同一目标。DP 的完整 simplex 参照不是 bounded 115 词 soft policy 必可达到的最优值。可达观测 alias 的严格有限构造也不保证实际训练获胜。风险项在本题重复子分支上为零，是明确的简化控制任务，不能外推到原四模态模型、自然任务生成质量、foundation 或 untouched cohort 泛化。

P01 保持 R1 的明确措辞：warmup 保存完整 raw 轨迹和最终 endpoint 字节，并未声称每个中间 warmup 都保存硬字节。V1 源打包失败与 R1 HOLD、未封 R2 草稿均完整保留。

## 执行责任

后续仅根可绑定真实 owned Colab/其他授权环境和唯一实际 normal。ROOT_PLAN 中实际 owner/plan/normal 仍为空，这是诚实的 source-only 状态。本同行没有填写假成功、分配资源或启动候选。
