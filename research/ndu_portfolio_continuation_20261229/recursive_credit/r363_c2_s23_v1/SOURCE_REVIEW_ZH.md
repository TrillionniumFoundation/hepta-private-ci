# 源码审阅说明

QUALIFY_C2_S23.py 是 SOURCE_ONLY。没有导入或执行其中任何候选函数。

## 已审阅的数学/实现接合

- 实际 theta 同时进入 E=x+2theta、F_minus=z-1/4、F_plus=2z+theta+1/4 和 g1=-1/2+y/4+theta/8。真目标比较还逐点检查展开后的 mu、variance 恒等式，以防更新只改变一个子路径。
- root STOP 值固定 -1，唯一 continue action cost=0；terminal 是 boundary，无额外行动。区域证书给出完整 continue-STOP gap 下界，而非只检查更新两端。
- basepoint Etheta 与 true whole-segment LJ 分别建立。proposal 不调用 true_objective、value_backup、square_root 或 inverse。
- B 不复用 A 的输入资格。两输入各自构造完整 frozen population backup、terminal value/K/G 误差、全部 coefficient perturbation、local residual、root K/G 界和 encoder 界，再按目标实际权重各 1/2 加权。
- B 的 local residual 使用完整区间 abs_upper，未丢 midpoint 数值误差；条件 law 为精确完整枚举，xi=0。
- 完整参数 backup 包含 g+Ftheta*k，空间 backup 包含 Fz*k；encoder 另外加 2*K，不漏项也不在已展开的参数 derivative 中重复计算 encoder。
- 两份 qualification 均在 main 中先完成。run_case 先形成 proposal，再进入 true-objective comparison。旧真实 oracle 不作为训练标签；整个程序没有训练函数。
- 真目标区间只有后验比较作用。A 的起点数值还必须与 R362 保存的原 oracle 区间完全吻合，确保它是同一目标。
- actual_update 先验证 theta_after-theta_before 等于实际请求步，再改 theta 和计数。第10个负对照在该检查处失败，不改变状态或计数。
- 所有 negative 在两次正例之后固定执行；缺 input、陈旧 theta、law/weights 变更和未知误差均显式拒绝。第13项只复用 risk 计算新 raw，不复用旧 inverse advantage 充当新 cost 解。
- main 末尾验证 critic 系数没有改变、全部预计计数吻合、源码字节未变。失败保留 prefix，finalization 单独记录，不覆盖失败。

## 数值核心和静态核验范围

8092 B 数值核心逐字来自已实际运行的 R362：
SHA256 cebc3750ce6cf89608b383ea7c29e265be85e61af1ca08bcb4efc1e60a9c727f。

CHECK_SOURCE_ONLY.py 实际完成30项 AST/文本/常数检查，包含原件和嵌入输入身份、候选调用分层、冻结范围、完整固定菜单、8次预算、14反例和5项有限有理常数恒等式。它不导入、不编译执行候选；ast.parse 只读取语法树。

静态通过没有证明这份新程序已经运行，也不能替代 Root 的完整代码审阅、正常实际资格和独立 saved-data 审计。B 的新误差球与两份 S23 真值比较当前均未产生实际输出。

## 精确限制

当前真实 encoder 是明确的有限 affine 映射，不是现实的多模态神经 encoder。B 是新的声明目标分布，原 critic 未据此重训；完整 residual 资格承担这一分布扩展的证明义务。区域二阶界不升级成区域全部 critic 误差界。每次更新后必须重新资格 basepoint，不能以本候选两场景分别成功推导任意长迭代收敛或全局参数最优。
