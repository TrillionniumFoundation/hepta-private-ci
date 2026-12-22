# 固定 B49 教师的共享 49 参数实现：原一次候选未通过

本事件在原 177 个已曝光开发世界中，尝试用一个共享的 49 参数 Belief 头实现固定教师 `filtered_direct_belief49`。**执行完整结束，但唯一候选没有通过实际动作门**：父头在 1,236 个教师正支持状态上的全部 Q6 原字复现；候选保住 147 个固定参数且通过原半径检查，却有 10 条精确内向约束违规、1 个实际教师动作不符。没有继承教师 PMF，没有新的收益、风险或生产 NDU 通过结论。[原结果](results/real/RESULT.json)

这里的模型对象是保存 H48 上的 196 字小头，其中 49 字可变。它不包含 Pocket4 的 321M 编码器前向。177 世界均已曝光；本结果不是新的泛化验证。完整退出与科学接受分开记录：原 H 为 `durable exit 0`，`actual_teacher_realized=false`、`accepted=false`。

## 1. 一次冻结事件得到什么

| 环节 | 原保存结果 | 含义 |
|---|---|---|
| 固定输入 | 177 世界，原索引共 76,984 状态，只约束已封存的 1,236 个教师 own-law 正支持状态 | 没有新增世界或重新运行支持 BFS |
| 理想条件准备 | 741 个非零固定动作区间、243 个 SUBMIT−、252 个 SUBMIT＋，合成 1,977 条内向线性行 | 条件使用原固定分数与有理数 log 包络 |
| 零等式检查 | `zero_rows=0`，保存模秩为 0 | 没有零行；不是共享特征矩阵秩不足的证据 |
| 唯一实数据 QP | 1 次，状态 `FLOAT_TOLERANCE_REACHED` | 浮点停止状态不等于精确可行或精确最优 |
| 实际字几何 | 147 字原样，原球通过 | 没有扩预算或径向裁剪 |
| 精确内向行 | 10 条违规 | 原点没有通过全部精确行；未证明整个系统不可行 |
| 父头实际生产者 | 1,236 次 head，全部 Q6 原字相同 | 此次支持轴上的父 baseline 已核实 |
| 候选实际生产者 | 1,236 次 head；固定 Q0–Q3 不符 0，教师动作不符 1，较父动作改变 25 | 唯一候选被拒绝；25 次改变不代表质量改善 |
| 分布与采纳 | `teacher_PMF_reused=false`、`production_NDU=false` | 没有重算 DP/PMF，也没有生产采纳 |

这些数值来自原 [prepare](results/real/prepare/RESULT.json)、[solve](results/real/solve/RESULT.json)、[actual](results/real/actual/RESULT.json) 三阶段结果。出版时仅核对它们与顶层 RESULT 的嵌入值一致，未再计算 head、约束、QP 或分布。[保存结果与来源核验](review/SAVED_RESULT_AND_IDENTITY_READBACK.json)

因本次零等式集合为空，事先准备的独立 Bareiss 零秩见证核验条件没有成立，**未执行该核验器**。`ideal_family_excluded=false` 与 `actual_F64_family_excluded=false` 都保留原值。一个未通过的浮点提案，不能证明原 49 参数族不可实现。

## 2. 固定了哪一个教师、参数域和输入

教师来自前一事件封存的 `filtered_direct_belief49`，不是未过滤的 raw B49，也不是 Q147 教师。此事件只开放 12 份来源 metadata 与 533 个固定载荷：177 支持报告、177 H48、177 父 Q6，以及真正父参数正文和原 B49 参考正文。载荷合计 21,451,286 B。输入索引为 304,957 B，SHA256 `8d24ccf7752af9857ceef58091e58cee2a6f7ce16f30abababf3361facd62773`。[实际冻结协议](protocol/REAL_PROTOCOL_FROZEN.json)

允许改变的正文索引仅为 144..191 和 195；其余 147 个 F64 字保护。父正文 SHA256 为 `f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033`，原 B49 参考为 `2f91bb2fce687b09fdf4a07fac09275f8d9ddd00a58ac576f16ecea77982cb49`。保留原父中心半径：

\[
\sum_{j=1}^{49}(\beta_j-\beta_{0j})^2\leq
\frac{7473634191514381335401}{18889465931478580854784}.
\]

原参考正文只用于来源与预算绑定，不用于事后另选教师。唯一候选正文为 1,568 B，SHA256 `7a4919bc25811c1a33f0a2ed8921c2c67c968a83177937a0ed5aba3cf8da8e82`；实际字的原球检查和固定 147 字检查均通过。候选正文及密集载荷保存在私有原档案中，不放入这个公开目录。[实际字检查实现](source/body_geometry.py)

## 3. 为什么需要理想条件与实际动作两层门

共享参数产生理想 logit \(z=\beta^T(H48,1)\)，终点评分为 \(\pm g\)，其中 \(g=2\sigma(\operatorname{clip}(z,-700,700))-1\)。合法固定动作的 first-index 最大分数记为 \(c\geq0\)。当 \(0<c<1\) 时，固定动作对应闭区间 \(|z|\leq T(c)\)，提交动作要求严格越过 \(\pm T(c)\)，其中 \(T(c)=\log((1+c)/(1-c))\)。c=0 的固定动作需要精确零等式，不能用容差替换。[冻结数学稿](method/MATHEMATICS_AND_SCOPE_ZH.md)

实现以有限有理数级数给 log 阈值外向包络，再构造内向充分条件；提交方向使用事先固定的正裕量 \(2^{-40}\)。内向系统失败不等于原开闭区间系统失败。一次 QP 仅最小化到父参数的欧氏距离，不是优化 NDU；没有第二起点、第二求解器、追加素数、按效果选迭代点、改裕量或缩放重试。

冻结合同允许 finite／147 字保护／原球通过的唯一序列化正文进入独立实际生产者阶段，精确内向行结果另列。因此，本次虽有 10 条内向行违规，仍按原协议完成实际 head 检查；这没有把违规改称通过。[原批准记录](review/ROOT_REAL_SOURCE_REVIEW_AND_FREEZE.json)

实际检查保持原 NumPy/BLAS profile 和原 Q、sigmoid AST，先完整核父支持行，成功封存后再核候选。全部教师正支持动作一致，才可借路径归纳复用同一 own law、初态、合法 mask、费用与终止规则下的教师分布。本次存在 1 个不符点，所以没有使用该结论；只差一个点也不能把其概率质量或风险影响默认为零。

## 4. 工程资格与原始执行账本

合成资格与实际事件分开执行，全部固定输入、无随机采样。合成资格覆盖 8 个 log 阈值参考、严格 c=0 条件、4 个模秩夹具、参数字保护／半径检查、一个 49 维微型投影，以及 12 个非法输入拒绝；原结果有 245 次断言，不称为 245 个独立试验。没有实际载荷读取或 head 调用。[合成原结果](results/synthetic/RESULT.json)

| 事件 | 原 H | 原终态 | 程序保存的成本快照 |
|---|---|---|---|
| 合成资格 | `1a29e88e763-d253-b73a` | durable exit 0；stdout 532 B、stderr 0 | artifact fsync 后 CPU 0.169233336 s、wall 0.23890679003670812 s |
| 真实共享头 | `1a29e8e91f9-d253-b7bd` | durable exit 0；stdout 411 B、stderr 0 | artifact fsync 后已回收父子合计 CPU 1.747821756 s、controller CPU 0.031939756 s、wall 1.8235190238337964 s |

这些是程序明确位置的快照，不能称作全部 H 生命周期的计时。真实 RESULT 另保留最终写盘前 CPU 1.747320188 s / wall 1.8199126049876213 s；两种时点分开。所有实际阶段输出合计 2,490,877 B。[合成日志](receipts/synthetic/stdout.log) · [真实日志](receipts/real/stdout.log)

合成首次状态读取曾返回 `INVALID_ARGUMENT`；原失败响应公开保留，之后只恢复原 H 身份，没有重跑资格。两个原 H 的 status 和完整 hex 日志均核对了 durable、complete、synced、无截断／取消／超时，以及结果 SHA。源码 24 件、144,872 B 与两份正式协议完全同字。[合成原读取失败](receipts/synthetic/H_ORIGINAL_STATUS_ATTEMPT1.json) · [来源核验](review/SAVED_RESULT_AND_IDENTITY_READBACK.json)

合成资格代码由本组 Lit 编写、ROOT 静审；调用封套另有静态审阅。不能把作者自检表述为对其算法的独立第三方复现。[调用封套审阅](review/CALLER_AND_QUALIFICATION_STATIC_REVIEW_ZH.md)

## 5. 资源和证据边界

真实 prepare / solve / actual 的 CPU 软硬帽分别为 40/41、15/16、15/16 秒，各 768 MiB AS；阶段墙钟 60/25/25 秒，受总 controller 墙钟 100 秒约束。controller 创建子进程前软 CPU 5 秒、硬 41 秒，创建后硬限降到 6 秒；H 为单 CPU、nice 15、960 MiB、135 秒，外 GNU KILL 120 秒。软帽合计 75 秒、降限后硬帽合计 79 秒不是一个整体硬件计量器。[冻结资源稿](method/COST_AND_PHASE_CONTRACT_DRAFT_ZH.md)

输出分阶段 16/4/4/8 MiB；32 MiB 合计为终末验收，单件与流式日志另有上限。数值阶段运行库哈希读取独立计数并受 256 MiB 界，导入全部物理 I/O 不在这个计数器内。Python audit hook 不等于原生代码沙箱。有限方法调用计数也不称为完整 CPU 指令计数。

原始支持、H/Q、196 字正文、约束矩阵和 49 维提案保持私有；公开源码、协议、原日志、聚合结果和 SHA 索引足以核查本报告的来源与接受规则，不能仅凭公开摘要重建私有科学输入。私包位置及身份见 [私有归档索引](PRIVATE_ARCHIVE_INDEX.json)。Library 配额已满，不重复上传或宣称另存成功。

本事件新私包为 2,304,519 B，SHA256 `75766784f77978dbc604bb7697548d8aba79bfec43156ff572a570f3785507b0`，已在 ROG 固定路径持久化。原归档回执记录 221 个 ZIP 成员／220 个逻辑原件，远端全部成员 CRC、SHA 及独立 file_info 全包 SHA 通过。本次新输出齐备；原 533 个输入仍通过固定外部索引绑定，没有重复打入新包。没有声称本地已完整回收此新包。原超过单次 binary_write 传输帽的归档失败另留记录，随后传输的是同一包字节，不涉及科学重跑。

本目录保留的数学／成本 `DRAFT` 与 `source_review` 文件是原执行前文字，其中“未执行”描述其冻结时点；本 README、正式协议和原 H 终态描述已完成事件。没有回写旧记录或用后续修复替换本次拒绝。后续若研究确定性精确修复，必须作为独立源审与执行事件，不能重标本次结果。
