# B2 保存静态表的先决策 oracle：费用与适用范围

## 1. 本片只计算已有返回

只读 `ROOT_PUBLIC_RESULT_ANALYSIS.json` 的 baseline/shared 两组各两行、每行16个净质量 Fraction，并从完整 B2 `RESULT.original.json` 的原四模态质量、原费用和原 static_values 独立交叉计算。没有打开目标源、媒体、embedding、checkpoint 或 typed 科学大图；没有模型、codec、评分、native、LP、训练或部署策略调用。原 N7 四臂和所有源/价格保持不变。

本片的理想选择器允许对每个已保存 context 单独选最佳静态 mask。它使用真实目标侧收益，故只是有限表上界。它不是已有五动作 critic 的输出，也不是新的可见推理策略。两行是 development 数据；不得拿该上界作为前瞻结果或人群结论。

## 2. 从原件恢复真实费用

记原保存 price policy 的精确名义单价 P=1/2000。新 critic 的收费是保存字典 `fees.critic = new_critic_units × P`，其中实际 `new_critic_units=1`。它是原代码中的 Fraction，不通过猜测浮点0.0005取得。

每行可见数为 n_i。精确 static 总费用是

c_i(m) = 6P + E + 1/1024 + n_i/2^24 + X + popcount(m)P。

E 是原 F64 运算 `9 * core.PRICE` 所返回词的精确有理数；X 是原 `extra_root_F64_word` 的精确有理数。18单位 refine 费用也逐字核对，但本片静态子集菜单不调用 C0/Refine，因此不重复扣它。原 dynamic root 的7P、全四块前缀4P与静态6P分开核验，不能把旧动态入口费额外塞入新静态假设或把已经计算的四块免费抹掉。

新问题是假设在执行选中 subset 之前付一次 critic，再只执行那个 subset。因此每行 oracle 净值为 max_m[G_i(m)−c_i(m)]−k_i。它是改变执行次序的明确反事实。已有真实 `generate_row` 先运行 common_static 四块，再运行五动作 critic；它的全部实际操作仍然保留原账本。

现有 critic 的前16特征来自原 root head features，另有4 missing 和2预算特征。前四残差不改变那个 composed tape，但现有 budget_view 是四块后的实际余额且输出只有5项。要实现新16-menu，仍需独立的可见接口/预算及参数合同，不能直接把旧 tape 标成先决策。当前22×5+5=115参数；22×16+16=368参数的完整仿射 head 没有在本片实现或计时。这里按原一次 critic 的精确收费做乐观上界；若真实新实现收费不低于该数，负结论仍成立。若另立更低费用问题，需要单独定义，不改本轮价格。

## 3. 先决策上界和可负担费用

令 q_im=G_i(m)−c_i(m)，η=4，两 context 权重各1/2。定义

C(v) = −(1/4) log[(exp(−4v_0)+exp(−4v_1))/2]。

任意归一化条件策略 p_i(m) 的静态路由价值不超过逐行最大：因为 exp(−4q_im)≥exp(−4 max_m q_im)，加权和保持不等式，负对数反向。因此所有随机、确定、无限容量或受限可见策略均满足

J_route ≤ C(max_m q_0m−k_0, max_m q_1m−k_1)。

允许按真实目标分别选择，只使此界更乐观。无需硬 decoder 可微、critic 误差覆盖或共享网络的全局最优假设。

同一全局静态 mask 的最优值为 J_const=max_m C(q_0m,q_1m)。令 J_oracle_free=C(max q_0,max q_1)。若两行相同收费 k，则现金平移给

J_oracle_paid−J_const = (J_oracle_free−J_const)−k。

故自由适配增益 Δ_free 是公共 critic 费用的精确临界值：k>Δ_free 时，即使完美16-menu目标oracle也不如最佳全局常量mask。等号可能只有oracle/无可见限制时达到。本片只认证这些保存表的有限结论，不扩到新的生成器、目标、context、动态动作或不同效用费用。

## 4. 两种数值语义分别列出

第一层用完整保存质量 Fraction 与实际混合费用 Fraction 直接形成 q。第二层把原 `local_objectives.static_values` 的每个 binary64 返回词解释为精确实数，附加费用也使用原 Fraction 转 float 后的精确词；两层都独立计算 real uniform CE 区间。

第二层不是新跑 NumPy 图。新先决策策略没有原执行返回，因此不捏造其 machine CE。结果另列原 B2 best-static 的实际机器数及其与 normalized real word CE 的差。原 context 函数为两个相同保存 log 权重 ℓ；在实数解释下 C_ell(v)=C_uniform(v)−(ℓ+log2)/4。相同环境、相同 n=2 和相同 ℓ 的相对增益中公共常数严格消掉。该恒等式不证明浮点 exp/log/求和图的整体外包。

## 5. 区间方法及固定计算域

逐字复用已保存纯数学 `proof_math.exp_interval`：在 |x|≤16 上取96项正项 Taylor，余尾从第97项起由比值上界 |x|/98 形成几何级数，再定向取200 bit dyadic；负指数使用正区间倒数。这里指数实际只是−4q，q∈[0,1]。

逐字复用 `robust_kl.log_interval`：用精确2的幂约化到[1,2)，z=(y−1)/(y+1)≤1/3，64项正 atanh 级数和显式余尾给log包络，再向外量化192 bit。正 moment 下 log 单调，CE 区间由−log上端/4和−log下端/4组成。固定区间宽门为2^-160，失败保留，不调阶/放宽。

有限矩阵是2 owner家族 × 2数值语义 × (16常量mask + 免费oracle + 付费oracle)。每语义的全局最佳mask须通过与其它15项区间完全分离来认证。每行最大由精确有理比较得到。原完整费用与64个静态净值逐项核对，无新科学选择或重跑。
