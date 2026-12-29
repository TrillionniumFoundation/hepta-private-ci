# R349 Colab 实际：独立保存数据审计

## 结论

本次独立审计完成 **37,468 项检查，全部通过**。完整保留单次 Colab 作业 `a8d97a8a-1dc6-4ec2-8eb3-9a3e0caf9391` 的六份外层原件、500 个归档成员、所有联合样本索引、144 条矩与 backup 区间记录、48 条策略误差比较和 8 条根比较。审计没有调用任何原科学模块、PRNG、模型、原生代码、优化器、逆函数求根、超越函数参考或 H。

**数值结论不是“8 个正收益证明”。** 八个 C10 下界全部为负，范围约为 **−0.829092 至 −0.122828**。原记录中的 `c10_status=proved` 仅表示事后完整律的值差没有违反该下界。它与 `strictly_positive` 是两件事；本次后者为 **0/8**。事后完整律的根值差为 **7 正、1 负**，其中 seed 39002 / n64 / root.0 约为 **−0.04902429334505224**。全部负值、宽界、未采用状态保留。

n4096 的矩界和 backup 区间显著缩窄，但仍未得到任何正 C10 下界。采样、校准、候选生成和采用的物理费用没有映射到同一任务效用，因此即使事后毛收益为正，也没有本次净收益采用依据。实际采用次数为 0。

本报告只覆盖这个固定有限合成任务的已保存实际。它不证明自然媒体评价已校准，不证明两枚 PRNG seed 的频率具有覆盖率含义，也不证明神经训练或部署后的下一请求采用闭环。

## 1. 来源、完整性与审计执行

原始目录：`/tmp/ndu_r349_colab_v2_actual/`。本次独立工作目录：`/tmp/ndu_r349_peer_saved_282018_p8_kasfp/`。未修改任何原件。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| R349_EVIDENCE.original.tar.gz | 401397 | 9d915f4099672a9bd8f7ab3c74d96ecbc902c8298c8749c99b22d5f47f37f501 |
| hepta-input-attestation.original.json | 988 | 27d0592989c9158fcd39a79c4714917de23342af8697553fb8045ab99ce3d221 |
| hepta-process-resources.original.json | 1080 | bdba28ef0ff724093453e976e6870ad359403cb99149c81d182dcc71e6f9590e |
| router-execution.original.json | 14493 | 29773b2f04eb8d4103c305409e1bc7bfa90b2d8339c7e5d8ee342ec8ecc23026 |
| router-collection.original.json | 17810 | d1e680e6586573768d97090f5de799ba7a4b54252753b329853a1847e7850405 |
| stdout.original.json | 2701 | 719ef7617111809e22ca04045ccc1eab314f1c9f40cdcd9c0c65ec7642e3bee5 |

归档安全展开为 500 个普通文件，共 2,684,716 字节；无路径逃逸、重复成员或链接。组成是 375 个 JSON、108 个 u8 索引文件、15 个 Python 文件、1 份理论 Markdown、1 个 ROOT_AUDIT.jsonl。ARCHIVE_INDEX 自身之外的 499 件合计 2,373,984 字节，全部与逐件索引及 expected pin 相同。归档索引自身 310,732 字节，SHA256 `d4d93b9109934458f8e25c0bc335bc3da6e163fd1bca9991e7122ee6e5efdabb`。

原 RESULT 是 728,487 字节，SHA256 `eea6ad56ddc6f4af4e7dff36d20057694e2c84893230e906ddef9ba257006182`。本次审计对全部 506 份已读取输入（500 展开副本加六份外层原件）作前后字节、SHA256、九字段 metadata 检查。全部相同。原远端 metadata 与当前本地 inode 不混用；远端字段通过 producer、archive、bootstrap 三方接合，本地字段只用于审计期间稳定性。

本次有界 stdlib 审计实际执行 `01_audit_saved.py` 一次，正常退出，内部耗时 0.8305846809962532 秒。`SAVED_AUDIT_RESULT.original.json` 为 942 字节 / `8be94ae443697270fe6b1d137581660bc116f8f6858bd7a1b364ce9b33a4d85a`。完整检查日志 4,035,518 字节 / `ea2d6fdc43680151430645b902a659b35de611e596db5c81be348ab185de2196`，没有删掉失败项，因为本次没有失败项。完整推导行和有理数结果在 `SAVED_AUDIT_DETAILS.original.json`，692,639 字节 / `ec9bdc6258187011e65ee99c39d5152f99f5ca92d3c2a298779cfc6d0a37a11b`。

全部数值字段以 Python 任意精度整数、Fraction 和原 binary64 word 处理。6873 个有理数、P160 区间或 binary64 wire 检查包含嵌入重复记录，不冒充 6873 个独立科学案例。没有通过 JavaScript Number 中转大整数。

## 2. 输入与真实路由接合

正常路由的 request 为 `ndu-external-calibration-r349-282018-v2`，provider 为 Colab，account 为 sunfo。execute 原件终态 `REMOTE_TERMINAL`、`compute_succeeded=true`；collection 原件为 `COLLECTED`，release receipt 为 `released`，release effect confirmed。原 run 的 submit_attempts=1；未发现第二次科学派发。

private input `calibration-source.json`：107210 字节 / `9ee5e380de350141cbc91fb505e3bfc4cd1e9963c95f5ce495d1f348a75e254a`。launcher：11206 字节 / `eb6eaeac3da63e4421dbf2ddb6c578102101071ebfe9831c7379f15d7a202798`。它们与 router intent、实际 attestation、bootstrap、完整归档副本和 RESULT 的 input_after 一致。16 个源输入成员中有 14 个运行 Python 源；另两件为协议和理论。14 个运行源的 before/after 身份完全一致。bootstrap 保存时不含自身，内存传给 owner 的 managed list 追加自身为 19 件；这个显式自排除与原字接合通过。

资源为正常 `private-ml-cpu600-as16g-art96m-v1` profile。资源原件记录科学 child 绑定一个 CPU affinity、外层 AS=16GiB、CPU soft/hard=550/560 秒、wall=600 秒、FSIZE=4MiB。launcher 将自身地址空间进一步收为 1GiB；science 协作期限 480 秒、收口 580 秒、alarm 590 秒。实际 CPython 3.13.18，math 为 built-in。没有声明完整传递运行时文件闭包。cgroup_enforced=false，也没有 aggregate memory/CPU quota 保证；不能把 affinity 或地址空间上限写成实际 RSS、实际收费或整个宿主的隔离配额。

stdout 2701 字节完整；router 记录 stderr 0 字节且 complete。当前六件本地输入中没有单独的空 stderr 文件，所以该项是已保存 router 的完整空流声明，不伪造一个“下载得到”的文件。

## 3. 冻结先于校准、校准先于完整律评价

完整阅读 14 个运行源、launcher、PROTOCOL 与修订理论；全部 Python 仅 AST 解析，没有 import。源控制流与原 create/append 顺序逐项接合：

- 所有两个 seed 的训练样本、48 个训练状态文件及两个 TRAIN freeze，均先于 `ALL_TRAIN_FROZEN`。其 create attempt 序号为 235。
- 校准样本、144 个 bounds 文件和四个 POLICY freeze 的 create attempt 范围为 238–1037，全部在 train barrier 之后、policy barrier 之前。
- `ALL_POLICIES_FROZEN` attempt 为 1038；完整律文件和比较的 create attempt 范围为 1041–2040，全部在它之后。
- 72 个训练 point-root、144 个校准 inverse 内的 point-root，以及之后的完整律调用，其 trace sequence 与以上实际 append 位置一致。
- 四个 policy freeze 的 critic frame 与对应 TRAIN 原 binary64 value/word/Fraction 完全相同；baseline action 没有在 calibration 后重选。

这一证据证明程序和已保存顺序遵守冻结协议。模拟器源码本来就公开并供采样器使用，不能据此声称研究者从未知道转移律。分析的防泄漏边界是“冻结的 critic 和策略选择没有调用事后完整律参考”，不是不可见真值的自然世界实验。

## 4. 联合样本与 144 个完整律区间事件

18 个 state/action 组合覆盖四个 after 状态、两个 root 状态，每状态三个继续动作，并在策略菜单中另加合法 STOP。每个 terminal outcome 用同一个索引同时给出四个相关分量和一致性分量；先求总终端值，再求均值与完整方差。

108 个 u8 文件全部完整读取并计数。训练为 2×18×256=9216 个联合索引；校准为 2×18×(64+4096)=149760 个索引；合计 158976。两个 critic 对同一批索引读取，因此 calibrated value accumulation 为 299520。没有把两次 critic 读取冒充两倍外部样本。

本次独立从固定源码系数重建并比对 18 个完整律的结果、正整数权重、公开后继与一次性 stage cost。12 个 terminal law 的完整 5×5 协方差也用保存的有理数独立复核；所有 12 个 joint variance 都与仅加分量方差不同。例如 after.0.0/cheap：完整方差为 15361/202500，只加对角分量则为 10321/202500。原实现保留了相关性。

所有 144 条校准行的 exact_sum、exact_sum_squares、mean、variance 均从保存索引计数与冻结 critic 重算一致。原半径的向外取整通过整数平方不等式核验，没有重跑 isqrt：若保存半径为 w/2^160，则 `(w−1)^2 < 10×2^320/(2n) ≤ w^2`。固定 log upper=10 的 32 项正 Taylor 有理下界也独立核对，确实大于 4K/δ，K=144、δ=1/32。

| seed | n | 均值误差帽 | 方差误差帽 | 36 条 backup 区间宽度范围 | 最大实际均值误差 | 最大实际方差误差 |
|---:|---:|---:|---:|---:|---:|---:|
| 39001 | 64 | 0.2795084972 | 0.25 | 0.2817560959–0.3363002809 | 0.0462678450 | 0.0132544239 |
| 39002 | 64 | 0.2795084972 | 0.25 | 0.2806231728–0.3363002809 | 0.0348765432 | 0.0209489803 |
| 39001 | 4096 | 0.03493856215 | 0.1048156864 | 0.04723083039–0.05247478651 | 0.00663214354 | 0.00231791084 |
| 39002 | 4096 | 0.03493856215 | 0.1048156864 | 0.04723103273–0.05236055798 | 0.01058967496 | 0.00245440003 |

全部 144 个均值事件、144 个二阶矩事件、144 个方差事件成立；144 个已保存完整律 backup 区间被校准区间包含，0 refuted、0 unresolved、0 conditional theorem conflict。n64 的方差帽是整个允许方差区间宽度 1/4，正确但很宽。

此外，对全部 355 个已保存 inverse RHS，独立用精确有理平方不等式检查其覆盖应有的 `mean − (sqrt(1+variance)−1)/4 − cost`。校准行按均值/方差矩形的两极端检查，完整律行按确切矩检查。没有生成新的平方根或逆函数解。355 次 inverse 返回和 427 次 point-root 的完整始终轨迹、嵌套、工作前后计数与所有消费位置接合；1564 行原 trace 全部保留。

**数值资格边界：** 本次没有重新执行 P160 exp/log/inverse 算法，也未独立再生其所有中间舍入值。检查使用原已保存 inverse 返回，结合完整源码的向外算术证明和 trace 接合。不能将本审计写成一次新的独立超越函数 oracle 或求根资格。原完整律区间的最后位仍属于原数值实现资格范围。

## 5. 共同不变域与 C8/C9 的实际含义

固定 profile 为 h=1、ρ=1、λ=β=1/4，故 H′ 在非正域属于 [7/4,2]，q=4/7。完整值属于 [−1,0]，费用在 [0,3/4]。风险的每个完整律边际至少为 3p_i/4，因而单调且现金平移不变。风险惩罚至多 1/32，RHS 至少 −57/32；又 `log cosh(1)≤1/2` 给 `H(−1)≤−15/8=−60/32`，故原不变盒成立。STOP 是同一固定公开任务的合法常数行，加入 max 不损害 q 收缩。费用只进入本阶段 RHS 一次。

本次从 action lower/upper、原 binary64 critic 和固定 q 独立重算全部 C7、C8、C9 与附加 direct residual bound。候选按 max-lower 选动作，严格保原 alphabetical tie；baseline 只在训练时从三个全状态固定动作 cheap/balanced/quality 中选，两个 seed 都选 quality，之后所有状态保持它。它是最佳训练固定动作基线，不是最优适应策略。

| seed | n | 角色 | C8 全局策略损失上界 | C9 critic/固定策略误差上界 | 附加 direct 上界 |
|---:|---:|---|---:|---:|---:|
| 39001 | 64 | candidate | 1.903431654 | 0.4195241243 | 0.8390482486 |
| 39001 | 64 | baseline | 1.963669759 | 0.4329782712 | 0.8582910529 |
| 39002 | 64 | candidate | 1.899418013 | 0.4180190090 | 0.8360380179 |
| 39002 | 64 | baseline | 1.980198343 | 0.4394362389 | 0.8606919041 |
| 39001 | 4096 | candidate | 0.3335436490 | 0.07949765640 | 0.1589953128 |
| 39001 | 4096 | baseline | 0.9673585330 | 0.07294968076 | 0.3208763354 |
| 39002 | 4096 | candidate | 0.3422285391 | 0.08252021395 | 0.1650404279 |
| 39002 | 4096 | baseline | 0.9751815640 | 0.08854194384 | 0.3368842659 |

48 条 C8、48 条 C9、48 条 direct、48 条 minimum-with-original 的已保存区间比较均为 proved。n64 的原 C8 大于任务值域宽度 1，因此没有优于平凡范围界的数值信息；报告保留原数值，不偷偷用更小界替换。附加 direct bound 被单列，未用来改原选择或采用门。

不利状态也保留：seed39002/n64 在 after.0.0 选择 STOP，事后 regret 约 0.1713494875；root.0 regret 约 0.07697776486。两个 seed 的固定 quality 基线在 after.1.0 的 regret 约 0.1054718888。n4096/seed39001 候选各状态的保存 regret 区间接近零，但区间上端的舍入宽度没有被写成精确零。全部 48 个精确区间在明细原件中。

## 6. 八个 C10：下界全负，事后一个根真实变差

下表十进制只用于阅读；审核和包内结果保留全部精确有理数端点。

| seed | n | 根 | C10 下界 | 事后完整律 candidate−baseline（约值） | C10 可证正毛收益 |
|---:|---:|---|---:|---:|---|
| 39001 | 64 | root.0 | −0.8228829358 | +0.02671960291 | 否 |
| 39001 | 64 | root.1 | −0.8243288694 | +0.02985250098 | 否 |
| 39001 | 4096 | root.0 | −0.1228278774 | +0.02795347151 | 否 |
| 39001 | 4096 | root.1 | −0.1242738110 | +0.02985250098 | 否 |
| 39002 | 64 | root.0 | −0.8290919181 | **−0.04902429335** | 否 |
| 39002 | 64 | root.1 | −0.8277074579 | +0.02985250098 | 否 |
| 39002 | 4096 | root.0 | −0.1426988280 | +0.02751478685 | 否 |
| 39002 | 4096 | root.1 | −0.1413143678 | +0.02985250098 | 否 |

八个 `c10_status=proved` 的含义都是“这个可能很低的下界确实不高于事后完整律差”。没有一个下界足够通过非负的额外采用费用门，甚至额外费用设为零也不能由 C10 认证。原程序没有采用，符合自身接口。

n 增加使统计半径按平方根缩小，但两种 n 使用预声明的不同 PRNG stream，n4096 不是 n64 的嵌套追加样本。观察到的策略改进也混合了随机实现差异；两次固定 seed 不足以建立泛化增益或覆盖率估计。完整律是在全部策略冻结后才作评价，因此事后真值不能回流用来挑选本次策略或“修正”失败根。

## 7. 实际菜单和费用口径

| 实际项目 | 数量或耗时 |
|---|---:|
| 训练联合索引 | 9216 |
| n64 校准联合索引，两 seed 合计 | 2304 |
| n4096 校准联合索引，两 seed 合计 | 147456 |
| 全部联合索引 | 158976 |
| 校准 value accumulation | 299520 |
| point training backup | 72 |
| calibrated backup | 144 |
| exact complete-law backup | 211（原上限216） |
| inverse | 355（原上限360） |
| point root | 427（原上限432） |
| 原 point bisection steps | 23912 = 427×56 |
| 完整 ROOT_AUDIT 行 | 1564 |
| 原 Work operation_calls | 878711，max_integer_bits=478 |
| 原科学 Work elapsed | 12.949275283999896 秒 |
| launcher 到收口 elapsed | 13.255667702999972 秒 |
| snapshot 输出文件 | 479；另有 RESULT 自身与 archive index |
| snapshot 完成写字节 | 1409929 |
| snapshot 保存数据读字节 | 778877 |
| archive 命名原件读字节 | 2373984 |
| neural/backward/adoption | 0 / 0 / 0 |

started 与 returned 五类调用计数全部相等；所有已保存 fsync/close 标志正常，first_error=null、late_errors=[]。RESULT 明确是在写 RESULT 自身和归档之前的快照，最终 stdout 接合这两项；本报告没有把快照计数扩称最终所有 IO。

Work 是源码明示的区间 primitive、采样出口、矩和策略状态记账，不是每条 Python 指令、Fraction gcd 或 PRNG 内部拒绝采样的总数。过程时长也不是 utility cost 或云收费。模拟器的 stage cost 已按原单位扣除，现实采样/校准/采用成本仍未知；不能以“额外科学耗时短”推导正净收益，不能重复扣除已经进入 driver 的 stage cost。

## 8. 可复用进展与尚未闭合范围

可复用的实际进展是：真实正常 Colab 路由和私有源码输入已接合；固定 critic 的完整联合样本聚合、统一矩区间、合法 STOP、校准后 max-lower 策略、C8/C9/C10 及事后完整律检查形成了一次有完整原件的有限任务链。它正确保留了一个根变差、所有负 C10 和费用未知的拒绝采用状态。

尚未闭合：自然数据的独立采样单位及 evaluator、任务级真实 joint law/外部费用标定、神经或连续状态的全域覆盖、共享 actor 可实现性、权重采用和下一请求真实消费。本次四个“模态分量”是固定合成评分，不是新生成图像/声音/文本/视频。没有增加候选或数据来追求通过，也没有使用事后真值选更优政策。

## 9. 完整交付

交付保留原科学归档本身（含全部 500 成员）、全部六件外层输入、逐件身份表、安全展开脚本、独立审计源码、实际退出回执/完整 stdout/stderr、37468 条逐项检查、全部 144/48/8 精确推导行、source-read ledger 和本报告。大检查日志可在 bundle 中无损 gzip 编码；encoding、原字节身份和压缩物理身份分别标明，不省略内容。源码全文复核与保存数据检查分开记账；只有后者为本代理新执行。
