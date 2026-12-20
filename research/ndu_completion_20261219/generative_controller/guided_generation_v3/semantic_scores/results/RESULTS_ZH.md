# V3 固定有限 guide × 冻结 Qwen：三臂独立评分

同次运行 sealed_test 的 NDU−NLL：平均缺字正确率差 **+0.0197172619**；经验 CE（rho=2、fee=0）差 **+0.0170580584**。全部负向或零结果保留。

原 actor 指标及三臂在云执行前冻结；本评分实现和细化敏感性表在 actor 已 dispatch 后、评分者读取新输出之前冻结。旧目标和 v2 结果先前已被读取，因此不是新盲测，也不把新增敏感性表称为完整预注册。

| Arm | Split | Outputs | Valid | Exact captions | Missing accuracy | Byte edit quality |
|---|---|---:|---:|---:|---:|---:|
| initial | calibration | 32 | 32 | 0 | 0.1291251538 | 0.6264071242 |
| initial | sealed_test | 32 | 32 | 0 | 0.1613920189 | 0.6479072635 |
| initial | train | 32 | 32 | 0 | 0.0676983173 | 0.6116821094 |
| conditional_nll | calibration | 32 | 32 | 0 | 0.1367702431 | 0.6291573103 |
| conditional_nll | sealed_test | 32 | 32 | 0 | 0.1834981909 | 0.6579802188 |
| conditional_nll | train | 32 | 32 | 0 | 0.0946514423 | 0.6241590075 |
| ndu | calibration | 32 | 32 | 0 | 0.1793669693 | 0.6464409732 |
| ndu | sealed_test | 32 | 32 | 0 | 0.2032154528 | 0.6650320280 |
| ndu | train | 32 | 32 | 0 | 0.1005709135 | 0.6273086356 |
| v2_mask_only | calibration | 32 | 32 | 0 | 0.0556233952 | 0.5955815719 |
| v2_mask_only | sealed_test | 32 | 32 | 0 | 0.0577049380 | 0.6040596076 |
| v2_mask_only | train | 32 | 32 | 0 | 0.0542868590 | 0.6069017161 |

## 三臂一致性与配对

96 个上下文中，三臂 raw_text 完全相同 36 个；三臂 token IDs 完全相同 35 个；质量向量完全相同 58 个。
同次运行的每个 context 使用相同输入、prompt 和 seed，按 initial/NLL/NDU 固定顺序执行。所有三种 arm 配对、逐例差、每参与者 win/tie/loss 与 CE 差完整保存。固定顺序的 wall 差不能解释为随机化的算法速度优势。v2 的三组比较都标为跨运行描述，不能混入 v3 同运行配对。

## 成本分层

| Arm | Input tokens | Output tokens | Prep wall | Lookahead subset | Generation wall | Processor subset |
|---|---:|---:|---:|---:|---:|---:|
| initial | 6693 | 960 | 50.624768 | 0.839973 | 47.680674 | 3.263061 |
| conditional_nll | 6693 | 930 | 49.860118 | 0.873498 | 41.280020 | 3.233637 |
| ndu | 6693 | 914 | 50.649709 | 0.823132 | 40.280696 | 3.091174 |
| v2_mask_only | 6693 | 1058 | 48.853894 | 0.000000 | 52.159942 | 0.000000 |

Lookahead 已包含在 preparation 内；processor 已包含在 generation 内；CUDA event span 与 generation wall 重叠，不能相加。每臂的全部 input tokens 按每次真实调用计数。guide 下载和模型加载是共享设置，单列在 SUMMARY.json，不重复分摊成三次执行。RUN_MANIFEST 的 actor wall 在最后 archive 刷新前截取，最终刷新若未包含在该原件内明确留作未覆盖项。未记录的 process CPU 不填零。
效用敏感性表分别使用 output-only 和 input+output 两种 token 费用基准，fee=0、1/256、1/64，rho=1、2，Q 分别为缺字正确率与编辑质量。全部经验 CE 用 80 位 decimal 复核。tokenfee 是声明的效用惩罚；实际准备、引导和生成 wall 另外报告，没有把秒和 token 费用混成一种成本或美元价格。

## 验证与结论边界

全部 retained 原件、bundle、10个原始 artifact、guide checkpoint 身份、input/prompt/seed、rawSHA/token/EOS、guidance step continuity、采样配置和成本子集通过 admission 后才读取评分目标。逐例缺字和编辑距离经第二实现核验。原始输出、guide 和 Qwen 均未修改；评分不调用模型。
有限 guide 只近似剩余合法事件概率；实际 Qwen 还使用温度及 top-k/top-p。结果不是精确 Qwen Doob 条件律，不是新的神经 NDU 训练，也不是多模态 portfolio 最优解。所有观察限于复用开发 cohort、一次既有 guide 初始化和每臂每输入一次抽样，没有总体显著性推断。
