# Portable hard-floor V1 独立源码审阅

## 结论与精确对象

**ADMIT_SOURCE_ONLY_CONDITIONAL。** 在这份固定、公开合成、policy-only、最多两候选的执行合同中，没有发现确定的数学接线或启动／封口阻断。不要求修改冻结作者源码。本结论不是科学执行授权、实际 FD 通过、资源完成或实数 J/H 增益证明。

作者包为 `repo_audit_portable_hard_floor_controller_v1`，SOURCE_MANIFEST SHA256 为 `a1fb3de2e0410573a317336da462d3d49030d185feba956a9eea6ecd4bbe7207`。完整 SOURCE_ORIGINALS.zip 为 342,828 B，SHA256 `4b6f8b5262c3fa99b1ece6cfe0d12c2dbe3dd8d3896b74668df49cb863ae8171`。本目录 inputs 保存这两件和作者 HANDOFF 原字，ZIP 含全部 46 个 payload 与 manifest；没有以报告摘要代替源码。

本次完整阅读 11 个新增运行模块、4 个原字继承模块、安装器、执行／资源／来源说明、模板和两份光滑参照证明。随后独立程序只做全字、SHA、ZIP CRC/EOF、17 个 Python AST/compile-only 及整数静态计数。没有导入任何候选模块，没有调用 forward、quantizer、gradient、FD、CE、exp/log、DP、区间核、模型或 H。`METADATA_RESULT.json` 保存完整文件／行数／函数位置与核验结果；这些是身份和静态检查，不是 17 次或数百次独立实验。

## 1. 两个梯度对应两个不同目标

对固定终端净值 h 和完整 21 条停止路径的 log-law L，源码采用 H_i=−[LSE(L−eta*h)−LSE(L)]/eta，因此 log-law 的 bar 为 (prior−posterior)/eta。

`hard_gradient.row_gradient` 从同一次 `model.metrics` 的完整 `path_words` 取 logs 与 `float(exact net)`；没有把期望 gross 的梯度当成 hard CE 梯度。每条路径的所有实际节点均累积到相应动作的 log-policy bar。对某节点的累积 selected bars b，log-softmax 的链为 `b - prior * sum(b)`，再乘 `eta * SPAN * sigmoid * (1-sigmoid)`。这一步在非根节点尤其必要：一个子树内的 path bar 和一般不为零，不能仅按根的零和性质删去归一项。五个决策节点的贡献全部加到共享 115 个参数中，强制叶端没有虚构的第六次策略调用。

NDU 路径仍为原 `model.reverse`：当前 logit 路径是 `(prior-posterior)/eta`，动作值路径是 posterior；四个后继再除各自保存的正三次逆导数。当前 policy 与后继 value 共同依赖同一 115 参数时，两条链均保留。`model.aggregate` 分别为 J 与 H 计算自己的 context posterior，并用它加权对应行梯度，没有把 J posterior 复用到 H，也没有对已用于 VJP 的 posterior 再额外微分一次。

这不是任意生成器的完整硬质量梯度。当前 raw refine、所有可达终端字节、每条路径的支持和费用都与策略参数无关，只有路径概率变化。因此 hard terminal 的参数导数为零是本问题的真实条件。若改成可学习 encoder／generator，省略终端与转移链便不再成立。

## 2. 共同方向与两步逻辑

精确实数参照下，g,h 非零且不反向共线时，`g/||g|| + h/||h||` 对两者的点积均严格正。源码实际使用一次共同正缩放 `max(1, ||d_weights||, ||d_bias||)`，保留这两个符号；没有各块分别缩放后仍借用共同上升定理。

保存 g/h 的精确反向共线判断用 `Fraction.from_float` 及交叉乘积，不以接近 −1 的浮点夹角制造伪严格方向。norm 非有限、下溢、g 为零、无法确认严格点积、无正 box step 等情况是有名字的 HOLD。h 恰为零时单独沿 g，再依有限 hard floor 门判定；代码没有借用 h 非零时的严格 H 增益论证。HOLD 只代表本规则未确认可用方向，不证明整个盒没有可行改善。

第一候选取最大 1/16 与前向 box 距离的一半之较小者。第二候选固定为 `min(alpha1/2, .75*gdot/(90*d2), hdot/(50*d2))`；h 为零时仅为第一步的一半。两个 owner 都先由同一 before、方向和步长构造并完整保存；没有坐标 clip、后验追加步长或新搜索。第一候选必须可表示且在盒内；第二候选若下溢、与 before 或第一候选重字，只保留 skip。实验最多按顺序评估两者，首个通过后退出该轮。

50/90 的应用范围与包内参照稿一致：固定终端和 fee、可达 `x_j raw_j >= 0`、固定特征范数与逆域，按精确实数 sigmoid／三次逆定义的 policy-only 问题。仅 raw 在 [-1,1] 不是足够前提。实际 64 次 F64 二分和保存梯度没有被声明为该光滑函数的统一精确导数；第二步只是预声明 proposal。这一区分不能在实际结果报告中删掉。

## 3. 真正执行的是初始训练 hard floor

`admission.admit_trial` 逐项绑定 initial/current/trial 的 arm、train split、48 行顺序、source、完整硬 terminal graph、每路径 Fraction fee/net 及其原 F64 投影。owner 必须逐字等于保存 before + step × direction，方向输入必须来自当前 center 的两份完整梯度。`experiment` 在每个 trial 重新执行整批 forward、hard path metric 和两个 context，返回 durable 后才进入 gate。

三个门是 `trial.H >= initial.H`、`trial.J >= current.J + .25*alpha*gdot`、`trial.J > current.J`。本包不要求 H 相对上一次被采用 owner 单调；只保初始训练 floor。第三条阻止 Armijo 增量舍入为零后将原地不动当作 NDU 进步。接受／拒绝都保留真实 trial；两个候选均不通过则保持原 owner，并正常结束为 HOLD。protocol_complete 与质量获胜分开。

这些比较使用保存的 binary64 返回值。它们不是实数 H/J 增益、全 IEEE 误差包络、validation floor 或自然数据质量保证。另行 strict-value 模块不在本 manifest，不能把未来区间结果或理论常数倒灌成本版已获的保证。

## 4. 费用、序列与评价隔离

NDU 的后置 PRICE 和根外 warmup 现金费沿原 binary64 次序保留。外部 hard 指标沿路径先用 Fraction 计算 `gross - (warmup + refinement + actor) / 2000`，再以原 `float(exact net)` 入 CE。两个指标没有被暗中改为相同的收费舍入顺序。即使费用对策略参数的直接导数为零，其路径差异仍改变 hard posterior；源码包含这一效应。

两臂各从同一 115 零词开始。中心与 trial 使用同一 even-parity 48 训练行，最多 16 轮；再次到达相同 owner 时新 center 的 J/H 词必须与已接受 trial 一致。零初值的两个固定方向、正负端点和 J/H 两种 FD 报告先保存再判；总计 8 个端点 batch、8 个 FD 报告。没有根据结果换方向、换阈值或追加轮次。有限 FD 是经验门，不是全域梯度证明。

两个最终 owner 和训练 history 都冻结后，才构造新 48 个初始进度行，并仅评估 zero/final。新行使用以前已见的奇 parity 输入和固定 `(2,2,0,0)` 六排列；部分后继也可能与旧叶端重合。这是已见输入上的新可达进度检查，不能称未曝光输入、参与者 holdout 或泛化。before 验证同样在训练冻结后计算，不参与选择。

基线 schedule[0] 由旧训练选择并固定，pre-entry Stop 与 schedule 都免 actor；没有在新验证上再搜 schedule 或 DP。两臂有相同架构／名义 115 词和相同最大候选预算，但 coarse 恒零槽的有效函数类不同，提前 HOLD 也会造成实际工作量不同。源码与说明没有把这些差异假称为等实际 compute 或同信息。

## 5. 原件、reader 与截止条件

新 retention 复用原 typed codec，但使用自己的 Store 和新合同，不受旧 540 秒／31 MiB 常量支配。每个 request 在执行函数前、完整 return 在后置检查前完成 fsync 与全字回读。Fraction、tuple/list、bytes、F64 raw word 和此前 receipt 引用可无损恢复。记录失败无 ACK；open-call、未索引尾部和已保存异常留在失败前缀中。

`saved_reader` 不导入 model/control/hard_gradient/experiment，不重算 exp/log、CE、forward、梯度或新 FD。它恢复完整顺序流，核 owner、graph、路径费、上下文输入、方向／候选保存值关系、首个通过候选、两臂 freeze 先于 validation、最终结果对原返回的 join。它检查保存 FD 算术而不产生新的端点。范围是原件完整性及所列语义关系，不是独立重新证明全部浮点数学返回。

math alarm 先永久停止候选，再安排剩余总期限；closing 使用唯一 `min(entry+3000, math_end+600)`。closing alarm 直接 `os._exit(124)`，包括 ZIP context manager、source-after、receipt 和 stdout，无可捕获异常引起的晚期归档，也无 receipt 额外宽限。每个重阶段仍显式 guard。完整正常通过要求 primary 为空、closing errors 为空、typed reader 通过、完整 ZIP SHA/CRC/EOF 通过和 source-after 完整，不以 finally 返回覆盖原错误。

安装器只做 create-only 原字复制和 AST；正式 entry 在 candidate import 前核 source 与外置 authorization。`-I` 模板可用，因为 entry 先只导入标准库，验源后显式插入已核 source 目录。模板 execution_authorized=false，真实 host／同任务去重／publication／normal 准入仍由 root 执行；此 peer 不填造实际值。

## 6. 资源与静态计数

按实际循环独立重算：最多 32 centers、64 trials、8 FD endpoint batches、4 validation batches，共 108 个 48 行 batch。总 14,062 次命名调用、28,252 帧上限；完整 frame 准入 cap 求和、snapshot 与一个异常备用共 222,953,472 B。与 `contract.CALL_CAPS` 全部相等，详见 `METADATA_RESULT.json`。

256 MiB stream、4 MiB INDEX、272 MiB evidence、276 MiB ZIP_STORED、280 MiB 顶层 artifact 是硬门。ZIP 不依赖压缩率满足上限。768 MiB AS、真实 free disk 至少 768 MiB、单 CPU、2400 秒 math / 600 秒 closing / 3000 秒总期限是本版资源合同；旧 public600/32 MiB profile 不兼容。硬门失败须保留负结果，不能裁剪原件继续 PASS。静态审阅不预报实际 RSS、I/O 耗时或运行成功。

## 实际执行与后续训练边界

当前未发现需修源码的确定 blocker。root 仍需真实资源、唯一运行、完整 normal 和全部返回／归档验收。任何有限 trial 负结果原样保留。当前能检验的是固定生成图上的 policy-only 保存字 hard floor；它既不训练 encoder/generator，也不解决控制偏好可学习时的目标自增、硬 codec 不连续性或真实多步状态充分性。后续联合训练须另定同一任务效用与硬质量接受合同，不能直接外推本片的 LH50/LJ90。
