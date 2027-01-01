# 固定 770c35ce 的 NDU／时钟／renderer 增量审阅

固定仓库：`TrillionniumFoundation/hepta-private-ci`；提交 `770c35ce298cc06046ce1b9ce748aa5453f484e0`。本审阅没有追后续 head，没有运行源码、模型、oracle、测试或 GPU，没有修改仓库或推送。固定来源、Git blob、SHA256 与完整阅读范围见 [来源清单](NDU_DELTA_READSET.json)，结构覆盖和根代理身份复核见 [范围记录](NDU_DELTA_SCOPE.json)。原件可按清单中的固定 GitHub URL 取得；本轮工作目录另保留元数据原响应。

## 1. 这是合并与发布历史，不能按提交数计实验

该提交有两个亲本：第一亲 `41c783c2aa3fee85108c9000074717891b89826a` 是本轮 PFT 证据发布；第二亲 `78337115a165a755cb47ff84edfc1a956bae4f5f` 的消息为 `research(ndu): Publication records [68/68]`。合并消息说明保留 Bank6 原执行、HIA 有限历史及已接受理论，并保留并行 main。

固定 compare 为 ahead 69、behind 0、merge base 等于第一亲，返回 300 条路径；达到返回上限，不能据此列举完整差异。69 不能解释为 69 次新实验。本轮已读三份控制理论明确没有新增科学执行；Bank6 是历史普通测试原件；renderer 是失败窗口的部分执行原件。历史 `FINAL_TREE_GATE_V1.json` 绑定的是 `2168905c…` 的 2,099 路径发布，不是本提交新跑了 2,099 项检查。

[合并提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/770c35ce298cc06046ce1b9ce748aa5453f484e0)；[历史发布门](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/770c35ce298cc06046ce1b9ce748aa5453f484e0/research/ndu_portfolio_continuation_20261229/publication_closures_v1/runtime_publication_2099_v1/FINAL_TREE_GATE_V1.json)。

## 2. 有界覆盖，不把目录清点称为逐件验证

portfolio 顶层目录返回 157 项，含 10 文件、147 子目录；其完整递归树请求发生 `Transport closed`，未声称取得整个 portfolio 的完整文件集合。以下六个固定子树的递归响应均 `truncated=false`：

| 子树 | 条目 | 文件路径 | 目录 |
|---|---:|---:|---:|
| hcsn_compute_clock_risk_v1 | 4 | 4 | 0 |
| ndu_live_control_theory_v2 | 18 | 13 | 5 |
| hia_exact_dyadic_renderer_v2 | 105 | 83 | 22 |
| real_bank_attained_composition_source_v1 | 1,132 | 889 | 243 |
| publication_closures_v1 | 40 | 29 | 11 |
| natural_backend_mp1_increment_v1 | 6 | 6 | 0 |

这些是结构清点，共 1,024 个文件路径，并非 1,024 个独立对象、模型或已读文件。实际全文读了 13 份重点材料，共 1,388 行；全部复算 Git blob 与下载身份一致。没有解包大载体、读取私有控制 envelope，或逐条复算历史数值输出。`natural_backend_mp1_increment_v1` 只清点元数据，未作内容审计。

## 3. 架构必须区分三种控制量及三种时钟

新 `COMPUTE_CLOCK_AND_RISK_V1_ZH.md` 给出直接影响基座设计的限定：计算服务份额 α、同时施加的输出风险敞口 w、终端输出选择／混合，不能共用一个“组合权重”的动力解释。

在明确的正交噪声与服务时钟模型下，计算份额对应漂移 αb、扩散 sqrt(α)σ，故生成元对 α 线性；在相应连续 driver 下，局部 Hamiltonian 同样可为线性。仅 simplex 约束时存在纯模式最优点；额外线性预算下极点可以有多个非零分量。不能把 GPU 时间份额当作扩散振幅，再无条件套 Merton 二次组合公式。

只有实际同时施加的振幅敞口、声明的公共噪声坐标及价值曲率／风险项，才产生文中给出的二次矩阵 R；R 的半正定性仍有条件。固定槽 moment-NDU、随机动作混合及跳跃 driver 也不能自动继承该连续模型。熵或二次费用若原目标没有，不能为了得到平滑分配临时加入。

四相 belief 的 rate 是环境物理速率，不能因暂停某模态或增加算力而乘 α。观察频率控制应建模“环境持续传播＋策略决定观察到达”；内部生成深度才可依实际 kernel 使用服务时钟。物理 elapsed、内部服务时钟、费用／墙钟均须保留。此结论补充本轮混合状态架构，不要求把 facts、年龄、belief 与计算状态做同速衰减。

[时钟与风险理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/770c35ce298cc06046ce1b9ce748aa5453f484e0/research/ndu_portfolio_continuation_20261229/hcsn_compute_clock_risk_v1/COMPUTE_CLOCK_AND_RISK_V1_ZH.md)，Git blob `56f1b8c250223ad5be4f634a739de4da0b184153`。

## 4. Live／dynamic 控制是有条件的数学接口，不是已实现全局 RSI

在线控制把参数版本放入状态，把编辑、验证、失败、回滚和保留费用放入同一固定转移与效用。其有限策略改进界依赖整个共同函数盒上的单调性、sup-norm Lipschitz 性、可见信息可测性及全部相关状态／动作上的 Q 误差上界；有限验证集的平均误差不能替代这些前提。零误差只给非劣；严格净改进还需要真实改进下界超过后继误差和完整成本。

dynamic 稿的算子扰动递推及 `2E+ε` 策略损失界同样要求共同模型、策略类和统一误差。原四相／Gamma 的小数值误差不自动提供通用 critic 误差 δ 或 E，也不证明真实联合观察律已校准。

固定提前权重、终端可观测后选权重、全程影响转移的资源控制是不同策略类。两终态例子中，固定权重最优平均值 −1/4、合法终端自适应值 0；若先固定某一终态最优权重，其总体均值可为 −1/2。不能把一条随机样本的 attained path 当作完整随机问题可取得下界。终端状态不可见、费用未计或权重影响此前转移时，终端逐状态 maximizer 的取得证明不适用。

这支持明确 owner 动作、belief 与参数版本的控制接口；不闭合 encoder 充分性、全模态共同效用、未知动力、非凸全局优化或自主参数采用。NDU subject 仍按原 System／Domain／Agent／Episode 合同，不新增“Cell 自己就是全局 NDU”的权限含义。

[在线控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/770c35ce298cc06046ce1b9ce748aa5453f484e0/research/ndu_portfolio_continuation_20261229/ndu_live_control_theory_v2/online/NDU_LIVE_OUTPUT_AND_WEIGHT_EDIT_CONTROL_V2_ZH.md)，blob `91e70d94333e8ba9f79320fca1adb7b163b7daba`；[动态随机扩展](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/770c35ce298cc06046ce1b9ce748aa5453f484e0/research/ndu_portfolio_continuation_20261229/ndu_live_control_theory_v2/dynamic/basis/NDU_HCSN_DYNAMIC_OUTPUT_RANDOM_EXTENSION_V1_ZH.md)，blob `8ba724db1ad8637e1701da3142780fa46bd96d09`。

## 5. Bank6 已有真实普通测试，真实银行／模型调用仍为零

此次全文读 ROOT 接受、原 terminal、六项 unittest stderr、范围说明与发布状态。原日志实际为 `Ran 6 tests in 2.732s / OK`；监督记录科学 exit 0。接受记录明确是 `SYNTHETIC_ORDINARY`，没有真实 bank、owner、model 或 renderer 调用；不能因目录叫 `real_bank` 就把六项通过写成真实全模态端到端采用。

原记录报告完整首图 2,478 节点、33 次 h1 返回、一个取得路径；第二全图和 path inverse 均为零。完整图 Journal 在测试内存中核验，22 条／7,579,182 B 没有作为独立完整 Journal 交付。第六项故意触发后段 deadline 并保留局部返回，套件通过没有抹掉该负控状态。原 `archive_pending` 与早期 PENDING 保留；后继接受和归档回执另行关闭交付，不能改写历史原件。

本审阅没有读取 133,763 B 完整 stdout 或解包 438 成员 ZIP，因此上述图计数和交付闭合范围按已读 ROOT 接受记录报告，没有认领独立全数组复算。

[Bank6 接受记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/770c35ce298cc06046ce1b9ce748aa5453f484e0/research/ndu_portfolio_continuation_20261229/real_bank_attained_composition_source_v1/ordinary6_actual_v1/ROOT_ACTUAL_ACCEPTANCE_V1.json)，blob `6e3e42c75999c549fc836740fadc6ec52c753abc`；[原测试日志](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/770c35ce298cc06046ce1b9ce748aa5453f484e0/research/ndu_portfolio_continuation_20261229/real_bank_attained_composition_source_v1/ordinary6_actual_v1/actual/unittest.stderr.log)，blob `d1966c37c9cba8ea0c4fd83fcbb85253228469dc`。

## 6. HIA renderer 的最新状态是部分执行，不是有限资格通过

不能沿用较早 theory 的“仍在准备”而遗漏后续失败窗口；也不能把 Core 准入写成 native 成功。`finite12_v2` 原窗口完成 1 prepare、12 个独立整数 oracle、4 artifact、1 context、1 candidate 与 1 Core verify；**emit、evaluate、VM、native、postcheck、adopt 全部为 0**。十二案例的候选完整输出比较未执行。

原科学／总窗口分别为 540／600 秒；停止观察约 578.303748 秒，后继 Library 身份核验约 638.018172 秒，已超总窗口。旧 context 绝对到期；后续必须独立冻结新执行，不能借新 key 延续旧窗口资格。服务 worker 成功只说明传输与准入完成，不代表程序执行；commit 位也不单独证明成功返回与完整输出。

这条双候选 image／speech dyadic renderer 不能继承本轮 `phase_full_step` 的 179 例资格；同样，Phase 的实际 native 资格不能关闭该 renderer 的 VM/native blocker。两者源码、数值合同、调用与 owner 接线不同。

[最新发布状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/770c35ce298cc06046ce1b9ce748aa5453f484e0/research/ndu_portfolio_continuation_20261229/hia_exact_dyadic_renderer_v2/finite12_v2/PUBLICATION_STATUS_ZH.md)，blob `0029b016a7dfc558fcf49e07033fbfa8270c7699`；[原部分执行审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/770c35ce298cc06046ce1b9ce748aa5453f484e0/research/ndu_portfolio_continuation_20261229/hia_exact_dyadic_renderer_v2/finite12_v2/actual_partial_v1/ROOT_PARTIAL_ACTUAL_REVIEW_V1.json)，blob `64c84e17594f7d1f0e100aff2b2512ae8cba3591`。未把完整 2,374 行 service terminal 或大 carrier 称为本轮已读。

## 7. 总审计建议增补

建议在架构中显式加入“计算服务份额／环境动力／终端输出权重”的分离合同；在控制层说明统一误差前提与终端可观测策略类；在进度表分别登记 Bank6 六项普通测试通过、renderer 原窗口部分执行但数值门未运行。不要把合并、source acceptance、Core admission、普通合成测试与真实多模态任务完成合为一个阶段。

dynamic 文档还引用历史 Natural46 residual readout：同一 23,638 测试字节的 baseline NLL 2.377333、validation 选择候选约 2.371121，伴随 ECE 退步、128 次接受更新、iteration budget 停止和重复使用 holdout。这里仅核读该理论稿的历史引述，未独立取得对应完整 run；若总报告补入，应按探索性历史结果标记，不能拿它替代本轮直接赋权、独立留出或完整 foundation 训练证据。

本增量没有推翻本轮混合 HCSN／facts／belief／typed owner 的选择；它进一步限定可主张的控制模型与执行边界。此次审阅新增科学执行为零。
