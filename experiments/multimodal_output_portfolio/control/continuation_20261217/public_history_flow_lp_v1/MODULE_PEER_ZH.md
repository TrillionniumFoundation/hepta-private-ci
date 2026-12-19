# 有界公开历史 flow LP 独立静态审阅
状态：PASS_STATIC_MODULE_SCOPE_ONLY。未发现本次三模块范围内的数学或源码阻断；这不是实际 LP 求解或后续 runner 的通过记录。
审阅者：runtime_compute_v2。只读固定 Git 原字、纯文本/身份/JSON核对和手工推导；0 AST、import、候选执行、模型、H、ref。
固定包：876b11c4ba835e1880afa2ee390ca009bf259cc3；该包明确尚无可派发 PROCESS。
## 1. 完整阅读范围
- bounded_rational_lp.py：ac3f666439e9a0b5ea370d04257dbe7828750cdf，291行/12,156B。
- public_history_flow.py：54473a519f35d7b29ead5baf358cbe7ab083e8e1，251行/13,108B。
- public_floor_lp.py：d964785b686c42ca8393c2cf91fbe7491ad162a5，126行/7,345B。
- 合同6d19e722c3663880b1591f26beae67fcf6bf9f11全文57行，附加51/100例e0d3d0a2e376f53fa4d3fc4f6b1ea6be559fc575全文。
- 原core35475f747f53b325c85425244e430ba74952095a的parser、Budget、evaluate及solve全文370行；flow证明4ef0d8b8fd43e93c0803b8e4fe1d1bb6729f2717全文151行。
- 原interval e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40全字身份核同；本次实际重读1–149行的exp/log接口及有向端点，不冒领新的完整interval实现证明。
- 旧九fixture/expectation保包内原针；本次不重复取九例正文，不把待运行九例写成已实测。
## 2. Phase I、对偶与零人工变量
1. 原问题为min cᵀx，Ax=b，Bx≥d，x≥0。其有效对偶是λ≥0、Aᵀv+Bᵀλ≤c；bᵀv+dᵀλ给下界。源码113–131从原稀疏矩阵重算符号与每一列。
2. 标准形Bx−s=d，RHS负时整行乘−1，surplus系数随sign变为−sign；提取dual后乘原sign。不能遗漏此恢复。源码220–233/142–147一致。
3. Phase I成本仅artificial为1。正最优值经原矩阵核Aᵀv+Bᵀλ≤0、λ≥0及bᵀv+dᵀλ>0后才报infeasible_exact；最后还要求该值等于人工目标。
4. Phase I零值先独立验证原primal；零artificial basic可用任一非零原变量/surplus系数换出。允许负系数，因为该pivot RHS恰0，其他RHS不变。其他basic列在该行必为0。
5. 只有原/surplus系数全0且RHS为0才删除冗余行；保留行变换的原始列宽，不能把删除行误当丢弃原约束。最终primal/dual都再对原A/B核验。
6. Phase II仅让非人工列入基，保留surplus；primal.lower、独立dual值、tableau目标三者必须精确相等。无界候选仅unsupported/unknown，不冒称不可行。
7. Bland入基最小负reduced-cost列，ratio平手按basic列号；共享pivot cap仍可能截断，终止性理论不替代预算。
8. 每pivot先在局部构造全部row/transform/RHS，通过非负与共享截止检查才state.update；中途Exhausted不提交半个tableau。
## 3. 手工反例与解析核
- min x且x≥2：x=2、λ=1给primal/dual值2；检查≥方向。
- min x且−x=−1：x=1、v=−1给值1；检查负RHS行sign。
- x=0与x≥1：v=−1、λ=1使原列系数0而RHS值1，形成严格Farkas矛盾。
- 0*x=0冗余行在非负目标下可删除，x=0仍对原行成立；−x−y+a=0的零artificial可在负系数上换出。
- 51/100例：q0=1−p_text，连续最优p=49/100；16p=7.84，Hamilton选8/16导致q0=1/2<51/100。预声明7/16、9/16合法且q0=9/16。
- 离散与连续最小partition差=(21/400)(exp(−1)−exp(−2))>0。这是手算解析差，不是运行该LP所得数值。
## 4. 信息结构、同一law和整数上界
9. 等价键保完整initial/action/observation原字。reference权重只乘root/chance；完整公开历史固定了共同action乘子，因此posterior可约去。行为随机源独立性是输入合同，SHA/JSON不能认证。
10. 每action的K精确求和1；同公开历史共用一份u/x行为核，不能按hidden node或innovation另选策略。
11. 终端对每个latent净R先取有向exp，再posterior混合；FAIL及成本不丢、不再扣费、不归一成功叶。
12. verify_flow把候选转回行为概率，在原latent forest独立递归四质量、partition两端与failure；必须等于公共flow且总终态质量1。fixed_initial与population保原语义，不互换。
13. Hamilton逐同历史保正count/16，平手按action；TV=(r−Σchosen f)/16≤floor(K²/4)/(16K)。手算K=1/2/5分别0、1/32、3/40，H=2统一耦合界231/1600。
14. Hamilton后使用未改original.evaluate重算全部floor，违规舍入只留诊断；最多四个事前seed也须同law完整验证。连续可行不等于整数可行。
15. 经核dual L和通用1/16下界取较大者，整数可行策略上端给U；0<L≤U≤1是出版门。原问题CE*位于[−1−log U,−1−log L]；regret≤log(U/L)，源码有向端点顺序正确。
16. 没有已核整数witness则U空；log变换耗尽保已有有理L/U而CE空。Phase-I正值必须完整Farkas才推出整数子集不可行。证明的子树替换只适合同一可拼接行为类，不是共享NN权重全局性。
## 5. 资源、保存和剩余准入
17. 同一原Budget共享45秒/2,000,000计费work；新域96变量/160行/2048非零/32768tableau格，两个phase加cleanup合计≤256pivot；每份结果≤1MiB。
18. 2048bit门约束保留的约分Fraction分子/分母。Python算术临时乘积及比较交叉乘积可能更宽；此限制不是每个临时整数/RSS上界。
19. 时间/work检查是cooperative；原interval调用前后计费、内部固定Taylor长度不重设时钟。当前模块没有OS硬限额证明、CPU/RSS测量或可派发请求。
20. 已完成核验的seed/Phase-I primal/dual可在后续资源耗尽时保留；未到完整验证的中间态不得冒充证书。1MiB输出门在序列化后检查，不是提前内存配额，也不保证失败产物必完整。
21. 本范围未要求改源。后续独立wrapper、实际closure、正常60秒/256MiB准入、固定解析验收与失败出版须另外审阅；不能借本peer宣称1664变量生产问题或实际训练B已被替代。
## 6. 机械证据
附39项纯数据/文本检查：9件全字身份、25个关键原字门、51/100的5个声明字段。它们不执行simplex或算出未知LP解；上面手工论证与这些机械核分开。
本peer保留原四臂、真实CE∧B、旧九fixture和所有科学资源，无H调用、网络求解或ref修改。
