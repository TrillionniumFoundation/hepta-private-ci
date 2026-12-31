# 最新参数场源码与共享评分头的接口审计

日期：2026-12-31（America/New_York）。固定提交：hepta-private-ci 0ff442e77804835195797c10fdc65985b02b1acc；Hepta 7fb3fdd15bf2be1ec02fd1c1851a3bbfeb505894。本次为源码与数学接口审阅，新增模型前向、权重写入和数值求解均为零。

## 1. 主分支增量

private-ci 相对 R7 核对的 a45025343c6953b93ce20f19bab233e91810f819 前进 195 个提交；compare 只列出首 300 个文件，不能代表全部差异已审完。随后直接读取固定目录、历史、六个求解模块完整源码及相应说明，身份见 SOURCE_REVIEW.json。

| 模块 | 完整源码 blob | 实际对象 |
|---|---|---|
| summary_transport.py | ff00b17d5282032911334715bfc766cca601ded4 | 完整 QR 目标统计量搬运；低秩漂移需联合交叉统计 |
| margin_readout.py | 91b0c253cb50a802225e00250c903e2ea6919f67 | 单查询、多输出行的最小 Frobenius 编辑 |
| metric_margin_readout.py | 076883502426eccba75dcf33d93db1c978f439d6 | 同父代数 teacher 的软保留 metric |
| completion_readout.py | bc41bd064c94241d0498ed3822b75a6543e81a18 | 固定目标前缀特征的指定 logit 位移插值 |
| joint_margin_dual.py | d039d8c285c7cb8f93f47cedf34ec788a71bdec1 | 多输出行联合 margin 活动集二次规划 |
| linear_feasibility.py | f67f3e1ca51a27271deab0a37b70aa4d04939681 | 给定有理乘子核验固定线性问题不可行性 |

这些构造均需要已知父权重、实际特征和明确目标；它们选择有效新读出，不唯一恢复未知 backbone。

joint_margin_dual 对实际存储后 F64 margin 使用字面值 >= m，将数值收敛与 actual_storage_gates_pass 分开。margin_readout 的共同 _margin 使用 actual >= requested*(1−1e−10)，metric 和 completion 也调用该函数，不能继承前者的严格 margin 门。原科学门、构造余量和真实消费者检查须分别保留。

teacher metric 可省略目标交叉项，仅因其定义同父、同特征的代数 teacher D=H W0^T。实际 F32 logits、新真值、其他 parent 或旧表征输出不能默认满足此等式。共享 Summary 类型不意味着目标可互换。

## 2. 真实 checkpoint 的共享评分结构

原 input_contract.py 固定 scorer.3 权重为 (1,768)、标量偏置；训练与保护特征分别为 (32,7,768)、(16,7,768)。七个选择是七个位置的不同特征，共用一个评分向量。展开后的源 H 为 (768,224)，K 为 (768,112)。

该合同 SHA256 为 2b36d00d6cf59d3d56dbeabb232a1df33460dce3e1bde06b6a4a6b949e6ea1fe；实际读取程序 check_real_source_dual.py 为 f5fd2c74ef0741872d254ede415a88e3a4d9f46417731c92a1d9a4e438fa4f43，均保存在 real_checkpoint_edit_v2/real_source_zero_bound_v1。原两父实际运行已验证来源，本次仅复核现有代码。

令 h_{i,c} 为样本 i、选择 c 的固定特征。只编辑共享向量 δ 时，理想实数后缀分数为 s_{i,c}=(w0+δ)^T h_{i,c}+b，公共偏置在分数差中消失。目标 y_i 的条件精确变为

a_{i,c}^Tδ >= g_{i,c}，
a_{i,c}=h_{i,y_i}−h_{i,c}，
g_{i,c}=m_i−a_{i,c}^T w0，c≠y_i。

32 个七选一目标最多有 192 条 margin 约束，不是 224 个任意独立 logit 位移。原保护全部 16×7 个评分仍是 K^Tδ=0；只保护类别差属于另一目标，不能替换。

精确检查应先将原 F32/F64 值解释成二进制有理数，再形成差和乘积。先在 F64 中相减得到另一个舍入后的 A。以原 native logits 为基点时，还需计入其与理想后缀的误差。原二次源问题的冻结 r 也不能被此新 margin 推导重写。

## 3. 原共享结构的联合对偶

以下为经典凸二次规划在该结构下的推导，尚未执行新的求解器。将 a^T 堆为 A，取物理费用 M≻0，考虑

min_δ 1/2 δ^T M δ，Aδ>=g，K^Tδ=0。

令 N 为 ker(K^T) 的任意满列秩基，δ=Nu，Q=N^T M N≻0。保护补空间零维时仅需检查 δ=0；否则对偶为

max_{α>=0} g^Tα−1/2 α^T Cα，
C=A N Q^(−1) N^T A^T，

且消去 u 的驻点重构为 δ(α)=N Q^(−1) N^T A^Tα。

证明：L(u,α)=1/2 u^TQu+α^T(g−ANu)，完成平方即可得到对 u 的下确界。因此任意非负 α 都提供原可行问题的费用下界。将重构识别为原最优解，还须检查原约束、对偶非负与互补条件。严格可行时满足 Slater 条件，强对偶成立。

共享头的 C 一般仅半正定；不同 query/competitor 特征差可以相关。标准多输出行 solver 的满行秩类别差论证不能直接移到 A。数值 rank 阈值也不能代替精确可行性判断。

本任务缩减 δ=B u 的物理 Frobenius 费用为 Q=B^T B。浮点近似正交不允许把 Q 改成 I。若 B 不是 K^T 的精确零空间基，仍须保留 K^T B u 的原源检查或额外约束。四批物理先验组成的全部交叉项正对应这个 Q。

## 4. 不能替换成独立输出行的精确反例

取 d=1、两个选择、h_1=h_2=1，目标为选择 1、margin=1。共享向量对两者总给出相同分数，约束是 0*δ>=1，不可行。

若改为两行独立读出、共同 hidden=1、父权重为零，ΔW=(1/2,−1/2)^T 就达到 margin=1，费用为 1/4。这一成功来自改变参数共享结构。反例不声称实际 checkpoint 特征相同；它证明两个接口缺少结构等价，不能以错误接口的解替代原模型解。

七个 marker 的选择正确，也不等于 autoregressive 完整 completion。仓库 completion 证明需要所有目标前缀的真实 hidden、固定 tokenizer/backbone/cache、untied 权重，并包含 EOS 和消费者规则。现有七选一面板没有提供这套生成证据。

## 5. Cell 与 HIA 的最新接线范围

已读取 shared_terminal_parameter_plasticity.rs、plasticity_learning_producer.rs 完整源码及五份相关说明。显式参数资源通过 AgentdState → LearningPlasticityProducer → SharedTerminalRuntimeOwner，在原 ledger 锁、acknowledged witness、当前 artifact owner 和独立 resolver 下提交提案；共享路线 topology 仍返回 Unavailable。

新 process bootstrap 绑定同一已打开的 Memory Arc，但其共同 profile 当前提供 terminal capture/data owner，尚未挂接独立 parameter-plasticity resources。model digest 不等于真实参数加载或采纳。original Decision codec 保留原 Generator intent、精确 Q32 probability 和完整 evidence bytes，实际授权由原 owner 核验。

后续仍需实际 Model/Parameters 字节、成功的原生提案、外部评价、采纳、下一次消费与真实收益。Synthetic qualification 证明相应接线，不自动证明持续 RSI。

Hepta 新 main 比本轮冻结工具链 4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05 多一个提交，比较涉及 17 件 primitive-program structure 诊断、消费者和资格相关文件。这里只完整读取协议说明，未审完 17 件实现或执行新 native qualifier。该结构阶段不负责数学 Gram 或模型编辑。已有 Gram 结果继续绑定原编译器与 SO，新内核另行绑定实际工具链。

## 6. 本次结论

共享评分头 hard-margin 的原变量、保护条件、物理费用和联合对偶已明确；新增主分支 solver 与真实模型的接口差异有精确反例。原小预算不可达性、两父原二次零点界继续按原合同成立，本推导没有改变预算或目标。消费者净收益、未知来源对齐与多运营商端到端效率仍需对应实际结果。

本文没有重跑旧测试，也没有将旧文档中的测试数记为新实验。

## 固定源码

- [参数场目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0ff442e77804835195797c10fdc65985b02b1acc/tools/parameter_field)
- [共享参数实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ff442e77804835195797c10fdc65985b02b1acc/codex-rs/hepta-agentd/src/shared_terminal_parameter_plasticity.rs)
- [process bootstrap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ff442e77804835195797c10fdc65985b02b1acc/research/hcsn_live_ledger_20261231/SHARED_PROCESS_BOOTSTRAP.md)
- [HIA structure 协议](https://github.com/TrillionniumFoundation/Hepta/blob/7fb3fdd15bf2be1ec02fd1c1851a3bbfeb505894/docs/HIA_CORE_ADMISSION_RESULT_PROGRAM_STRUCTURE_V1.md)
