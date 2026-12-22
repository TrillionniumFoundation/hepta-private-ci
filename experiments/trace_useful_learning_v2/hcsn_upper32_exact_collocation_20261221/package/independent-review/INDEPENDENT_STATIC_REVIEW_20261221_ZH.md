# 保存 collocation 设计的精确下界：独立静态审阅

审阅者：source_checkpoint。结论：精确见证、下界、行序及有理数核验成立；原 v1 的三个口径问题已在未执行的 v2 中修正。未发现阻止既定单次分析的静态问题。本稿不包含数值结果或科学 PASS。

## 实际范围与固定身份

完整阅读 v1 的协议、核心 Python、launcher、FREEZE、INPUT_BINDINGS、metadata、direct.rs 和 coordinates.rs；二进制仅核大小/SHA。v2 只审精确 diff、新 FREEZE 及对应实际字节。只执行文件读取、SHA、两个版本的 AST 解析、常量整数计数和 difflib；没有导入科学脚本、调用矩阵算法、native forward、模型或训练。

| 对象 | SHA256 |
|---|---|
| v1 FREEZE | bc2df72f5d4d94b614d59d6dd136f4da7193604fcbd012c46e15b62027321444 |
| v1 协议 | 66f7aba42f69a98d88ec03ab1e75744a833f3540b80e28fe457efeb0c8a47c53 |
| v1 核心 12081 B | f2ff5121e3f8169e4e7e55b6c50c9e6dbd2df6b10c63f3d4859ec67b19ad85fd |
| v1 launcher | fc4ac9e66bdc99604a9a8fee3c97070a1d97327193cbb417b581886567d88f3f |
| 固定输入 737280 B | 114e1a3d463bbc22ec95525809fc8b919e971f01bf1e4689994c8096de8fa928 |
| direct.rs | 091bd113cd087a0b788e1bcc3713f202f7f8431a8c88b0606306f3705ec72be0 |
| coordinates.rs | 1411219527ac31c24d6b63ea5d843e360eb1263990eef014392456027fa635df |
| v2 FREEZE | 4f5d1d8bcdd82b35f1ff3b86638061bd12f3f3ac64368f4026b42dc52cf09077 |
| v1→v2 diff 5364 B | ef3cb44d308c81b6e8d74190663f3775e1e122ece6ffacffdfd8f6e4b1f9a01e |
| v2 核心 12209 B | 03c1f7aa44a0aa6ab51be70c1aea56a0e7d667f3dd98cbd903cdc27211040ba2 |
| v2 launcher 3093 B | 54d70bee06aaef5094768eb2c56a68f48e96e31e0db6e504de6a020c138c6bfd |

目录分别为共享本地 `/tmp/hepta-upper32-exact-collocation-d01ae8c518bc-v1` 和 `...-v2`。v1 的 8/8、v2 的 10/10 freeze 条目均大小/SHA 相符；v2 三文件实际 diff 与保存 diff 逐字相同，AST 均成功。没有独立回读 INPUT_BINDINGS 中另一个目录的原件，亦未阅读未附的 direct_solver.rs/direct_targets.rs 或整个 native 网络。

## 代数

对任意实 theta，`X^T u=0` 蕴含 `u^T(y-X theta)=u^T y`。Cauchy–Schwarz 给出 SSE 下界 `(u^T y)^2/(u^T u)`，L1/L∞ 对偶给出最大绝对残差下界 `|u^T y|/||u||_1`。不要求 u 为最优残差或 X 满秩。满秩仅影响这次指定的八行修正算法能否完成。

浮点残差逐数转成 Fraction，并不被当作已经严格正交。代码 `matrix[j][k]=x[pivots[k]][j]` 正是 `A=X[S,:]^T`。精确解 `A delta=-X^T r`，再仅在八个互异 pivot 行加 delta，得到 `u=r+E_S delta`。程序随后对全部 2560 行重新计算八个 `X^T u` 内积并精确验零，故浮点 QR/lstsq 只是见证选择器。

Gauss–Jordan 的交换、当前列非零 pivot、归一化及其余七行消元正确；矩阵与右端全部是 Fraction，没有 f64 中转。精确奇异即保留失败，不换行集重试。`F.from_float(float(v))` 精确保留有限 binary64 值；原 X/y、种子 r、theta 的有限性均在转换前检查。

`u=0` 时下界零并验证 norm1/uy 零，不产生不相容结论。`uy!=0` 才标记 exact_incompatibility。`U=0` 的 exact_achieved_fit 分支与 `L≤U` 一致。显示 float 若溢出会形成失败，不改变精确结论。精确可行上界来自用 dyadic theta 重算全部残差；并非直接采用 LAPACK 报告的 SSE。

## 行序与解释

direct.rs 按 example 调用 force_example，后者 time 外层、upper 内层 push row；write_rows 按行列写 little-endian。因此 reshape `(32,80,4,9)`、取每 Cell 后 reshape `(2560,8)` 正确，CSV `i//80` 和 `i%80` 对应原 example/time。八列顺序与源码一致，尤其第六零起列为 negative_Call，第七为 Risk。

coordinates.rs 将后两系数映射为 softplus 增益，并要求至少 1e-8。因此 R8 的下界对原受限集同样成立，但未核 theta[6:8] 增益约束的 U 只是无约束松弛问题上界。v2 已明确这一点；不能将 theta0 当作可安装 Cell 的候选。

metadata 有 partial-prefix 语义：collocation row 在当步 law 验收前缓存。完整 10240 行定义了本固定线性问题，不能单靠计数宣称原最后一个 law 检查或后续拟合成功。本稿也不声称该下界适用于改变参数后自由前向生成的新设计、浮点逐位舍入输出、其他特征、其他轨迹或修改结构后的模型。

## 资源修订和失败口径

v1 三点已向 root 报告，v2 在未执行时修订并另行冻结：

1. U 明确是无约束 R8 固定设计的上界，不是受限 Cell 上界。
2. 内层 240s alarm 仅覆盖分析 try 阶段；导入、预检和末尾汇总不在其中。外层 subprocess 超时为 265s。不能称总墙钟硬限 240s。
3. 32MiB 是每 Cell 写完后的目录检查，不是写前总配额；最终汇总/manifest 和外层日志也不在该检查内。v2 明确事后检查，并记录最终执行目录/stdout/stderr 实际字节。16MiB RLIMIT_FSIZE 是独立的单文件限制。

单 CPU affinity、BLAS 环境线程限制、2GiB RLIMIT_AS、180s RLIMIT_CPU 和原算法未改。未验证这些配置的实际运行效果或足够性。若输出超限/超时/显示转换/写盘失败，应保留失败，不用已有部分 Cell 结果冒充全事件通过。

每 Cell 2560 行，总 10240 行，737280 输入字节。XTr、XTu、Xtheta 三轮各 81920 乘积项，共 245760。四次完整 8×8 消元静态共有 176 次 Fraction 除法、1232 个乘减对。见证内积、平方、L1、残差平方、约分位长和浮点 LAPACK 工作另计；这些不是 CPU/RSS 或加速实测。

脚本仅在四 Cell 完成、无 error 且所有 check 通过时返回 0。若后验输入核验失败，complete 仍可表示四个 Cell 已生成，但 passed 为 false。验收应同时要求 exit0、passed、原输入身份和完整输出 manifest。FREEZE 本身的可信 SHA 应由外层验收独立核对 launcher 记录，不靠自引用文件证明。

本稿静审结论不能被记为四 Cell 已有正下界。科学执行和结果验收由 root 独立完成，v1 未执行状态与 v2 唯一执行事件分开保存。
