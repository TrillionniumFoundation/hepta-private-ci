# L2 Phase I 完整实际接收包

这是已冻结科学作业的独立数据任务；五个 Python 文件均只包含 stdlib 代码。本包未由作者执行、import、AST、compile 或调用 H。唯一启动者为 ROOT，先完整审阅 source、INPUT 和 PROCESS，再仅将 PROCESS.json.request 作为原 H 参数执行一次。

- 输入：原 L2 作业57件完整输出、原θ0和8个baseline训练树、原bank的train文件、固定κ bundle、保存的正常进程终态、必要历史梯度身份回执。
- 重新计算：三端点全部F32更新／范数；32树全部媒体解码／评分／feedback；原三律及三个profile保存有理证书；原96κ及96不回退位置、文本、域、公开分区与完整选择。
- 输出：七个正常JSON。RATIONAL_AND_QUALITY含全部32×73叶质量与三律概率；可用来做后续精确贡献分解，本包不提前执行该分析。
- 非结论：没有重新计算VJP、48新basis norm、2304Gram、Hildreth或direction组合。实际candidate通过与否由接收器重建，不能由normal接收状态代替。

## 正常运输

新目录为 `/home/qian-qi/HeptaRuntimeTasks/ndu-phase1-l2-receiver-v1`，必须事先不存在本接收的 `actual_one`。只创建新source、inputs、tmp以及INPUT，不改原producer或旧receiver目录。

五source合计241,996 B；wrapper66,362 B已超过旧科学源的64 KiB单段，不能按旧帽截断。它的源码独立上限为131,072 B，源码准入和INPUT/预算/PROCESS四处显式一致；数据文件仍为8 MiB上限。INPUT自身15,665 B仍小于64 KiB。元数据stage应直接传完整五source与小契约，或正常按Git blob完整回读落盘；运输正文约几百KiB，仍可在原1 MiB stdin控制协议内完成。禁止将chunk拼接当科学重新执行。

INPUT引用原科学文件的真实desktop路径；原57件无需拷贝为新候选。历史native provenance只读原正常保存的metadata；本包不重复读取48原梯度文件。stage必须逐件核SOURCE/INPUT/终态元数据 SHA，并核所有被引用原文件存在、size/SHA相符，不import新源码。

ROOT应保留metadata stage原回执、首次process_start和唯一终态。PROCESS顶层128MiB是控制平面限制；真正数据子进程由显式systemd MemoryMax=1GiB、swap0、CPU100%、CPU0、nice15约束，源码会实际读取cgroup核验。work90CPU/140wall、publication99CPU/150wall、service155s、H等待170s各自含义不同。

## 失败出口

如果输入准入、文件变化、独立解码或算术比较失败，保留FAILURE及可完成的manifest。资源/发布失败保留完整已写前缀和日志，不改原科学状态，不自动重跑。若任一新scope未完成，不得用旧negative receiver的媒体相同前提补齐。

核心范数改动与wrapper完整来源差分在 SOURCE_DELTA.patch；三个旧data helper逐字保持不变。详细定义、独立性限制及计数见 RECEPTION_PLAN_ZH.md、FIXED_MENU.json、WORK_BUDGET.json。
