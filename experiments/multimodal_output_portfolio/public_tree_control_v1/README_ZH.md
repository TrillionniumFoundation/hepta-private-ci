# 公共生成树控制理论

当前证明正文为 `PUBLIC_TREE_OPTIMUM_v2_ZH.md`；未修改的 `PUBLIC_TREE_OPTIMUM_ZH.md` 是原稿，差异与逐条来源一并保留。

已独立复核的命题包括：固定公共确定生成图的 21 路径最优控制、真实节点递归与路径混合的 Jensen 关系、完整 law/clock 微分、末层细化的精确质量门槛、当前 bounded loss 的 3/8 Lipschitz 常数，以及控制差距和生成器有号差距的分解。

V2 补充了 tau>0、原神经算子近似切换的非连续边界、实数半群与 binary64 逐边计算的区别，以及 8 个 initial/final 双 split 快照的准确范围。

原 affine_coefficients 的切换问题已定位，后续连续性方案单列在 `AFFINE_COEFFICIENTS_CONTINUITY_PLAN_ZH.md`。其中 N=16 无分支多项式是待实现的新版本候选；本目录不改动已有冻结模型，不宣称它已通过数值资格。

所有文件均为解析推导、源码审阅或其来源记录。这里没有新增模型 forward/backward、H、编译或数值参考执行。保存数据 DP 的实际结果需要另行绑定到原 cohort 产物。
