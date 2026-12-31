# R7 与完整 HIA 六 limb Gram：独立只读范围核对

## 结论

固定读取 `TrillionniumFoundation/hepta-private-ci@7a894d70f4877232752e80bc80f36827b7a63390` 的 R7 及完整 Gram 子目录共 11 份公开文件。公开汇总、原生结果说明、产物 peer V1/V2、公开白名单和 V2 只读 checker 的身份与主要字段一致，未发现足以否定其限定结果的公开记录矛盾。

这份证据表明另一个固定 HIA 程序已有作者报告的 48 次合成调用及 4 次既有数据原生调用，并有独立产物比对记录。它不是本线程旧任务的重试、恢复或状态查询。本次未读取原私有 payload/workspace/进程回执，没有重新审计 55 个编译器源、完整 Core 或 native ELF，未执行任何 checker、HIA、模型、Gram、旧资格或远端进程。因此不能将本次公开元数据一致性核对升级成又一次原始 native 执行审计。

## 1. 固定身份与证据层级

- R7：12,599 B，SHA `3bb0c51da07a0d66fb5608c177a5078769c6016499bd851e6db8a47a9a16a1dc`。
- 原生汇总 JSON：8,421 B，SHA `a4b21dc19f0a4f8a029b0d9e29f51e9e0b0a37e16ae8cf31577ee17cf6b68a14`。
- 实际产物 peer V2 JSON：2,998 B，SHA `f308f36a521d0ce48f50ec03d8bdeceb1d43a987cfd839ca51b9ef10465dc318`。
- V2 checker：5,405 B，SHA `48176ad47d2ba7b601840fbf8a736e04503bac01145799fb673a24eb36f6b0cb`。

全部 11 份已读文件的完整 SHA、字节及 Git blob 见 `SOURCE_IDENTITIES_V1.json`。其中 9 份 HIA payload 的三种身份另与原 `PUBLIC_FILES.json` 一致；该白名单和 R7 本身不在这 9 项中。目录枚举没有计为全目录语义审计，R7 其他论文、37 仓盘点、两机实验、SDK 和 q224 主张也未在本次重新取得原始证据。

## 2. 实际算子的限定能力

声明计算每项 Σ_r N_r Z_rj Z_rl，域为 1≤m≤32、1≤k≤33、0≤N<2^52、|Z|<2^62。每项绝对前缀和小于 32·2^52·2^62·2^62=2^181，六个 radix-2^31 limb 的 186 位容量足够。设计的 schoolbook 中间上界 (2^31−1)^2+2(2^31−1)=2^62−1 也正确；这些是数学范围核对，不是本次对生成器每条指令的审阅。

公开声明唯一 export 为 pft_gram6、唯一 unresolved import 为 abort，native ELF 38,376 B/SHA `9b8906fce55f665c3fe75abec05fab31ceaa03d25c838b1ec6785fd4af9aba61`，Core 70,224 B/SHA `586c302a215169e6d7b895be4a557361c5fbcd83a25686a170287f58cd926fd0`。编译器绑定 Hepta@4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05，hosted Python 生产者和 direct x86-64 native 计算分开；没有宣称 self-hosting。

workspace=33,680 B，canonical 区=31,416 B，剩余 2,264 B/283 words 是 scratch，不要求归零或在 28/32 行间一致。561 个上三角条目均含 sign 与六 digits，不能将 workspace 大小当进程 RSS。

48 次合成覆盖由公开记录划分为 20 有效和 28 指定拒绝。address-wrap、非 exact-alias 的 partial overlap 明确未覆盖，有限测试不证明 backend refinement 或整门语言内存安全。原 144 个组件案例没有重放，也不能填补这些空白。

## 3. 四次 actual 与产物 peer 的真实含义

原 payload 是两条已有 28×33 记录；每条另加 4 个全零 weight/source 行构成 32 行调用，共 4 次而不是 4 个独立数据集。每次 561/561 项相等；configured 两次 canonical SHA 相同，latest 两次也相同。actual 没有重算原真实 Gram oracle，而是与已保存的原 561 项规范编码对照。该区别在文档和 JSON 中一致。

独立 peer V1 在 SHA 后按路径重开 tar，存在解析对象未锁到已核字节的问题。V2 改为 BytesIO(raw) 并保留 V1。已完整静态读 V2 checker：先 pin 整 archive 和 payload，再从同一 raw 解析，核唯一普通成员、精确 roster、每个 payload 大小/SHA，以及结果/终态/protocol 关系；比对 4 份 canonical bytes 和保存的 allocation hash。V2 不是第二次观察完整内存 allocation，因为原件没有另存这些 allocation bytes。

汇总 archive.member_count=17 与 peer.archive_members_verified=16 不矛盾：checker 明确要求总集合为 PHASE_MEMBERS.private.json 加清单中的 16 个 payload。此计数差已由源码静态解释，未为此读取私有 archive。

本次只读 metadata 对 protocol、payload、actual result、archive、4 个 canonical prefix 和每次 561 项声明做了交叉一致性检查。原 archive SHA 为 `e417e8626c84d6e28034afae4d3ebaea7f0675cd557b6288c3b5786dee7c260b`；actual result SHA 为 `d4e2134c8a6d565f1e625a0c8648068038a0c3eee7d2db5c7a01f74abd7ce967`。这些是公开记录中的原件身份，不声称本次直接读取了其 bytes。

## 4. 成本不能扩大为速度收益

公开汇总的四次单次 native wall 分别为 4,149,781、4,537,995、4,132,760、4,621,131 ns，和为 17,441,667 ns；这只是四个单次观测。48 合成 native wall 总计 21,939,806 ns。两者均没有重复基准、置信区间、同链路 Python 大整数 baseline 或多机网络对照。

公开四阶段 prepare/build/qualify/actual 的 observer 递归后代 CPU 分别为 0.323241、0.642603、0.368171、0.353053 秒，和为 1.687068 秒；observer wall 和为 2.220431741006905 秒。worker SELF、observer SELF、递归后代以及单次 native 时间不能互相相加后重复计费。H 服务/传输、源准备、旧组件资格、归档和 agent 等待均不在该四阶段合计内。peer V1 CPU 0.029267687 秒与 V2 CPU 0.023531412 秒也需保留各自范围，不能抹去第一次绑定不足的成本。

这些 OS/terminal 量在本次属于公开作者和 peer 的记录，未被本次重新读取原 wait4/监督回执认证。static digit 乘法 554,400、row-end carry 277,200 是源 loop 账本，不是硬件指令测量。没有足够证据由此推出完整训练、去中心化或通信加速。

## 5. 与当前阻断、旧 UNKNOWN 的关系

本次固定协议 SHA `39dd7e2a4fa600b0c35ebf89369bedba5b235d29bc611795b2dc16653b69caf0`、Core、payload 和宿主均形成独立对象。它不改变本线程旧 wide64 SMT unknown，也不改变旧 composition 的 launch_unknown/retirement_unknown；未取得旧身份终态之前，这些历史状态仍是 unknown。本次未调用其 status、start、retire 或任何重试。

R7 明确指出原物理 B 提升整数达到 124 位，不能直接进入 |Z|<2^62 的旧 Gram 域。其三 Gram 桥接恒等式以 Z=L+RH、R=2^62 得到 G_Z=(1+R)G_L+(R+R²)G_H−R G_(L−H)，代数上保留交叉项；但 R7 将其独立资格、完整先验 M 与同机强 baseline 保持待完成，不能继承这 52 次调用通过。原 B 位宽与成本扫描本次只读其报告，未读取 B。

R7 对源级物理 ridge 下界仍需承接原 a37 的 λ_ridge>0 前提，不能把它未经对象对应用到 λ_prob=0 的概率目标；固定概率端点后的 Euclidean lift 是另一个强凸目标。总体 KL、LayerNorm 来源、native 误差、q224 完整终态和独立质量均有各自剩余条件。

结论：这是一条有用但有明确数值域和工具链边界的 HIA 完整算子证据；它既不应被忽略为仅有逻辑草案，也不应被扩大为全模型 HIA、8192 位有理求解器、完整去中心化权重训练或旧 UNKNOWN 已关闭。
