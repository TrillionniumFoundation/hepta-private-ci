# NDU 原目标的研究接续：既有证明、当前新增与下一缺口

本说明固定读回到 `7516ab2b0caf42b53957974556ba3da2b27caab9`，并使用各原件的 Git blob 身份。它整理同一研究线的依赖，避免将已有数学结论再次写成新贡献。2027-01-02 增量回链已完成的实际方向、原件读回与 Copy5 门；编辑本文不重跑既有科学。

## 1. 已有成果应直接复用

| 已有材料 | 已经解决的问题 | 本轮如何使用 |
| --- | --- | --- |
| `utility_objective_anchor_v2/UTILITY_OBJECTIVE_ANCHOR_V2_ZH.md`，blob `12df9347dbc4853418e5256bb5ce792602506148` | 固定质量反馈下改变效用偏好参数可能提高效用数值，却没有提高输出质量；训练目标须有外部锚定 | 比较候选时固定 profile、评分、成本和数据分割，不能同时重定义验收目标 |
| `ndu_training_gradient_v1/THEORY_SOURCE_ONLY_V1_ZH.md`，blob `827401361de54e4ceff8b451c87d60bf6c4f4ca3` | 完整矩与概率导数、共享参数项、有限 max 的严格分支及 tie 方向导数、经验 batch 插件偏差 | 新最优分支材料复用这些通用规则；新增重点是 unscaled 数值资格、完整 child 区间、非单调策略集合与根目标上下文 |
| `ndu_merton_time_scale_v2/basis/NDU_MERTON_TIME_SCALE_V2_ZH.md`，blob `4ee867f0bc6d59eaf3628ccbf59ba887da86f5e8` | 时间族、continuation 单调性、一步稳定性、生成元局部展开、光滑解条件下累计误差、BSDE 符号与 HCSN 时钟接线 | 继续沿明确的离散事件目标或经过同步缩放的新时间族推进；不能只改 elapsed 就声称连续时间极限成立 |
| 同目录 `INDEPENDENT_REVIEW_V2_ZH.md`，blob `13557bcbef45f9d956cd272e8b26ac223fc47fee` | 对上述 V2 的 17 项公式及 6 个源接口逐项复核，修正局部误差充分条件的表述 | 作者原稿保留预审状态文字；实际接受状态应连同独立审阅和目录 README 一起读取 |

表中四件材料位于本研究主目录。另已全文核读 `research/wsp_checkpoint_bridge_20261229_c072/` 的三个既有结果：`NDU_CONVEX_WEIGHT_EDITOR_DERIVATION_ZH.md`（blob `3f0b3b187573bc72d979332679c9232554e56ef5`）、`NDU_SHARP_BOX_MONOTONICITY_ZH.md`（`bc191d4c047cdb4960f27261824cb9eccafb32b0`）和 `NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md`（`b3083bfad6b1954ce9d0c77526e5740cb694058b`）。它们已经给出仿射输出的精确凸/SOCP 子问题、固定概率盒域的锐单调条件，以及保留原 tanh/MSE 的末层凸编辑域。后续应复用这些结论，推进真实数据、参数和成本绑定。根代理没有重跑这些材料保留的旧科学执行。

## 2. 本轮新增连接在哪里

完整 NDU 训练链需要依次处理固定策略值、固定策略导数、策略选择、最优值方向导数以及真正的模型输出。它们有不同输入和证明义务。

`c7674a2d…` 修复的是节点 F64 输入下的错误接受；`62ddb740…` 把真实 child value/tangent 区间逐层传播。最优分支的 8 个精确例检验 active-set 解释及非单调反例，根目标上下文的 4 个精确例检验执行中替换子策略时应保留的祖先、兄弟与费用依赖。后者给出的全导数是 `23/144`，只保留 child 项会得到 `1/24`，遗漏 `17/144`。这些新例和数值接线没有重新发现有限光滑分支 max 的一般方向导数定理。

完整有限策略集合实现 `16da8b16…` 已实际完成五个夹具：20 个组合中 2 个共享 key 冲突在计算前拒绝，其余 18 个点提议和完整区间包围均通过；另保留精确 tie、F64 同点但真值差 2^-56、重复 marks 与不同费用的实际检查。该运行没有模型调用，五例的 H 均为线性 2u；18 次点入口没有二分迭代。原件及两份独立读回已[发布](content_conditional_control_20270101/finite_policy_frontier_20270101/ACTUAL_READOUT_ZH.md)。

非单调区域需要完整相容策略集合，不能按每个 child 的当前标量值提前删去较小候选。相容性还包括同一观察共用后续策略、共享决策 key 不能选冲突动作、逐条费用及其方向仍须保留。有限集合全局最优是固定根目标下的预承诺结论；运行中只最大化局部标量 NDU 需要额外时间一致性条件。

根目标上下文给出另一条实现路线：把原目标对当前子策略的依赖保留在重规划状态中。若当前可用信息或条件 law 改变，必须说明是否仍在解原先声明的问题；不能仅凭复用一个旧数值上下文就认定目标与后验更新相容。共享资源或参数会影响多个分支时，单一 child 标量接口也不够。

## 3. 从实际负结果接向既有真实 NDU 凸编辑域

原 65 系数 ridge 实验的四个候选在 validation 上均劣于 silence，所有原始失败保留。固定 rank8 / 四折训练 speaker 候选 `e4701ca5…` 现已真实执行一次：OOF 在四个预声明 λ 中选中 1000，但四个 OOF 汇总均不优于静音。全训练 refit 的 MSE 为 0.0049277569034791874，低于静音 0.004929705529560645；validation 为 0.0003065081519211146，高于静音 0.00030650454992974256。原门拒绝 rank8，最终仍选 silence。PCA 与正规方程数值守卫通过。

rank8 拟合标准化隐表示上的 atanh-ridge 代理，再以固定经验 NDU 选择有限超参数。80 次 F64 二分返回的分数是该预定数值排序，不是全域最优性的区间证明；MAC 和时间工作账没有自动成为 common_value 中的费用项。[实际原件与读出](speech_speakerfold_rank8_20270101/actual/ACTUAL_READOUT_ZH.md)保留了该负结果和全部实际工作。

保留真实 tanh、原 MSE 与原 NDU 的凸子问题已在前述 WSP 材料中证明，当前缺口是把它接到本次实际 frozen hidden、候选末层、训练目标及固定 image 部分。只要上游表示、末层位置和坐标相同，若干头可以先线性合成 W/b，再沿原图执行一个末层；waveform 加权则是另一种输出族和费用合同。

[冻结头组合合同](content_conditional_control_20270101/theory/FROZEN_HEAD_CONVEX_NDU_CONTRACT_ZH.md)给出真实梯度、可行域内外包围、低维线性最优差上界、折回误差与一次末层成本接口。它把既有结果参数化，没有重复宣称新的全网络凸性定理。下一资格先检验零头的训练方向相关量：严格正可保证足够小的合法训练上升步；所有目录方向非正则证明零头在该指定凸域内全局最优；跨零包围明确未判定。这些结论都不自动保证 validation 或语义质量。

本次保留了三个 split 的 hidden、来源 META、OOF 缓存和候选参数；e470 的固定 image 逐行 loss 未单独保存。历史 Torch atoms 的输入、行序和参数身份现已对齐，NumPy 归约次序的紧算术桥仍需实测。原二进制摘要或旧归约结果不能替代该桥。[新Colab导入探针](image_law_reconstruction_20270102/import_probe_v2/README_ZH.md)已在实际Python 3.13.18 / Torch 2.14.1+cpu / NumPy 2.4.6上完成四输入和22参数张量身份核对，0前向与loss；该环境与历史组合不同，后续算术比较须单独绑定实际预测。

原[fullfit 方向实际](content_conditional_control_20270101/frozen_head_direction_stdlib_20270102/actual_local_v2/)已取得严格正方向与 45 项独立读回；α=1 对应原已拒绝 fullfit，不重新解释为泛化成功。另一[OOF 原结果](content_conditional_control_20270101/oof_output_portfolio_20270102/actual_v1/RESULT.json)的四个方向全部严格负，81 项独立保存行复核通过；凹性与盒域单调性推出四输出非负 simplex 中零组合唯一最优。这个结论对每个固定且符合支持条件的 image law 成立，不冒充其未保存 atoms 的逐字重建。

继续研究的有号输出族允许反向；有限步先固定曲率界和二进制步长，同时约束原共同 F 和平均 speech MSE 的改善。四条 ray 的改善不等于四维联合最优，联合优化另需六个交叉 Gram 项。OOF 已参与 λ 选择且 encoder 曾在训练 speakers 上训练；实际输出误差、参数折回、PCM 量化与独立任务收益分别验收。详见[实际方向与目录归约](RESEARCH_DELTA_20270102_288D085A_ZH.md)。

## 4. Merton 类比和 HIA 的具体位置

Merton 的跨期组合模型从受控财富动力学、资源约束和偏好构造动态选择；Duffie–Epstein 的递归效用结果也有各自的单调性、适定性与动态结构条件。[Merton 1971 原论文](https://www.sfu.ca/~kkasa/Merton_71.pdf)与 [Duffie–Epstein 1992 作者版](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)提供理论背景。多模态生成中必须实际定义的是合法信息、输出状态、配对的条件回报、资源消耗和停止/恢复行为，不能把财富比例公式直接解释成各模态 token 比例。

HIA 可承载固定语义下的状态推进、预算、机器算术、动作授权与回执，并为已定义算子提供性能优化。自然条件 law、内容评分和原目标一致性仍须由数据及模型合同给出。当前 finite-policy、rank8 和 HCSN belief 三条工作应分别接入控制正确性、冻结表示泛化和状态估计，再通过同一任务及费用合同做端到端验证。


## 5. R5 原科学执行的后续状态

[R5 后续执行与跨仓原件](R5_EXECUTION_CROSS_REPOSITORY_UPDATE_20270102_E789_ZH.md)更新了此前输入缺失状态：17/17原输入恢复后，原科学任务实际完成并独立读回；原十候选目录的统一最优性也已证明。完整执行不等于生成器质量改善，copy准入和未来目标仍沿各自新合同推进。本节只回链既有实际结果，没有重跑旧科学。

## 6. 复用实际控制并推进新的任务

原 Copy5 正常执行、前缀恢复与计费失败已由 243 项保存件复核确认；新[可选前缀门](content_conditional_control_20270101/copy_catalog_20270101/optional_prefix_gate_v1/README.md)已完成 22 例，四项有理 margin 合成十四条严格支配边。单计划 native 的实际成本与 owner 新绑定继续推进，不能按原五路成本做比例估计。

[视频 V2](natural_inputs/video_prediction_v2/README_ZH.md)保留了两 HCSN seed 对 copy 的有限正结果及 MLP 更强基线。[原三个FUTURE文件](content_conditional_control_20270101/video_future_recovery_20270102/ACTUAL_READOUT_ZH.md)现已完整恢复：固定34 captures第4–7帧共136帧，三文件417,792字节全部匹配原长度和SHA256，136帧块与顺序独立检查通过。恢复不调整候选或样本，0模型/训练/质量评分；新27路未来任务仍须真实输出、paired law、同根成本及采用/恢复资格。
