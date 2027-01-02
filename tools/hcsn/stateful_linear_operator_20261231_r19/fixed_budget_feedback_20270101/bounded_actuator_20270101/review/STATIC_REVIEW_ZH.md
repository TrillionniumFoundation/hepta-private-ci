# 有界动作 HCSN 候选：独立静态审阅

## 身份与结论

原源 Git blob：80af4f8e0474dd64c90700b1faa81def73470a4a，14,774 B；原读取 SHA256 为 72cc3efef17b29c37678ce96894cc145b819b13afc357379f27328105a95babe。

新候选 Git blob：e7c438f5548ca4407d8e0bee2e26e9526563b1e3，15,597 B。两版本全文读取；删除新增 helper、策略枚举/分支与末次验收四处后，其余源码与原源逐字符相等。

**末次预算验收修复在静态控制流上成立；新候选尚未运行，不能标作数值资格通过。** 本审阅零 Python 导入、零 HJB/forward 求解、零拟合、零云科学。

## 预算边界

| 情形 | 新控制流 |
|---|---|
| max_solves=2，base 不可行，第二解取得满足 tolerance 的可行 bracket | 二分循环不进入，尾部新检查返回 binding=true；history 长度仍为 2 |
| 最后允许的一次二分恰好达标 | best 更新后由尾部检查接纳，无额外 solve |
| 最后可行解仍不达标 | 仍报告预算耗尽 |
| 一直未取得可行 bracket | 原 while-else 报错，不读取未定义 best |
| base 已满足目标 | 原 binding=false 立即返回保持不变 |

这几条是静态路径判定，后续冻结 runner 仍须保留实际执行回执。

## 算子与新策略

时间到期量从终端零值向前推进；forward 对保存的策略倒序应用矩阵转置。upwind 在 u=beta 分段，分别使用对应后向/前向坡度并比较两个受约束二次最小值。价值、风险、能量与保存策略继续使用同一组实际求解 action/rates；不能只换成 improved 而不重新评价。

转置带状矩阵、dt*rate*new_mass 的边界流量和 new_mass 下的能量，与隐式 backward resolvent 一致。maximum 比较臂的远边界能量 r(U)*n*dt 在两个方向同样处理。

新增 clipped_limit 为 clip(-2D*F_x/(1-F),-U,U)，是裁剪自由反馈随惩罚趋于无穷的点态极限。finite dual 的 solve 只是在有限惩罚成本下评价这个固定策略；它不是全体受约束控制的最优策略或通用最小风险。survival 不可表示时明确拒绝；fit_budget 不接纳这个无 dual 依赖的极限族。

## 保留边界

有限吸收区间、upwind 网格和 FP64 的误差，不由 HJB 残差或 forward 一致性自动消除。同 dual 比较惩罚成本 C，同 epsilon 比较原 J 与风险，须分别保留拟合 dual、约束余量和全部求解成本。严格 FP64 风险下界筛选不证明理论等号情形不可行。refractory>=horizon 只给单事件范围；没有多 cell、多事件、owner 或 NDU 接入资格。

可另隔离连续模型的远边界误差：同 Brownian 比较给出 p_far <= first_hit(T,L-x,U-beta,D)。对 k=hit_cost+dual>=0，将区间最优控制在首次触上界后延拓为 u=0，可得 0<=V_infinity_delta-V_L_delta<=k*p_far；截停去除非负成本，延拓不增能量且只在上界命中路径最多增 k。该界不包含网格/FP64 误差，也不自动适用于在 L 外继续原 clipped-free 的成本。
