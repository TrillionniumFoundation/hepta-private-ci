# B2 action CE 有限时域扩展：源码与证明交接

本片已把现有五动作、ETA=4、冻结 soft policy 与真实费用位置接入条件误差界。8 个相关源文件全文读、2 个阶段入口只读调用片段；10 个源均逐字匹配外层 d7047eba… 与 B2 128951c0… 的对应 manifest 条目。SOURCE_PINS.json 给出完整 SHA 与函数行。

主要结论：

- 固定 policy 的 action CE 单调、平移等变、1-Lipschitz；同表向下扰动的 log moment 同时给双侧误差包围。
- 完整 simplex 最优等于动作 max，但实际 softmax policy 需另付 gamma=max Qhat−CE_pi(Qhat)。理想实数 softmax(4 Qhat) 的 gamma≤log(k)/4；该恒等不冒充保存 F64 log 词的逐字性质。
- 逐点传播用 E_star、E_policy 两个 envelope；直接 regret 消去当前 scalar residual r0，未来 residual 保留。
- 真公共 fee 相同才可在两策略直接比较中取消；后置费局部误差系数仍是1。与免 critic 的静态比较不能取消 critic。
- Stop 单支持使 policy 侧未来传播为0；若最优 comparator 仍允许 continuation，最优侧未来误差保留。allowed 也只有 Stop，或时域 N=0，则两参考问题真实 regret=0。
- 原 _ce 没有再归一化 log mass，须保留 raw mass 偏移与数值误差；不能从 raw 值推未经桥接的规范化最优性。

THEORY_ZH.md 包含证明、费用映射、完整条件和强静态/Direct边界。
INTERFACE_DESIGN_ZH.md 列原推断、真实值与数学前提的分层输入合同。
source/action_ce_error_bounds.py 是 Fraction-only 保守接口源码，已经 AST 语法检查但未导入、未调用、未做功能资格。它不计算 exp/log，不从训练推断 uniform error，也不自动验证传入的 gamma 上界。

没有新科学、模型、native、codec、目标、远端 START 或 Git 操作。原 B2/N7 与旧九案源和原件均未修改。旧九案只读验收另见 repo_audit_finite_horizon_nine_actual_v1，不把其 PASS 说成本新增 CE 桥已做数值资格。

ndu_theory 对所发的核心固定-policy公式做过有限手核，意见原文另存；其手核不等于本整包源码/证明全文 peer。
