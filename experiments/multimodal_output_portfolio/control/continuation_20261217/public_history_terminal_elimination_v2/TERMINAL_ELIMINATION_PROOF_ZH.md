# 公开历史 flow 的终端变量精确消元（独立 V2）
接续4ef0d8b8fd43e93c0803b8e4fe1d1bb6729f2717与冻结V1；不改其9+1验收、forest parser、floor_scope或D=16菜单。
固定同一公开history、根混合、chance law、终端净收益/四质量与条件独立动作随机源。

## 1. 精确等价
对非根terminal t，原等式唯一给出x_t=K(t|h,a)u_ha，K>0。保留decision的x、全部u及根terminal的固定x，只删除非根terminal的x和对应incoming等式。
将terminal七矩的K倍逐项折入父u；同父多个terminal贡献相加，根terminal仍由保留x计入。
命题：投影与该代入构成原/新可行flow的双射，保持质量约束、全部七矩及partition目标，故最优值和不可行性相同。
证明：原点满足incoming，投影满足代入式；反向设被删x=K u≥0即恢复等式，其余式原样。目标及质量等式由线性代入保持，唯一性由incoming给出。□
没有删路径、pruning或重新归一；纯终端初态仍有固定x，不被误作零目标。

## 2. 原坐标独立验证
设terminal partition下界系数为c_t、四quality乘子λ_m≥0；保留行的dual乘子不变，给被删incoming行补v_t=c_t−Σ_m λ_m Q_m(t)。
原terminal x列恰取dual等式；父u列的−Σ_t K v_t展开后，正好等价于新折入的quality/cost列。被删行RHS为0，因此dual目标不变。
Farkas令c_t=0，同样补乘子并核原全部列≤0、原RHS>0。实现按原x列、u列、根RHS/floor RHS再核；lift完整成功前不更新lower或infeasible。
Primal重构全部原x，核incoming/conservation/动作下限；再从原latent roots/branches逐路径累积所有history的概率质量，与重构x逐项比较，并复核七矩。仅最终目标相等不足。

## 3. 资源与边界
单context全四请求H2上界为9decision/73terminal：旧82x+45u=127列；新9x+45u=54列，18等式+49不等式=67行，最多325个约束非零。
candidate tableau为67*(54+49+2*67+1)=15946 cells；别名合并只会减少。原4MiB/1024latent/128groups及96列/160行/2048非零/32768cells/256pivot/2Mwork/45秒均不增。
原flow重构不分配127列simplex tableau；2048bit仍限retained Fraction，临时整数可更宽。超bit/time/work/pivot仍unknown，不承诺全部8context可完成。
完整支持某质量全0且κ>0时，代入行0≥κ允许该轴λ=1的Farkas；必须对同一完整forest核验，不能搬不同mask或部分probe结论。
独立新module/schema；旧exp/log、count evaluator、Hamilton和floor门不变。本阶段只有源码/证明，无AST或候选/模型执行；共享NN可达性及部署未获证明。
