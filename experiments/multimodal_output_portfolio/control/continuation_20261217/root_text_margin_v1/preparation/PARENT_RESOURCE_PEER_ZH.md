# Root-margin worker／parent／资源最终独立静审

结论：PASS_STATIC_NO_BLOCKER_WITH_RUNTIME_GATE_PENDING。本次已读范围未见阻止 ROOT 按固定请求开展一次正常运行的静态问题；没有候选执行、AST、import、模型／求解器计算、H 调用或 tree／commit／ref 操作。

## 固定原件与实际阅读范围

- 作者完整包：1cfb8001c00852c9637c99056f1a3f6b2b000ef2；本审不修改其中任何源码或请求。
- worker f68d986eab4690f0190275914694321b2f8c6361，510 行／27,500 B／SHA256 2889dc819b72d1aaf78a3ae03e6796d5d507bd93de391140b7e0dad4aa8bc2bf。
- parent 6cd6bc9f7e6f4a642e574d546a038e7166fd5f8e，424 行／26,209 B／SHA256 9aac1495e2e6dd934e3d8d357bf9477a766cdc54a879fe5a09e3e0b952e2a18c。
- model d04a0e3519fa555361b0de2bdd6708120834cbaa 的 411 行为本次实际输出形状／调用审阅范围；数学与 solver 实现另有 control 独审 fe72dbe52d91596e5804802c003ba9cbef0b0012，不冒领其独立性。
- 完整读合同 e05e6353835b316198f391b47f064b63165ad54a、预算 653cfd2a1375da65f6ee055498dc03638a4b56f5、RUN d9826b2aace49a7eb6e48611dcf28ad9b3a30d91、PROCESS b991495e7865c43adbc2796e86071a2bc0501e02、closure 4cca8f975120e6b2f27715e98047bd66cc0a6a17、proposal 形状及物化完整包。
- 重读原 frozen_phase b6e6ffa8e1fad77d9f23b217582d38409198567e 全 111 行和 materializer 299a4c4cafb47b59b37749e4fe308d88e32e00cf 全 108 行；admission 51318…复用既有全文审阅并重读来源尾段。未把本次未重读的旧 codec/tree/interval 算作新增全文。

## 字节、差分与闭包

- 本次 705 项纯字节／JSON／整数检查原件：1c5770dcbf32e38926a7e1dd3c314e2e7ca343ab，86,074 B／SHA256 f06c839f386817fd35bd8b4eb413305aa67331c6dbb664048c369244256cecd8；最终全部为真。
- 22 件作者包、旧 caps 与闭包所需合计 28 个唯一原件已逐 UTF-8 长度／SHA256／Git SHA1 核对。worker 8、parent 11、model 5、RUN 2 项精确替换均正反恢复原字；materializer 只换十个固定 TASK 路径。
- parent 十个既有顶层生命周期／输出函数、worker 十个既有输入／费用辅助函数原字保留；完整差分同时覆盖新增 inspector 与 run 接入，不以函数计数替代正文审阅。
- 五科学文件 manifest、九 stage 源和 RUN 逐项与实际源码核同：九源 145,406 B；新 TASK 十件 151,351 B。
- 完整解码十件 STAGING 与十八件 INPUT 的规范 base64，逐 SHA／size／实际源字节核同。十八件为十个新 TASK 文件＋八个既有来源原件，合 299,114 B；stdin 403,661 B。现有 environment receipt 是读取输入，没有被物化覆盖。
- materializer PROCESS 的 -c 源、两 SHA 参数、完整 stdin 与 CREATE 原字吻合；CREATE 为 expected_version=absent，O_EXCL 或既存完全相同才能继续。NOFOLLOW、regular、nlink=1、七字段 stat 前后和读回 SHA 保留；不宣称目录掉电持久。
- 三个审阅脚本口径错误保存在 checks：初次写错 absent 字面量、把全部 64 logit 行误用 63 payload 字节、漏 canonical JSON 末尾 LF。均只修审阅谓词；候选源／预算未改。

## 调度、接受与错误路径

- 保留四臂各四轮、16 proposals、224 actual trees、28 strict interval batches、4 fixed-generator oracles、17 完整 checkpoint（56,244,364 B）。三 gated 臂仍要求原 CE 门与四模态固定 μ 的严格内容增益交集；ungated 保持其原独立范围，未加候选或回退搜索。
- 原 soft proposal 后至多一次 frozen-root head0 修正，使用同一合作时钟。正常返回路径每 proposal 25 solves、123 anchors、22,009 legal competitors；16 个全部完成时 400 solves。rank／finite／box／radius／margin 的正常拒绝返回原 soft 候选；solver 异常、非有限 residual 或期限错误进入原外层失败。
- root initial／head／byte decode 只有进入 trial 才由每 proposal 8 增到 16；完整 stage 为各 128–256。canonical tree 的 17,024 head emissions 不包含这些 proposal 输出，合计上界 17,280；连续 surrogate 计算另列 16 graphs，未混称所有神经调用数。
- parent inspect_root_repairs 核真实保存 proposal／decision 的 checkpoint、schema、配置、八根 IDs、25 slot/rank/hex 形状、reported margin/radius/box 及完整计数；原 CE／content／保留 checkpoint 核对仍在。
- 这些核验验证的是保存的诊断与计数一致性。缺少完整 frozen h、logits、gradient arrays 和独立 soft checkpoint，故不宣称外部已由 hash 重算 solver、margin 或半径，更不推出原 margin 不等式问题全局最小解。
- worker 只在 propose 返回后登记完成次数；中途失败已经发生的工作不能由完整次数补齐或填零。最终 actual_cost／异常／artifact prefix 尽可能保留；硬终止或 publication 失败仍可能缺完整 receipt，必须以真实父／H 终态补齐。
- 合同所引用 701978 数学稿是历史草案。当前最终数学为 837ef47db7810e74571ea3d55f6ab50ea3945012，独审 589488bf65edbf0e9609c757b888a2dbd10e2793；其首轮增益论断显式要求 old text μ < 43/73，不能仅由 soft text μ=0 推出。

## 固定资源与输出上界

- 原 600 s 外层、576 s 子绝对窗口、2 s cleanup、每进程 CPU soft/hard 480/481 s、1 GiB cgroup、单 CPU、nice 15、每文件 4 MiB、每流 32 KiB 保持。CPU 480/481 不是合计父子 CPU 预算；峰值 RSS 不能相加当独占峰值。
- 原 phase 独立进程组、超时／日志溢出／非零退出、回收与 group-absent 门原字不变；final capture／输入源复查／manifest 仍消耗原整体窗口，不另借无界收尾时间。
- 独立重建全部 485 个 child 路径及各 cap，逐项等于原 9f2d4eb44c05905f97a94a03fb2070bc02840815；child caps 总 100,104,332 B，父 reserve 524,288 B，合 100,628,620 B，小于 96 MiB＝100,663,296 B，余 34,676 B。
- 正常成功仍 490 文件，未新增文件或扩大单件 cap。proposal 仍 32,768 B：作者互斥字段并集形状含 LF 为 25,815 B；本审用更宽 16 probe／每 slot 八 active 与奇异值／最大有界字符串形状，含 LF 上界 27,467 B，余 5,301 B。它是静态形状上界，实际原件尺寸待运行。
- 新工作整数核同：比较上界 704,288；完整 F32 logit words 4,210,688（含 EOS 行）；edit word pairs 1,747,600。有限矩阵／循环和 JSON 上界不能证明 LAPACK 临时内存、CPU、wall 或磁盘实际足够。
- 当前真实 source／输入／环境准入、全部输出大小、运行成功、accept 次数、科学改善、实际资源测量在本审均未填值。即便全部 hold 也可为完整科学运行，不能把运行完成等同内容改善或自然总体保证。

## 可交付结论

在以上精确范围内无剩余静态阻断。ROOT 仍须等原物化作业真实终态，按冻结 PROCESS 唯一开展正常运行，并收原始完成／失败数据；本 peer 不授权重试、扩大资源或更换输入。
