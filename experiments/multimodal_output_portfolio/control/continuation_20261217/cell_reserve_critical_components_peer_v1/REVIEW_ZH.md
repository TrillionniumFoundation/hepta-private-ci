# 固定 cell 恢复组件：独立静态关键链审阅

## 结论

对作者组件 DEL `9efafb35cee220e4b464b02e60c4010a309b6e77` 中以下三份源码完成独立全文审阅，并逐路径对照原 joint 和 native adjoint：**当前三组件未发现需要修改的阻断错误。** 结论只支持冻结组件的本项接口和代数；不构成完整 child/coordinator 的执行准入，也没有执行任何模型、VJP、切线、Fraction 计算、LP、receiver、import、AST 或 H。

| 主审源码 | 固定 Git | 全文范围 |
|---|---|---|
| fixed_cell_quality.py | 0b31bf90c0f0883671fee530d47bacb8834d662a | 83 行 |
| raw_policy_tangent.py | 369de3b8f328ce83a677543d6e18f17fb299e022 | 204 行 |
| exact_cell_model.py | 9ff310b3cf0dd3a0c455da457033acccab3f5f73 | 366 行 |

原 `joint_ndu_bundle.py` 629c309072f0d4a79d86c4131af92b53462667b6 的 799 行和 `primal32_adjoint64.py` 6072b1074c5e68543b494dda9a62709d829f7ca4 的 335 行均全文对照。新 proxy 205 行、media calibration 70 行全文作为调用闭包；norm 仅复核本轮调用点和现有 LP 数据适配段，不把它计为本轮全源重审。

## 1. quality-only detach 的位置正确

joint 397–660 的真实 builder 先形成同一锚点的完整 76 个 head、8 次 advance、9 次 policy 和全部 canonical 复用。joint 417–420 的 rho 来自已接收 anchor 的 Hamilton mass，作为常数构造；它不是当前 attached policy tensor 的函数。joint 551–567 才由 live leaf qualities 与 live actor masses 形成六个标量。

新 wrapper 15–20 限定 purpose=quality、两种 reverse 计数均为 0，并核同 seed/reference。25–28 只 detach 73 叶 mass；34–43 使用原 live leaf qualities，保持同一个 ordered product/sum 的前向词，并用原 exact-quality float anchor 定值。连续质量直接保留旧 tensor 对象（33、50），没有重捕获 references 或额外 forward。

因此新 legacy 标量切掉的是概率支路。非文字 first head → smooth feedback → anchored feedback → flow → 后续 head 的媒体支路仍 attached。原 rho 已固定，所以这条媒体路径不通过 policy_w/b；65–83 对 native receipt 的 structurally_unused_zero 检查有原图依据，并非把一个已返回的非零梯度投影成零。相反，flow/head 梯度不能由该检查删掉。

旧 joint 的 global objective builder/edge weights/API 完整不改。已保存 forward 容器仍是同值；新 report 标记质量导数语义变化，不能把新 legacy 梯度当旧 legacy 路由 lift 梯度，也不能据此改写旧功能失败或旧 actual 质量。

## 2. raw-policy 切线与原 trace 一一对应

下表是具体源码接线核对，不以“完整反馈链”口号替代索引证据。

| 段 | 新 tangent | 原 joint/native 对应 |
|---|---|---|
| first head 索引 | FIRST=4+9n；n=2..7、mode=n//2 | joint 487–492 的全部八首 emission；六非 text 索引为 22/31/40/49/58/67 |
| private 输入 | linear[("head:"+str(index),"head"+str(mode))][0] | joint LinearCapture 299–305；native head 283–289 的原 F32 private |
| head slope | 1−raw²，raw 为 trace 中原 F32 词的精确 F64 值 | native _Tanh32 79–95 的 saved-output lift |
| feedback | audio 32767/32768；15 个完全相同切片 mean；第16项导数0 | native smooth_codec_feedback 165–175；anchored feedback backward 215–223 是恒等传递 |
| flow1 | x 长44；W1[:,21:37]×observation tangent | native advance 291–296 拼接 h16/action5/obs16/budget3/mask4 |
| flow2 | deltaW2×mid + W2×deltaMid + deltab2 | 原 F32 linear 输入与两级 tanh saved outputs |
| policy | x 长22；Wpolicy[:,:16]×state tangent | native policy 277–281 的 state16/budget2/mask4 |
| actor Jacobian | 十对中心化、raw sum S、保存 F64 slope | native _Policy32 backward 144–162 |

四保护块在每个基列进入 tangent 前被检查为零（115–120）。因此 h0 和首 head private 的方向确为零；省去的是已证明为零的这部分方向，不是省掉 flow1/flow2 的参数项。text 首反馈为零，但 text 分支之后的 flow 参数仍自由，新实现仍计算该 canonical state。

具体一阶式为：
`dy = (1−y²)(dW_head*x + db_head)`；
`dh1 = (1−mid²)(dW1*x + db1 + W1[:,21:37]*do)`；
`dh2 = (1−out²)(dW2*mid + db2 + W2*dh1)`；
`dz = dWp*x + dbp + Wp[:,:16]*dh2`。
没有漏掉自由参数项或反馈输入项。第二次 refine 的 head 之后没有第三个 policy，因此 K 不需要第二次 head 的切线；完整质量 VJP 仍保留那些 head。

canonical 不是按概率相近猜测。capture 读取原 trace 的映射；原 builder 493–539 把相同 public class 的后续使用都指向同一 state/actor tensor。tangent 按 representative 构造一次，再展开到物理节点。当前 proxy 44–49 还要求八个不同 root 和固定七个已接收 child classes，因此 `context:<n>/canonical:<r>` 不会把跨 context 相同公共 root 静默拆开。该前提必须留在最终 coordinator 准入。

原 raw J*=diag(w)−wwᵀ/S，native reverse 是 diag(a)J*，新 tangent 为 J*diag(a)；J* 对称，十对形式在实数层面互为转置。**不由此声称两个 F64 执行序列逐字相同或已经独立数值通过。** 新 collector 明确标记没有执行 native JwB 验证。F32 softmax 和 codec 机器映射的真导数也未被证明。

norm 293–400 的新调用点在实际 masked/headroom/ldexp 基列形成后、释放前调用 consume_basis；后续 Gram 用相同完整 normalization/shift 重建。K 针对的是这套新 represented basis，而非旧梯度或另行缩放的列。compose 的固定 48 项乘加及最终实际 F32 几何门仍须保留。

## 3. Hamilton 整数条件与 tie 方向正确

原 tree 的 46–62 在全五个 legal actions 上正规化 F32 raw 词，再分配五个基础 quota 和 N=11 个余量；余数相同时较小 index 胜。

新 policy_units 对 normal F32 用 `((1<<23)+mantissa) << (exponent−1)`，对 subnormal 用 mantissa，正是 U=2^149 w；0、负数、非有限和大于1拒绝。无需先转浮点概率。T 为正整数和。

固定 floor k、winner 集 W 后，新 guard_rows 的条件为：
- 11U_i−k_iT≥0；
- (k_i+1)T−11U_i≥1；
- winner i 对 loser j：11(U_i−U_j)−(k_i−k_j)T≥1 当 i>j，否则 ≥0。

上侧严格 floor 和较大 index winner 的严格余数关系，在整数格上变为 ≥1；较小 index winner 可在零差时胜。所有 winner/loser 跨集对都保留，不需要保持 winners 内部顺序。W 的原基数保留后，条件足以恢复原 floor、W 和 counts。counts_equal 与 exact_cell_pass 分开是正确的，因为同 counts 未必意味着同一 floor/winner 单元。

build_model 的 gap 使用原 raw w（没有假设 sum w=1）。每行 C=gK，rhs=threshold−old_gap，故传给 LP 的方向是 Cc≥rhs。严格行 threshold=old_gap/2；弱行 threshold=0。若 full step 成立，则任意 lambda∈[0,1] 的 affine gap 是旧/full gap 的凸组合，严格/弱符号均保留。verify_direction 对三个固定 lambda 逐项记录这一有限推论。

实数预测的半 gap 不是实际 F32 整数 ≥1。实际三个端点另从原 raw F32 词做全部 216 node certificate，保持正性与全五动作；没有把预期 cell 成立或 policy 权重冻结当实际配额固定。cell flag 也没有重定义原科学可行性。

## 4. 半步 LP、signed slack 与历史 reserve

build_model 保留全部 96 个原 law/context/modality 顺序，signed_b 不取正部；text 必须 b=0 且该行 A=0，不能仅凭保护声明跳过原 equality。非 text C/fine 使用旧点观察的 E；legacy/context2 只用三条新 fixed-media slope 对旧 D 的值和旧 M0；其余21 legacy 非text行显式 unestimated/zero heuristic，未声称误差为零。

主代理为 `(A/2)c+t >= b+E`，原上界 `t0=max(0,max(b+E))`；c=0,t=t0 是表示问题的可行参照。required_t、unbuffered half t 及三点原 signed margin 分开记录。最多 195+1152 行和 97 个 split 变量的计数与公式一致。

THEORY 的弱 dual
`w·(b+E)+z·d−||(A/2)^T w+C^T z||inf`
在 w,z≥0、sum(w)≤1 时确为该 elastic model 的下界；不需要 sum(z)≤1。它不证明原非线性96门可行。

已正常读取固定 59c11984… 的 96 buffer identity/order/字段，及固定 0ca3c399… 的九个 context2/legacy/nontext/lambda M0 槽，接口字段与 source 一致。这里只做 JSON 身份/字段校对，没有再次算残差、质量或 dot。media helper 的新梯度 ordinal 13/15/17 与 context2 六行顺序一致，消费的是未掩掉的完整新原生梯度与完整旧 D；它属于未来新增数值工作，不能称 metadata。

## 5. 后继必须落实的具体接口边界

这些不是当前三组件错误，而是完整 child/coordinator 尚未交付的准入项目：

1. 现有 norm.make_fresh_lp_input 的 `solver_zero_replacement` 按旧 unbuffered/full-A 规则计算。新 child 必须从 exact_cell_model 的 half_coefficients、b+E 和完整 guards 编译，不能沿用旧 flag 删除新行。保留全部96行可直接避开此问题。
2. 把 scientific_quality_rows 的原 signed pair 和新 unique A 正确映射到 `signed_b`/`A_f64_words`；不要用 upward float 或正部替换 exact b，不把 C 梯度称 fine64 真导数。
3. 对零 old_gap 的弱行，任意 cleanup 后负增量必须如实失败，不能通过任意正的径向缩小声称修复；完整系数、L1 和全部原单位 guard 必须重验。
4. 完整绑定 source/data/anchor/RoundContext/旧 D；组件的字符串 identity 检查不代替完整原件 bytes/SHA 准入。新原始 K/A、缩放及有理行需保存。
5. 继续完整三 lambda、原96κ、四保护块、原 theta0 总半径、H/S/filter、公共分区与24棵 cold；一个共同 lambda 可行即可，不变为三点同时可行。经验 E 和手工 K 不提供 future uniform bound。
6. 约4.2亿 affine 项、三个旧D dot 与 parent/child累计CPU、文件帽等仍需真实预算接线；本次源码审阅不证明原预算一定完成。

没有提出修改这些冻结三组件的补丁。作者可把本结论作为窄静态 peer，不能列为完整新科学合同通过。
