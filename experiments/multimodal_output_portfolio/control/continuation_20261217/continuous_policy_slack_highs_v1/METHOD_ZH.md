# P21 严格余量：八个浮点提案与原矩阵精确后验

状态：新独立准备；作者不执行任何 LP、rank、模型或原科学源。输入是 ROOT 唯一 checker 实际输出 MATRICES.json，333,837 B，SHA256 `2e1cb8291c3f1f41fc80e581801d106eca3645c997f2d63ad281a408bdf01a79`。旧 checker、原 κ、生成器677d及40 feature域不改。

## 固定问题

1. 只求 `binary64_margin_counterpart`。每根45个非负occupancy、1个自由τ，29等式E、229原F、3个A：max τ，Eu=b，Fu≥f，Au−τ≥d，d=δ64/s。根按0..7各一次 HiGHS dual simplex；不求已知κ可行层、不调步数或训练cap。全局共同τ为8根最优值的min，质量不平均。已有baseline为每根合法fallback，不代表正余量。

2. SciPy求 min(−τ)，原符号为 Aub=(−F;−A,+1)、Aeq=(E,0)。官方1.17.0 marginals是最小值对RHS的导数，因此 max-dual 需 y=−eqlin.marginals，z=−ineqlin_F.marginals，lambda=−ineqlin_A.marginals。数值status本身不授予任何证明。

3. 为避免原quality接近1导致相减，数值LP仅将每个quality原行(F_q,κ)改为 ((F_q−κW_c)/s,0)，W_c是该根9个flow行之和。active用精确range s；恒定text用s=1，得到0≥0。这个变换与原约束等价，原κ不变。若数值对偶是(y_tilde,z_tilde,lambda)，回到原矩阵须 z_q=z_tilde_q/s，且对应9个flow y各加κ z_q；其他z不变。所有最终列与目标都在原E/F/A上验，不在缩放后的浮点矩阵上验。

## 精确提案修补

4. 只将有限且绝对值≤2^40的求解器输出转成固定2^-48网格，精确ties-to-even。对偶z、lambda的负数先截为0；若lambda之和正，则y/z/lambda共同除以该精确和。先回原quality行，再算45个残差w=Eᵀy−Fᵀz−Aᵀlambda。

5. epsilon=max(0,−min w)。单根root flow y加2epsilon、8child flow各加epsilon；原矩阵对应列增加(root非STOP:epsilon，rootSTOP:2epsilon，所有child:epsilon)。原RHS只有rootflow为1，故上界仅加2epsilon。这由实际9flow行逐列复验。若同时修8根global dual，增加是2Σepsilon_c，而非2epsilon。

6. 精确dual通过全部45列非负、z/lambda非负及Σlambda=1后，上界B=b·y−f·z−d·lambda有效。无lambda、非有限数值或超限不造dual。小负数截断、归一和修补都记录；不声称它仍是精确最优basis。

7. Primal取root前4动作与每个sibling组child前4动作作20自由坐标；child两个数值发生先平均，再舍到2^-48。rootSTOP用1−sum，childSTOP用root_action/2−sum补齐，复制siblings，故全部E精确满足。再检查非负与全部229原F。若某行trial slack<0，计算baseline到trial线段的最大许可t=min[1, b_slack/(b_slack−trial_slack)]；baseline slack=0时可能强制t=0。不得声称任意正混合能修原质量floor。

8. 在最终精确u上重算tau=min_j(A_j u−d_j)，与baseline下界比较只保较高的可行点。完整E/F/A再次验证。只有tau≥0才得到精确margin外包可行点；此u并非共享115权重。tau<0不证明不可行。双边界相等才闭合该P21最优，否则保确切gap。

## 汇总、位长和资源

9. 拼接8根primal，取tau_global=min各根tau；global dual仅嵌入最小上界那一根，其余乘子0。无需1/8。正常返回但没有合法数值primal向量时只用该根baseline；缺失dual不填0。调用异常则停止菜单、保存失败NUMERICAL和已有prefix，不伪造其余root或完整GLOBAL。任一有效负上界可排共同margin；全8根可行tau≥0才证共同margin外包可行。float residual error仍null，不能排实际浮点门或全部shared class。

10. 分数输入/导出证据≤512bit、约分中间4096bit、临时8192bit，受控操作≤1,000,000。固定D=3377596642099200000<2^62须在实际原quality/κ列逐项验其为公分母。raw数值≤2^40且2^48网格使量化整数<2^89，三个lambda整数和<2^91；active s=b/D，1≤b≤D。对dual乘子和列余量，可取32 A∏b<2^282的公分母；保守数值界2^158给其分子<2^440。目标上界B还含δ64的2^86分母，该440位界不能直接套给B；更保守公分母<2^368、分子<2^526。源码仍把实际B和导出向量逐词限512bit，超限UNKNOWN，不宣称全数值提案必在512bit内。primal线段分母亦受512bit门；不以静态估界代替逐项校验。

11. 每根只有一次linprog(highs-ds)，time_limit4s/maxiter10000，presolve=true，primal/dual tolerance=1e-9，threads=1、parallel=false。所有BLAS线程环境事前1、进程限单CPU affinity；记录有效环境和warning。只容忍SciPy外层“threads/parallel将原样传给HiGHS”的提示，内部拒绝或忽略选项应保持UNKNOWN。固定package版本CPython3.12.16/numpy2.3.5/scipy1.17.0；不动态换backend或重试。

12. 单进程，CPU work35s/RLIMIT40–41s，wall work50s，OS默认alarm58s，AS512MiB。最多8数值调用，0模型/exp/log/rank调用。21件输出：ADMISSION、8 NUMERICAL、8 CERTIFICATE、GLOBAL_CERTIFICATE、RESULT、RECEIPT、MANIFEST；联合≤8MiB、单件≤1MiB。NUMERICAL先保存，再作exact后验；异常与资源前缀不删。实际线程峰值/资源仅运行后记录，不预填。ROOT唯一launcher/refwriter。

13. 固定矩阵的span消元已由ROOT另行负责；本源不重复。HiGHS输出只提供提案，独立旧529512 checker可用新GLOBAL_CERTIFICATE再核全部360列和32原floor；该重验也是单独ROOT决定的调用，不隐含在本源。

来源：SciPy官方 `https://docs.scipy.org/doc/scipy-1.17.0/reference/optimize.linprog-highs-ds.html` 的RHS marginals与限额接口；同时静读当前安装的 `_linprog_highs.py` 与 `_highs_wrapper.py`，确认未知threads/parallel选项传入HiGHS并由内部类型门处理。作者未import SciPy。
