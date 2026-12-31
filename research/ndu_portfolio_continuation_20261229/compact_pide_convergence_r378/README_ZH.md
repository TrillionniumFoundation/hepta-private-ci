# R377 紧致周期非局部 NDU：比较／收敛后继

本包闭合一个严格限定的理论特例：有限 prefix／整数预算 modes、周期紧致 latent、有限且可为零的 jump intensities、固定紧动作和 strict proper 系统。包含完整非局部比较、具体正插值 h 族的存在／统一收敛，以及求解误差／residual／动作覆盖的可核界。

阅读顺序：

1. COMPACT_PIDE_COMPARISON_ZH.md：模型、J 定量界、闭 jet 和完整比较、条件缺失的反例。
2. POSITIVE_SCHEME_CONVERGENCE_ZH.md：真实 h 族、正插值、完整远端值的半松弛极限、误差和策略损失。
3. IMPLEMENTATION_CONTRACT_ZH.md：真实接口、前件材料、encoder 初值范围及未闭合边界。
4. SOURCE_MAP_ZH.md 和 PEER_NARROW_REVIEW_ZH.md：精确来源与独立意见的窄范围。

SOURCE_ONLY；本包新科学执行0。没有改 R377 的17件冻结科学源，也没有重新运行原 risk／H／模型或 provider。本稿中的数学收敛不等于旧固定 delta=1、horizon2 模型的连续极限；真实首达边界和 learned encoder 充分性仍需独立证明。

所有文件采用不可变 Git blob 并完整读回；完整身份见 SOURCE_FREEZE.json 和最终完整包，不修改普通 refs。这里没有总体全仓审计覆盖率或新实验 PASS 主张。
