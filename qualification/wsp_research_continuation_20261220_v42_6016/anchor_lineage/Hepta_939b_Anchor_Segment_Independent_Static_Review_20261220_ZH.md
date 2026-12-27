# 939b 可行锚点与存储权重线段修复：独立静审

日期：2026-12-20。审阅角色：WSP 独立方法与来源审阅。本文只审阅源码、原保存结果和原文件字节；没有运行模型、Actor、DP、优化器、梯度、原精确门或新候选构造。

## 1. 结论与可用范围

**线段修复的主证明通过。939b 的实际候选、原 36364 加 10322 项通过结果、当前共同问题及原门之间的来源关联已闭合。** 这不是本次重新对 939b 运行一次 46686 检查；结论来自完整原通过记录、同输入字节及原检查与当前分解检查的源码等价关系。

939b 完整 checkpoint 的 SHA256 是 939b31f355c84f9ec7ab25ab64572f0f62a2737e6295526b6e59968f9ef00aff，162027 字节。其可变部分是已存储且精确提升的 F32 Q147；固定 B49 和其他字段保持原 R3 的原字，不能把整网或固定 B 一并重新量化。

可以据此准备一个独立的、单候选、解析线段提议合同。尚未证明 939b 属于原生求解器使用的收紧连续内域，更没有该内域的严格 Slater 证明。不能把这次来源确认写成原生八轮端点已通过，也不能用返回已有 939b 算作新质量收益。

## 2. 实际来源链：有完整原件，不依赖摘要推断

原保存链为：

1. 完整同候选验证归档：Hepta_WSP_Fresh5_Q147_Same939b_Validated_Result_R1_20261220.private.zip，38450433 字节，SHA256 2acc6df8fdbd2964ee9fd3a6afc7630c5fde32c88f0bfacbd49cf96ee54a0b65。Library ID 为 libfile_fde3_f-bcab9a143f6c819189db90ecaa2a4a6a_8da960a3c0b48191a74898256d846263。
2. 内嵌验证准备包包含同一完整候选、原检查结果和首次 LP 事件归档。首次事件归档为 31981672 字节，SHA256 a856e5b04a242e380f8ec5170a3d8d88edb1289f20212759475f38933cd1eba0。其 Actor 接口失败保留；这不抹掉此前已完成的两次原精确检查。
3. 首次 LP 的原预执行包为 30584716 字节，SHA256 36d93e099db4146847f788b1890ca167d16d9a68ae513c4f6da172f52ff71bed。本次逐字核对了其 453 个内容成员；未调用其中程序。
4. 当前共同问题准备包为 8048145 字节，SHA256 2b92df3b8c80af87d15ced23ae89b3c6550fbc0db09ab17a955134c58417aa01，Library ID 为 libfile_fde3_f-9055259065408191954b0e6f06d9561f_8da960a3c0b48191a74898256d846263。全部 31 个内容成员核验通过。

原始旧问题 PROBLEM_NUMERIC.npz 的完整 SHA256 为 8a32a4ebda6377bfbbc19049bd2e8a302f0a72387ca48f65df407c6f311f4053。当前输入中的 H.npy、parent.npy、reference.npy 与它逐字相同，不是重新生成的表示。Fresh5_H49 的完整 NPZ、原 R3、旧目标和新目标分别与原预执行包逐字相同。旧精确系数、保存的新比较、新 witnesses 和原 compile report 与验证准备包逐字相同。

共同问题的源文件 compile_same_q147_rows.py 为 22091 字节，SHA256 d3a0c50efa396369593748a1efd3e5c8fcd9c3b9250c8fa2cc75c37b52b85ce4；本次已全文静读。它保留旧 19943 行加原选定的 16 行，原 Fresh5 的 10322 行、既有 witness、competitor、mask、目标与同分规则，没有重新选标签或 witness。当前原门消费的协议为 aec32c81a007527c84c1f239de873da597aa5032d743207ecadbbfca3aaa0cab，且当前端点协议内保存的该协议原字完全相同。

## 3. “同一 46686 门”的精确含义

| 原检查组 | 旧来源保存的检查 | 当前分解后的检查 | 静审结果 |
|---|---:|---:|---|
| 旧原比较，含原固定 16 行 | 19959 | 8865 活跃 + 11094 常量 | 原行、H、margin、固定 B 展开一致 |
| 新固定目标比较 | 10322 | 4300 活跃 + 6022 常量 | 原行、保存 terminal 常量及严格同分规则一致 |
| 原 B trust | 16404 | 8202 个固定 d 的两侧条件 | 同 H、reference、固定 B，原保存最小值也完全相同 |
| 完整头半径 | 1 | 196 个原字到同 parent 的平方半径不超过 16 | 同一原半径，没有改为 R3 目标距离 |
| 合计 | 46686 | 13165 活跃 + 17116 常量 + 16404 trust + 1 | 无删行或换目标 |

旧 original_compiler.exact_check 中固定 B 后的比较为

    qdiff + beta * (t_mid + g_mid*d)
          - abs(beta) * (eps0 + rho*eps1 + curvature*d*d) - margin >= 0.

common 编译保存的 original RHS 正是把这条式子的固定项移到右边；它没有把 solver 的额外 RN reserve、GUARD 或向上舍入后的 RHS 冒充原门。当前 exact_shared_final.check 又用原 H 和三个 Q49 块计算 qdiff，并与这一原有理 RHS 比较。因此在 B 和非 Q 原字保持时，是同一条件。

新比较同理使用原保存的 constant_difference 和 original_margin。仅常量的 first-legal 同分条件保持原严格大于零或非严格大于零，不把严格条件统一闭化。

原旧结果 ORIGINAL_EXACT_CHECK.private.json 为 1094 字节，SHA256 cc860c504a9ffdf3fff14bb7a42b28da86e1443f7b5e48ee73c5fabb1cf7d0b9，primal_pass 为 true、negative_constraint_indices 为空。原新结果 NEW_STORED_POINT_EXACT_CHECK.private.json.gz 为 151183 字节，SHA256 676bfc0b92711ae7b4c66fef5402f43e8de9327a852465ae7ab841a359ac26c8；10322 个逐行记录完整且均通过。

旧结果的 reference_objective_not_exceeded_exact 为 false，必须保留。该参考目标上限不是此次原 46686 的接受条件；其接受合同是原 R4。common 源码显式不恢复那个已移除的参考目标上限。不能将这项 false 隐藏，也不能把它误解为原 46686 不通过。

原记录的旧、新比较最小 slack 均为正有理数。这说明原比较上的锚点没有零 slack；不由此推断额外内盒、RN reserve 或 directed RHS 的严格可行性。

## 4. 已恢复的权重原字

本次没有重新 RN32。以下数据直接从原 ROUNDING_WORDS 和原 CANDIDATE_HEAD.npy 取回并交叉比对：

| 原字 | 字节 | SHA256 |
|---|---:|---|
| 原记录 Q147 F32 | 588 | ffb0ccc39b2c2393ad37ad22fe53efb5749c6bdfec501b9a5dd2951d15aabb26 |
| 原记录 Q147 精确提升 F64 | 1176 | ae20aee67201d814545456cc737ebe3f5e70bbfc2aea21ecdfa3ca52478ba640 |
| 原保存完整 196 头 F64 | 1568 | 8a7344987563339d278c9d7cb3a0a369d3f14633975795cc85ec113af9fa9616 |

147 个原 rounding 行身份连续、完整；原模型解析后的完整 196 个 IEEE 字与原 head NPZ 一致。49 个 B 字与当前 SHARED_PARAMETERS 的固定 B 字逐字相同。移除三条可编辑 Q 行和三个 Q bias 后，候选和 R3 的全部规范化 JSON 字节相同，包括 signed-zero 的序列化身份。

ANCHOR_BYTE_LINEAGE_RESULT.json 是本次只读元数据检查的真实结果：5607 字节，SHA256 70479694d7c6dc442d512340d43c0def73f47541b9a5574327a83f429751f6c8。没有新精确比较求值、范数、隐藏层点积或网络调用。早先两个归档清单字段解析错误也在结果内保留，不将其改写为科学失败或额外科学运行。

## 5. 解析线段主证明通过

审阅的原文为 Hepta_Feasible_Anchor_Stored_Weight_Repair_20261220_ZH.md，8246 字节，SHA256 77997d0e31ed1f971c6344c9ca38ba17c1e74f849594fc4a8392a6f650068e58。

对 z(t)=v+t(u-v)，每条原活跃 slack 都是 s_i(v)+t(s_i(u)-s_i(v))。在锚点通过的前提下，只有失败的 v 行会新增下界；其分母严格为正。所有下界与 [0,1] 相交得到 [t_min,1]。端点均通过的仿射行不会在中间失效。固定 B 的其余条件继承；完整 parent 球及坐标盒对精确线段保持凸性。

在线段上最小化到冻结 q0 的平方距离，非零 d=u-v 给出未约束最小点 -d·(v-q0)/(d·d)，再投影至可行 t 区间即可。该结论只对这条方向和连续原比较成立，不是全 Q147 空间最优，也不是 NDU 最大化。

本次原最小比较 slack 为正，在同门来源成立时，可以推断这条连续线段的比较可行段包含靠近 u 的非零长度区间；这不保证存在不同于 u 的可接受 F32 存储向量，更不能把“连续可行段非退化”当作实际增益。

## 6. F32 与实现的三个明确边界

### 6.1 必须直接有理数到 F32

z(t) 一般是有理数，不保证能由 binary64 精确表示。应以分子、分母进行一次 RN32 ties-to-even。先 float(z) 再调用旧 round_f64_word_to_f32，会插入一次未经合同允许的 F64 舍入；在半格附近可能双重舍入。旧 F64-word RN32 模块可复用其 F32 精确提升与邻点解释，但不能直接当作一般有理输入的量化器。

同样，u-v、端点 slack、t_min 和 t_free 应用精确原字对应的有理数计算。两个 F32 数差在任意指数跨度下也不能不加证明地视为 F64 精确结果。

### 6.2 误差充分域不能代替原门

原文 E_j=2^-24 max(|v_j|,|u_j|)+2^-150 是覆盖 normal/subnormal 的有效保守界。由 E_i=sum |a_ij|E_j 可得 s_i(q)>=s_i(z)-E_i。E_i 的构造是真实有理乘加，须计成本。

要求 s_i(z)>=E_i 的各行可能给 t 下界、上界或常量条件。原文同时保留这三种情形是正确的。即使锚点通过原门，它也未必满足 E_i；充分区间为空不等于 F32 线段无解。

原坐标盒由 RN32 数值单调性继承，原球不因此继承。保守球误差式正确；最终仍须对保存后的完整 196 头执行同一精确 R4。

### 6.3 signed zero 与有限单元

原文已要求端点直接保留原字，这一要求正确。建议后继合同进一步固定：内部精确零用 +0，非零输入舍入为零时保留输入符号。若枚举存储单元，除了相邻数中点，还应显式列出零交叉和两个端点；数值恒为零而端点字分别为 +0、-0 的坐标也不能丢掉端点身份。

d=0 时“只有一个点”指实数向量；可能仍有两个零符号字身份。确定性提议器需预先规定此退化情况保留哪一个已有端点，不能由测试后选择。

## 7. 原生内域仍然未知

原 CANDIDATE_FREEZE 明确写 continuous_point_all_robust_slacks_exactly_verified=false。原保存模型只证明舍入后位于原 outer box；未保存它在新 native/Adam directed inner box 及全部额外 RN reserve 行上的精确通过结果。

因此当前可以使用的事实是：

- 939b 是同原门的已保存可行锚点。
- 新 native 内域包含它：未知。
- 新 native 内域有严格 Slater 点：未建立。
- 八轮 46 条内域违规与存储后的 45 条原门失败，均保持原结论。
- 再加更多原生 sweep 是否解决收敛或表示保守性问题：没有由本次静审证明。

## 8. 下一份有限实验可冻结的最小方法

建议只提议一个点：用同一 H、原 RHS、两端点和固定 q0 计算全部原 slack 与闭式 t_min，再按连续线段的 L2 规则得到唯一 t_cont。对该唯一精确有理向量做一次直接 RN32，固定 B 和所有非 Q 字；保存完整候选；执行原 46686、原 outer box、完整字节不变和存储提升门。

本提议不使用额外 E 内域选择 t，也不保证量化后一定通过。若拒绝，保留完整失败和已有锚点，禁止自适应试下一个 t。若候选与 939b 相同，报告复用旧点，不计新收益；若通过且不同，也只是结构合同通过，实际 Actor、价值和未见数据仍需独立合同。

在数值代码落地前必须补齐直接有理 RN32 的实现来源或独立有限资格。当前仅完成方法与来源；没有计算 t、生成候选或改变任何原实验。

## 9. 源码审阅依据与计数

已全文静读：原 compiler.py、原 fresh_constraints.py、common compile_same_q147_rows.py、shared_q147_codec.py、当前 load_shared_problem.py / exact_shared_final.py，以及原 candidate freeze 与执行流程的相关完整函数。原输入逐字恢复和哈希验证不作为新的模型实验。

本次科学工作计数：模型 0、Actor 0、DP 0、求解器 0、训练 0、梯度 0、RN32 0、原门数值重放 0、新候选 0。147 个 F32 词是已保存词的无损恢复，不是新的量化输出。后继所有 exact dot、候选、量化和验收成本另行冻结。
