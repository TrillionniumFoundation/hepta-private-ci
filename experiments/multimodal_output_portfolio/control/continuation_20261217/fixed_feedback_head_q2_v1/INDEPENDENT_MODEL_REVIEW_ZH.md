# Q2 固定 152 视图：独立数学与模型静态复核
状态：本范围未发现数值算法或最终接受接线阻断；有一项失败前缀计数语义收口，见第 8 段。ROOT 已报告单次启动，本记录随后封版，不冒称本完整复核先于派发。
范围：未运行候选、模型、codec、solver、AST、H 或 Git ref；未观察本次实际结果。
1. 最终包 a2f1e376b55cd88aa0a1b7d2e1423cfcbd10a59c；全文模型 5619316db09fa2d7ae4e907d5b47ad8d66a55568（696 行，37,754 B，SHA256 176ce6c07590594e2807421046af5da29f8467efcb1f5cd45fab57af1eb58ce1）；全文合同 27b23b6af32eb01511b17cb3887f759e263ef69c（40 行）及预算 7ff7505a0073fc57144875a3d936a3dd371fb178。
   精确 26 处文本 delta 23f2f008aa285c8e76d89875e0755a919f0ee3c7 正向重建最终 M、逆向恢复 Q1 原 M281650ab9c84f747bf87d44b771c5837e12ae51b，完整字节/Git/SHA 均相同。原 NeuralMedia、F32 字节转换、完整 checkpoint loader、整数 F32 单位、NNQP2 函数正文保持。
   本轮另读 W95345bc8eb7165ce2e390977aa8d938e9b7da862 的 seed_invariants、完整 run 调用与接受段、距离接口；W/P 全部 I/O、物化与生命周期独审由 repo 负责，本记录不代替它。

## 数学、实际算子与可达范围
2. 八个固定 train context 每个 3 个 root 视图加 8 个 h1 的两种创新，共 152 个未合并视图。h 从原节点 16 个 F32 词恢复，范围与往返相等均核；sigma 只用于一次 private=tanh(h+sigma*delta)，实际 head 接收 public h 而非再套 private。
   原 first text 两分支对应 payload 4、13；节点 j+1 的最后 text 对应 5+9j、6+9j；与原 H2 构造匹配。目标/节点编号不会进入 actor。before 的全部 head SHA、完整输出字节与原 bundle 相等，24 个根输出已等于目标，防止用猜测反馈代替实际被拒绝 seed。
3. 每 slot 的实数约束为 A x >= b，x 是相对 seed 的 head 编辑，A 的两行是 +z/-z。共享 lambda>=0 与 box residual v 保持 x+v=A^T lambda；实现的 work 是 S+x，故重构核 work-center+residual-rebuilt 对应同一式。
   互反 target/rival 对的 Gram 为 2||z||²、-2 z·z'、2||z'||²；rhs=当前 deficit+G lambda_old 即 b-A x0。NNQP2 的内点、两边、原点和旧点候选及退化单坐标回退方向正确。活跃非 pair lambda 使用 abs(deficit)，允许向下校正，未锁死旧乘子。
   每波每 slot 至多一个 group，配对及两条 box 行都局限该 slot；不同 slot 没有状态写冲突。跨波共享 lambda 和 residual 保留，原 per-slot 视图顺序未改变。有限 F64 更新、score tie、近奇异回退或 stationary 名称不证明 KKT、可行性或最小范数；失败亦不证明约束不可行。
4. 重构重新累加全部留存乘子，检查有限性/非负/支持数/漂移，再以 clip(S+A^T lambda) 产生候选。该 point dual 仅浮点诊断，dual_lower_bound_certified=false；没有用它替代最终门。
   123 个目标字节/EOS 槽乘 19 得 2,337 组；19*(8*178+115*179)=418,171 合法比较。25*257*17=109,225 可编辑词。152 个范数和两两 Gram 合计 11,628 setup 点积；64 扫上界与预算逐项同。所有数字是固定形状算术，非本次实际耗用。
5. 最终 actual gap 由完整 F32 输出词按 2^-149 整数精确比较，门为 2^141 单位，即 gamma=1/256；生成约束目标是 1/128。两者不可混称。actual target-free UTF8 bytes 必须逐字等于目标；全部 39 尾槽及非 head0 参数不变，115 policy 词不变。
   R8 是相对被拒绝 seed95899 的单一合并实际 F32 范数：sum(delta_units²)<=64*2^298；不等于相对已接受 ef11 的总距离。W 独立比较完整 checkpoint 距离并另报 ef11 距离，不擅自授予后者 R8。
   条件均匀 logit 误差稿 1a2181a74baf747a098c07471e5abf185e119e66 与必要 R8 稿 5706ecbb81a5efed9fa5b144214befdde1b51cdc 不能替代后端核实。当前 actual_uniform_kernel_error_bound=None 正确；本 peer 不认证 Torch RNE/归约/DAZ/FTZ，亦不报告 152 约束实际可行。

## 接受、资源与失败边界
6. 原 152 不变性命题 afadb78fc899abce3fd1867c0f4f06d506db6adc 在此通过实际守卫接线：根三份 text 字节不变，第一步反馈不变；H2 最后 text 无后续状态。W 仍 fresh-build 八棵 train 树，核 72 个完整节点、每树 73 个 leaf counts、456 个非文本原字、24 个根字节及 152 个 after head/bytes。
   本地 candidate_admissible 不是接受事实。最终 commit 同时要求 fresh 不变性、实际 margin/target/R8/root 门，以及相对 ef11 的原 strict CE 和四个 fixed-mu strict B；被拒 seed 从未成为基线。后验 eval 仅在唯一决定后运行；失败保留 ef11，不重试、不加候选。
7. 32 CPU 秒/60 墙钟秒是明确新 repair 上限，从 view setup/before 到 solver/整数半径/after 共用一个 clock；外 600 秒/1 GiB 仍由另行 W/P 合同执行。setup、native 调用和出版为协作检查，不声称精确抢占或完成保证。
   candidate_exists 在内存 trial 成立后置 true，after 超时可无 proposed checkpoint；W finally 尝试出版 proposal，完整 checkpoint 仅在 repair 返回后写入。硬退出或保存失败可以只留部分原件。成功 148 文件、79,255,908 B cap 是完整形状界，非已实现输出或 RSS/时间保证。
8. 非阻断计量收口：head_calls 在 model.head 前递增；byte_decodes 在 codec.decode 前递增，失败前缀应解释为进入调用次数，不能一概当作成功返回次数。M 的 counter_scope 字面 completed operations 过宽；作者已接受独立说明，冻结源和历史不改。
   complete_logit_files/private_feature_files 在 save 与独立 readback 返回后累计；成功路径完整 152/152 和 8+8 logit 文件门不受影响。未知 native 已做工作不能倒填零；本记录不据该计数估算实际费用。

## 独立核查记录
9. 97 条纯文本/身份/固定整数记录：96 条通过；1 条 reader 范围假阴性保留并由正确 loader 结束边界复核关闭。原错误用 TEXT_MARGIN 作为结束标记，误纳旧 soft 函数；非候选差异。没有未关闭检查项。
   检查不是模型、Python 语法、Torch、训练或数值实验执行。判断依赖固定源码、已审理论与所列实际守卫，不宣称共享 NN 全局最优、Q2 已接受或源码已编译。
