# 既有递归 NDU 与成对有限样本结果：只读源码核对

本次核对确认：两份既有协议所列的三个 Python 科学源码 SHA-256，与其原资格结果及固定当前源码全部一致；原协议引用的 `recursive.rs` 和 `RECURSIVE_UTILITY.md`，从 `d41e7663870ad0cdebbdacc98a1d11986b31911c` 到审计固定点 `e5c00fbf829a86a7be54cd954436f9d502ad2875` 字节完全相同。第三个绑定文件 `NDU_FBSDE_SPEC.md` 有后续文献来源段落更新，不能称三份绑定文件全部未变。

这是读取固定 Git 对象、协议和已保存回执的审计，没有重新执行原资格、编译 Rust、执行 HIA、读取 Checkpoint、生成世界或训练。新科学资格运行次数为 0。执行的 `audit_sources.py` 仅调用只读 Git 命令、计算文件散列并写入这个新的独立审计目录。

## 1. 固定源码及变更范围

| 原绑定路径 | d41e766 与 e5c00fb 的关系 | SHA-256 或变化 |
|---|---|---|
| `codex-rs/hepta-ndu/src/recursive.rs` | 完全相同，5,219 字节；Git blob `e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d` | `8f5b71cbbc217d4b07a0d4797944eedf5d3c3bd3884cd6fbcb304a48318102fb` |
| `codex-rs/hepta-ndu/RECURSIVE_UTILITY.md` | 完全相同，2,544 字节；Git blob `7d706fac79df55512ce6af6af6012c05e6d99a3b` | `597430b09d42df8f7b9d1fff3c1aecb146acebc75107f833adccf36673dcdc7b` |
| `docs/learning/NDU_FBSDE_SPEC.md` | 原 32,126 字节，现 36,131 字节；只有 parameter-field 文献绑定与工程迁移小节变更 | 原 `199c18d5cbee45434128b0511e4f5a1de103a85e39d1ada44849f920621d9c17`；现 `cf6c06c9705828d65ce5318cec3af076a919b5f5e141ecc1837546ee91e97216` |

原协议及原结果的三个 d41e766 Git blob 绑定全部与实际对象匹配。完整文档差异保存在 `NDU_FBSDE_SPEC_source_only.diff`：将历史 ICLR 文稿引用更新为固定的 hepta-papers/JMLR 来源，保留历史负结果，补充状态、目标、辨识与真实执行范围说明。该差异没有修改 `recursive.rs`。原资格仍然绑定原完整规范文件；本审计不追认新规范段落已被原资格执行过。

可以据此说“原资格所审阅的递归 Rust 文件在 e5c00fb 没变”。不能据此说“完整依赖闭包、编译产物或部署二进制相同”。本次没有构建这些对象。

固定来源：[原 recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d41e7663870ad0cdebbdacc98a1d11986b31911c/codex-rs/hepta-ndu/src/recursive.rs)，[当前审计点 recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e5c00fbf829a86a7be54cd954436f9d502ad2875/codex-rs/hepta-ndu/src/recursive.rs)，[当前审计点 NDU 规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e5c00fbf829a86a7be54cd954436f9d502ad2875/docs/learning/NDU_FBSDE_SPEC.md)。

## 2. 协议、结果和科学源码是否对应

三个科学文件的实际 SHA 均同时匹配协议和原结果：

| 科学文件 | SHA-256 |
|---|---|
| `qualify_recursive_ndu_safe.py` | `7233dac2fe4906c30c9bead8d60845a1911d4da3e2f7cadc2704d824ef8d936e` |
| `paired_ndu_bounds.py` | `82003bf018ff7f642ade536f0bf6cc1991bf528842dfcb244b96f3a1aa85bae4` |
| `qualify_paired_ndu_bounds.py` | `3aa49610b400a5b43551f3b845e5ddf0ed57952a5e0af4eb2146ac0a7dae31e2` |

两份协议、两份结果、两份文档及三个源码文件的完整路径、长度、Git blob 和 SHA 均在 `RESULT.json`。原始结果的散列分别为：

- `RECURSIVE_NDU_QUALIFICATION.json`：`6cb69c2f62cda4ea644c0fa267e44fd35d76077cd18557f03810ea167e3d686c`。
- `PAIRED_NDU_BOUNDS_QUALIFICATION.json`：`c6fd9259ee4052d12f5bd2a46c6298dd8f85bf9d792df9f3b4895b599eb47504`。

来源目录：[root_theory at e5c00fb](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e5c00fbf829a86a7be54cd954436f9d502ad2875/research/wsp_continuation_20261226_e044/root_theory)。

## 3. 既有递归结果究竟证明和执行到哪里

现有 Rust 函数是有限时域、标量、零噪声的递归效用路径。它检查 1–512 个事件、上下界、非零上下文摘要、连续序号、事件摘要唯一性以及折扣在 [0,1]。递推调用 Q32 ties-to-even 乘法，随后在 i128 中相加和裁剪，再转换为 i64；结果摘要绑定输入上下文、事件、值路径和投影次数，返回 `DENY_ALL` authority。输入摘要存在本身不验证外部来源、合法动作或结果观察者。这些是源码层面的读取结论。

文档给出的有限 DAG 改善结论有明确条件：固定外部目标、转移法则和终值；相关域内每个动作算子对后继值坐标单调；候选策略在全部相关状态相对于基线值有非负优势，包含新到达的状态。状态混叠必须使用各状态安全动作的交集。局部严格改善不保证根节点严格改善，弱单调、不可达状态、裁剪及量化都可能消除严格性。

原资格记录为 Python 整数/Fraction 参考算术：

- 192 个策略对，81 个满足安全条件，42 个根节点严格改善。
- 2,268 个 Q32 乘法单调对、6,804 个投影单调对、8 个有符号半整数舍入检查。
- 729 个二维驱动、非标准协方差尺度下的 Euler 有序二元值对。
- 人工 Euler 反例明确显示：后继值从 (0,0) 变成 (1,0)，局部优势非负，但非单调算子有效权重为 (-1/2,3/2)，根值变成 -1/2；裁剪不恢复序关系。缩短步长的例子只是一组独立正例，没有声明固定总时域收敛。
- 原记录 CPU 0.077941053 秒、wall 0.079938386 秒、max RSS 11,264 KiB；Rust 执行 0、native 调用 0、模型调用 0、优化器调用 0。

这些计数是已有人工资格记录，不是本次新增运行，也不是完整状态空间的穷尽证明。参考 Q32 golden 与源码一致性不等于执行过 Rust 或 HIA。完整多驱动随机 FBSDE、动作图求解器和真实模型端到端改善仍不在本资格范围。

## 4. 成对有限样本结果的适用范围

成对界针对文档声明的静态尾部风险目标，条件包括固定训练所得模型与比较族、独立同分布的 world 样本，以及每个 world 内精确归一化的 Fraction PMF。同一个 world 的路径分支不能当成多个独立样本。PMF 区间不等于精确 PMF，当前程序也没有完成这类区间误差传播。

文档使用有限网格确定性误差、配对样本方差、有限族联合界和向外舍入的平方根/对数上界。差值中的网格误差为正负一个 e，不是自动叠加成正负两个 e；separable 差值结构用于上下包络，不能把该结论泛化为任意区间矩阵的 minimax 恒等式。first-divergence 耦合的稀有分支反例说明，有限观察结果相同不能推出总体策略质量相同。

原资格计数为：151 个网格分布、729 个可分离矩阵、256 个方差等式、64 个向外平方根、6 个稀有切换例、16 个完整有限采样组合，以及 6 个无效输入拒绝。CPU 0.221862808 秒，wall 0.224132010 秒，max RSS 11,904 KiB。16 个有限采样组合是功能例子，不是统计定理的普遍覆盖率证明。

这份资格的 checkpoint、Actor、训练世界、测试世界、拟合和 native 调用全部为 0。它可以作为预声明、成对比较和拒绝错误“零差异”推断的参考层；不能称其已认证一般递归 NDU 程序或当前 Laya Checkpoint。

## 5. 与本轮 WSP 报告的关系

本轮报告应保留这些已有条件性结果：它们为安全策略比较、量化保序、非单调 Continuation 反例和有限样本风险门提供理论与参考算术。它们没有补齐真实状态表示的充分性、全域界来源、完整 Reset 动力学、实际策略的全状态改善检查或公共 native 路由。当前独立的 HIA 单列余量核和真实 native 工件 patch/restore 链，也不能反向把这两份 Python 资格改写为原生 NDU 资格。

本审计没有改动任何原协议、原结果、科学源码、部署配置或生产状态。原始文件通过固定 Git 对象读取；这个目录只包含可复查的读取脚本、新审计结果、实际文档差异和说明。
