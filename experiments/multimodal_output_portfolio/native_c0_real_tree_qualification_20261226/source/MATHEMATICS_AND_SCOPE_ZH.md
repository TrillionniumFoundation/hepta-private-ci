# 真实 N2 native C0 接线：首次固定验证

状态：仅源；未编译本次 worker、未执行本次数值。基底为 stage414 `7fe55e7b930a38ed7f6db42b777b478fa428fa31` 与 native409 `b066437990dae3b4950ac2711bcf3f7ac8f54d08`。本片不改变原 C0、递归图、费用、encoder、初值或生产权限。

## 1. 原始输入与独立角色

唯一输入是 paired372 已成功的 train-only static8/dynamic8 角色。绑定文件列出完整原315348699字节帧包的 SHA256、原 PROCESS、FILE_MANIFEST、COMPLETE_READBACKS、源清单，以及 tree884/objective3659 两个精确 capture。完整帧扫描仅做完整性与惰性内容索引；只展开 objective3659，它已包含真实原树。另读 tree884 的根节点身份。不会打开47银行、RESULT中的eval或新的target。

原 N8 owner d891bc… 的825327词/17块、kernel、embedding、missing和packet由已有无执行反序列化器恢复，验证所有原seal，不调用旧Tree构造。取行0、1，产生新的、显式付费的 N2 forward。旧N8与新N2只作预注册容差比较，不宣称BLAS逐字不变。保留紧凑 N2_INPUT_WORDS.npz（17块、kernel、两行embedding/missing、21叶G/M）和 N2_INPUT_BINDING.json（原公开packet字节、missing/identity及来源）。这可给后续独立初值profile复用，不能认作新初值已验证。

## 2. 实际值与可微延拓

令 θ_0 为恢复的同一真实 owner，e_0 为保存embedding。每叶/row保存真正已评分的G_ℓ^0和外部条件矩M_ℓ^0。base新soft tree得到H_ℓ(θ_0,e_0)，固定所有输出维度上的确定性系数c_ℓ，逐row的四模态合计L1为2^-6。只在本次资格定义

G_ℓ(θ,e)=G_ℓ^0+<c_ℓ,H_ℓ(θ,e)-H_ℓ(θ_0,e_0)>，M_ℓ(θ,e)=M_ℓ^0。

因此base恰使用真实保存G/M；变动点是明确的光滑资格延拓，并非重新评分、不等于hard argmax/round导数、也不是Gaussian score。每点仍须在原G∈[0,1]、M>0及ContinuationBox内，否则固定失败，不调系数/步长。

一次 native recursive cotangents 返回quality bars；用quality_bar×c构造真实head bars，然后与actor-logit、kernel-p、原C0 full-state bars一起进入原adjoint一次。原终端moment保持固定，external CE仅诊断，本片不资格CE restoration或四个微批的训练pool。

## 3. Native人口矩及同factor反向

每个实际内部state/action/row生成原真实p，q=F64(1−p)，x_−=−sqrt(p/q)，x_+=sqrt(q/p)。这是正支持的一维单位参考clock模型，不是实测wall或q16时长。worker计算实际保存词定义的population C/B；不硬置C=1，也不把两支当等权样本。原固定coeff map由该行first8boundary取值，原cubic解算器用native ν、Z，当前费用仍按原合同在反解外只扣一次。

隐式反向给native mean seed b/D与Z seed b g_Z/D。raw-weight bars、x(p)链、children bars替换原闭式子/概率bars，不两者相加；系数statebar按原映射加入。fee bar=−b，固定费无新参数导数。所有carry沿20边累加到root，唯一一次initial_pullback及input_pullback；保留17块完整返回以及embedding、missing两个上游bar。foundation本身冻结。

独立参考不用native分解。对原返回六F64词解释成精确有理数，W=w_0+w_1>0，w_i>0，Δx≠0：μ=Σw_ix_i/W，ν=Σw_iy_i/W，C=Σw_i(x_i−μ)^2/W，B=Σw_i(y_i−ν)(x_i−μ)/W，Z=B/C=Δy/Δx。对aν+bZ，barw_i=a(y_i−ν)/W，barx_0=bΔy/Δx²，barx_1=−barx_0，bary_0=aw_0/W−b/Δx，bary_1=aw_1/W+b/Δx，显式hbar=0。base20次各7primal及7VJP比较，共280个精确差，门为既有F64词2e-12的精确有理解释。这是数值正确性比对，不声称实数外包络。两点参考已获独立手推窄核，未作为代码或数值PASS。

## 4. 固定完整链差分

仅一个预注册mixed方向：17参数块各自固定周期模式、仅距原盒边至少2H的坐标非零，每块L2≤1；embedding在每模态归一球的切向投影后L2≤1。H=2^-13，再H/2；base及±两步共5棵N2/21节点树。两次中心差分与同一个完整VJP配对比较，ATOL1e-8、RTOL2e-5，均先保留完整返回再判断。一次混合方向不等于逐坐标/17个独立方向的穷尽资格。

core的missing来自原packet，不可修改原mask来伪造导数。因此另用全局唯一input_pullback实际seed，固定原embedding，仅输入桥的连续missing fractions做±H、±H/2四次forward，与已返回missingbar配对。它验证上游接口的连续延拓，不生成新观察模式、不改packet、不重复full400或initial。

## 5. 计数、资源与边界

详见PROTOCOL。5动态树、100rollout/1600q_step（N2共3200 examples）、1physical reverse、20edge reverses、1initial及1input reverse；100nativeprimal+20VJP，HELLO/QUIT各1，共122。旧25与10测试均0。输出/失败完整保留，所有compile和science命令真实退出保存；worker/子进程失败停止，不换协议、不重试。无target、codec、训练、owner采用或生产权改变。

此验证只针对原414初值及同一冻结系数map，不资格后续415 full-law初始化、不证明共享策略全局最优，不把两行作为样本外表现。
