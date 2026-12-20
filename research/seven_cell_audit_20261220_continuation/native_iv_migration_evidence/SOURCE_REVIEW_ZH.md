# 32 个既有案例迁移：独立源码审查

**结论：PASS_SOURCE_ONLY；没有实质数值或数据来源阻断。** 审读当前八文件完整内容，逐字节核对 source-static-v2 候选清单，另做五份 Python 的 AST 解析；未 import/执行任何项目模块，未调用 native、fixture factory、生成器、拟合器或评分器。

候选清单 SHA256：`7a5b9b9d2d19ddd5e6041aafeb38c8bad6af49e0d7d1a4b3c2b135f40538ed20`。独立结构报告 SHA256：`9abca1852dc64cff3be15531a5cd8875ae957d7bbd4bfe4943369bcaa6ba3219`。全部八源快照在本目录 `SOURCE_SNAPSHOT/`，源在审前审后未变。

## 全量来源屏障

`restore_study` 先核原 study 的五个外部 pin；原 FIT_SEAL 的32个 case索引、8个 fit RUN、原最终 artifact index 三方对应。每个成功 RUN 必须绑定本 seed、旧 source、原 SEED_RESULT 和原四种幅度；每个 case 的八文件 capsule 必须全量一致，不能只读取预计会成功的模型。

源/协议的 seed 顺序、四幅度、128行、prior 和 case_count 均与原封存协议相同。完整32案例恢复成功后才装载已资格库，并在第一实际调用之前留下 ALL_CASES_RESTORED。原 `CLEAN_AND_SIGNS` 内容不参与新迁移；没有原 teacher、host求解器或 evaluation 模块导入。

入口以标准库先验八源的完整 bytes，再将精确 bytes 编译到唯一私有模块名。原生依赖进一步核14源、固定 build/library、原58帧资格 RESULT 和原始转录pin；只有其后才执行已验的旧 native_runtime bytes。实际项目模块 origin 在前后核对，不借 Python缓存代替已验源。

## 数值与对比数据流

旧 H/Z/T/U 按 `<iiiiHhhhh>` 编码，末尾 W 显式等于 U；真实 U 字段保留。全部原行先核类型、顺序、坐标/范数/时间域。原 prior 以 `<QHhI>` 编码，output 是独立240字节常量0xa5。

`candidate_bytes` 只把旧 JSON 的整数 A/B/C/E/Q/D/两个N和系数机械转换到新的240字节 ABI。旧 JSON 与4字节参数文件先相互核对；它不重新累积矩、不求比值、不调用旧估计器。native.call 的参数中没有幅度、teacher、预期统计或预期候选。可信源码明确分开 estimator 输入与对比数据，但这并非针对恶意 runner 的 OS 权限隔离。

candidate 逐一比较240字节和返回状态；HOLD 保留0xa5并核零写入，informative unchanged 仍是候选。旧原生 transport 已承担三缓冲区与六段 canary 验证，异常亦保留 attempted/returned/validated 区分。预期总32次调用、4,096行与7,680输出比较字节的最终一致性条件正确。

## 失败、成本及解释

先保存 case intent，再调用；实际返回后保留完整输出与当时 cost。失败停止后续调用，不自动重试；原失败和写失败用异常组保留。最终无论成功失败，都重读已消费输入及其快照、迁移源、实际原生库和模块来源；postcheck失败使最终状态为FAIL，不能被成功比较覆盖。

`input_cost` 是 CapturedInputs 的读取、hash与postcheck计数；bootstrap、origin与输出索引等额外读取仍包含在全进程CPU/wall内，不应称为穷尽的操作系统I/O计数。失败前缀或硬中断不可观测工作仍需按实际回执/unknown报告。

这是原32个已评价案例的**实现迁移回放**。即使实际运行全部通过，也只新增32次迁移native调用与相应开销；不新增 seed、标签、目标、rollout、独立质量证据或采纳。原研究的host IV成本与当时状态应保留，不能追溯改写为原生执行。本次源码审查也不预先宣布这32次调用已经执行或通过。
