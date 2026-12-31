## 审计期间追加的 main 增量：8f002e40

本轮开始后的 main 又前进 82 个提交。最新固定增量截止 `8f002e40209b849d55f56a33a35f3e006a63bf70`，root tree 为 `ae046234e2d10aff4a9f1a4c23c769aff8696939`。完整清单为 38,563 个文件、912,828,170 字节；相对 6cfe 新增 524 个文件，修改 15 个既有文件，没有删除。根节点加上 78 个新增完整 tree 查询，与已有完整树的不可变子树身份共同恢复全部路径。清单压缩原件另存，不以 GitHub compare 的前 300 项代替全量覆盖。

以下是本轮读取并核对固定 Git blob 的上游成果，不计为本轮重新运行的实验。

| 方向 | 已取得的结果 | 仍保留的边界 |
| --- | --- | --- |
| CTMC 状态生成元 R5 | 原定 12 案例、36 检查点全部通过；15 个顶层检查通过。细网格对原参考的误差上界最大约 0.00143437；所有 36 点的 CTMC 上界严格低于对应旧 R4 下界 | 原 R4 的 15 个失败保留。R4 还计算新参考，R5 复用参考，不能用总耗时相除宣称加速。全空间/全时间扩散误差仍单列 |
| R9 两 Cell 静态构造 | 实际 F64/F32 字段均通过原门；q 约 0.162918；固定点分量误差上界约 1.06e−12 / 1.26e−6 | 保存字段的条件构造，没有运行新的耦合网络或异步消息面板 |
| R10 活动时钟编辑 | 实际存储 c 保持，分别计算时钟 s，使物理 rate 接近 2/5；F64/F32 原误差门通过 | 不应期 h 没有随 s 缩放；不是直接把旧 rate 除以 s。无新 ODE 或网络执行 |
| R9/R10 独立复核 | 282 项整数/Fraction、字节与回执检查通过；保留第一版哈希转录失败 | 复核原保存数据，不是重新证明原 ODE 或解析 Lipschitz 条件 |
| R11 双观测识别 | 固定金融场的 12 项检查通过；m=1.8、v≈5.60262，J=m v_c−2v m_c≈24.13842>0，Jacobian determinant≈1.00893 | 一个 rate 不能区分漂移和活动时钟；增添长期 Fano 后得到局部双参数可识别性，不等于所有参数或有限窗口观测可识别 |
| R11 有限逆域 | 独立保存算术七项门通过，正漂移半径约 3.33e−6；有精确可读入的目标域 | 后续固定半径 1/5000 只完成静审，尚不计实际资格；实际准入使用精确 Fraction 端点 |
| R12 rate/Fano 联合编辑 | 固定目标、最多 18+2 次 solve、F64/F32 实际存储复算和 owned-process 包装合同已冻结 | 当前固定树无科学结果，新科学记录为 0；预算上限不是已做的次数 |
| HIA 64-hypothesis numeric bank | 完整 896 个 F32 数值进入实际 x86_64 HIA kernel，81 次 owned native 调用，独立 Fraction 整数差异 0；最大 F64 分量差约 1.58e−6，过预定门 | Python 为宿主，数值更新无 Python fallback；整流程 49.56 秒含两次 build，不能作为 kernel 速度。零 redraw 下被 Q30 舍为零的正 prior 不会恢复，不保证全时域误差 |
| typed Cell 历史 eligibility resolver | 9 个源文件（含测试）已进入 main；原历史动作、权重、generation、NDU action subject 经既有 governed resolver 重新核对 | 113 个 Neuron scoped 检查与 reduced workspace 的 7 个相关测试；另 6 个后续 bootstrap 检查未随本次源码发布。普通 Process JSON 仍走 legacy Sparse 路径，host 须显式选择 typed route |

rate/Fano 的核心关系是

\[
r=\frac1{h+s m(c)},\qquad F_\infty=s^2v(c)r^2,
\qquad \frac{F_\infty}{(1-rh)^2}=\frac{v(c)}{m(c)^2}.
\]

当右端对 c 严格单调，先解 c，再由 s=(1/r−h)/m(c) 解时钟。这是解析算子结构能够支持直接参数编辑的具体路径；它仍受模型、域、存储格式和实际求解误差约束，不能跳到一般语义权重可直接反演的结论。

R6 已给出离散吸收角点的严格反例，否定当前核对所有 x 与所有趋零时间的统一旧推断；不否定固定 36 点。R7 的全时间积分资格核目前为冻结源/静审阶段，科学执行 0。HIA 金融值场 R11 已实际构造并独立检查 Q58 表，但其 source 登记为 UNKNOWN，尚无该算子的 native 面板。新增 numeric-bank 的原生资格不能转授给这个值场或整套训练框架。

准确的一手入口（全部固定到本次 main 截面）：

- [CTMC 与原 R4 全部 36 点比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/research/hcsn_free_boundary_audit_20261230/figures/ctmc_r5/RESULTS_AND_COMPARISON_ZH.md)。
- [R9/R10 独立保存结果复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/research/cell_system_review_20261231/r9_r10_saved_review/R9_R10_SAVED_RESULT_REVIEW_ZH.md)。
- [R11 双观测实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/rate_variability_20261231_r11/RESULTS_ZH.md)及[有限逆域](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/rate_variability_20261231_r11/finite_inverse/run_v1/RESULTS_ZH.md)。
- [R12 固定资源与执行合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/joint_rate_fano_edit_20261231_r12/RESOURCE_CONTRACT_ZH.md)。
- [完整 numeric-bank 原生 HIA 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/numeric_bank_native_20261231/README.md)。
- [typed Cell 历史动作 resolver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/research/hcsn_rsi_continuation_20261231/cell_resolver/README_ZH.md)。
- [R6 静态审阅及角点边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/ctmc_first_passage_bound_20261231_r6/ROOT_STATIC_REVIEW_ZH.md)、[R7 当前状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/ctmc_uniform_bound_20261231_r7/README.md)、[HIA 金融值场状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/hia_feedback_field_20261230_r11/README_ZH.md)。

