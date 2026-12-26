# 将 Merton 局部配置与存量 Rust 选择器逐例对照

在 [d8dd6114 的原选择器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d8dd6114516b19fc588d619c052622e6a004b8d7/codex-rs/hepta-ndu/src/output_portfolio.rs#L11-L239) 上，候选先按调整得分排序，再计算各自允许的一维增量。已经分配的份额不会被重新调整。原实现明确说明它是建议性规则。同一解只接受一个协议与组合域，并非可直接混合图像、文字和声音的接口。下面的实验测量分配误差，保留原验证器与全部原始约束。该源文件属于研究分支，主线 5bb826a4 未包含这个路径。

## 一个精确可检验的特例

取两个同域文字 logit 方向与显式 NoChange，初始收益参数 $u,v\in[0,1]$，两方向的协方差为 $I/2$，NoChange 协方差为零。风险厌恶为一，外生风险上限一，成本、切换费、语义损失为零，允许三个非零分量。令 $x,y$ 分别为两个方向分配，剩余给 NoChange。局部目标为

$$
\max_{x,y\ge0,\ x+y\le1} ux+vy-(x^2+y^2)/2.
$$

这是[连续控制](../PORTFOLIO_ZH.md)中局部二次目标的一个归一化例子，不代表生成过程全局目标。配方后即投影到三角形。若 $u+v\le1$，两者都输出 $(u,v)$。若 $u+v>1$，令 $d=u+v-1$，最优解为 $(u-d/2,v-d/2)$，两项非负。设 $u\ge v$，原实现先取 $u$，再取 $1-u$，与最优解的目标差为 $d^2/4$。互换两项同理。特别地，$u=1,v=3/4$ 时原选择 $(1,0)$ 的目标为 $1/2$，新解 $(5/8,3/8)$ 的目标为 $41/64$，改善 $9/64$。单候选前沿也无法据此确定混合最优。

## 定点证明及实测

取 $Q=2^{32}$，用 $U,V,X,Y$ 表示未缩放的整数值，$D=\max(0,U+V-Q)$。最大化原二次式等价于最小化 $(X-U)^2+(Y-V)^2$。约束使两项缩减量总和至少为 $D$，非超额时目标下界为零，超额时由平方和下界与整数性得到 $\lceil D^2/2\rceil$。[HIA 核](project.hia)在超额时取 $X=\lfloor(Q+U-V)/2\rfloor$，其余取 $X=U$。宿主取 $Y=\min(V,Q-X)$。两个方向的缩减相差至多一，恰好达到下界。越域输入在运算前用安全值替换并最终拒绝。该证明针对原二次式在 Q32 格上的精确值，不保证任意逐步舍入目标的解都相同。

- [Rust 复跑](benchmark.rs)覆盖 $u,v\in\{0,1/32,\ldots,1\}$ 的 1,089 组，每组调用原选择器与原回执验证器。逐行检查返回的总效用、协方差风险和权重。这个网格上乘积与最终权重均精确可表示。
- [HIA 检查](project.py)确认 528 组严格改善，561 组持平。最大差 1/4，网格等权平均差 17/768。另测 169 个边界组合，其中 48 个越域组合被拒绝。65,536 个随机 Q32 输入均通过平方距离下界，内含 16,395 个奇数超额。随机组未复跑原选择器，未作速度比较。
- [汇总](project_v1.json)绑定网格、HIA 源和二进制摘要。没有替换生产代码。一般协方差、切换费用、整项动作或跨时间可见性均需另外求解。可用[已有四向配置器](../allocation.py)处理它明确支持的子类，不能把两个方向的公式套到任意输出张量。

## 复算

准备包含固定提交的树库 TREE 和其中 hepta-types/src 及 hepta-ndu/src 四个选定文件的对象库 REPO，两者可为同一完整仓库。使用[上一节构建环境](../content/shared/SESSION_ZH.md)生成的 SHA2 依赖，HIA 指向同版编译器。临时编译目录必须是新目录。测试程序只拷贝经固定对象核对的类型库和四个 Rust 模块，不修改源文件。

```sh
export PYTHONPATH="$HIA:$PYTHONPATH"
python3 replay.py "$TREE" "$REPO" "$PRIVATE/session-clean/build/target/release/deps" "$PRIVATE/replay-two"
python3 project.py "$PRIVATE/replay-two/grid.tsv" "$PRIVATE/two.so" "$PRIVATE/projection.json"
```
