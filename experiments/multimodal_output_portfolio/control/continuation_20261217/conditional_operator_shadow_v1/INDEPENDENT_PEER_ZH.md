# Conditional NDU shadow：独立数学与源码审阅
结论：在本包明确的有限、单步、非授权数值范围内，未发现阻断；不是编译或运行通过。
审阅包 b5468c73d0f8daca0ee902bf36b6fc270bebea87；固定前像457e5fb502e5986ac32d3f219ea12863ba8fed63。
最终核心aeb063abbdab7e4bfeb51215eed30a59a0cf9ccd（231行），测试56f25f3df67743b0baa1d5d2a7509da335a226d6（224行）。
lib后像a09e111514a3b89ebaba020ae746512853215b7a（211行）与合同d2334cc468f5231ae430d9b05ea95d2efc4564e0（59行）均全文读。
32项独立检查仅为纯文本、JSON、原字hash、补丁重放和已读类型关系；0 AST/import/编译/测试/数值程序/H/ref。

## 1. 实际类型、原字与边界
正常固定ref重新读取lib前像d92e9dceb3aa0d92880aedec4530bdbd8f6a0009，与包中完整前像同；两新增路径分别返回正常404。
两个唯一lib插入正反完整相同；完整PATCH的三文件也逐hunk双向重建，未修改原recursive、information_action、owner、WAL或Cargo。
实际Digest32的Copy/Ord及is_zero(self)、FixedQ32/ProbabilityQ32的Copy/raw/概率构造界均已全文核。
InformationContextV1的七字段/digest及InformationCostObservationV1的Pending/Unknown/Measured、Copy与错误类型定义另按实际原源核。
故借用request时复制profile/fee、BTreeSet摘要去重、Result/PartialEq以及新错误Context variant未见静态类型冲突；不代替rustc。
NDU Cargo已声明pretty_assertions；新增测试宏未引入缺失依赖。新lib只注册私有模块及六export，不改变旧公开签名。
尺寸门先于history hash/逐原子处理：原子1..128、history0..4096字节、duration1..1,000,000微秒。
该域约束的是已传入的容器，不限制caller之前的分配；源未声称物理CPU/RSS测量或耐久存储。

## 2. 三个算子及费用时点
先在每行形成右端净值x_i=v_i−c_i，再使用同一精确归一Q32 law。AdditiveExpected为Σp_i x_i。
EntropicFixedEta为−log(Σp_i exp(−ηx_i))/η；正η范围为1/256..16。
LinearYDiscountedExpected为exp(−βΔt)Σp_i x_i，β单位秒⁻¹、Δt=micros/10⁶。
对dY=−gdt+ZdW与g=−βY，dY=βYdt+ZdW，exp(−βt)Y的漂移消失；在相应鞅/可积条件下确得此折现方向。
因此共同右端平移a增加exp(−βΔt)a，不能把第三profile误称cash-additive或固定CE。测试的1/e与2/e−1区别成立。
左端已付费用必须在相应本步输出外扣，右端费用不得重复扣；当前API没有左端费用字段，合同已明确其适用域。
固定η条件熵型的tower来自exp(−η E_h(X))=E[exp(−ηX)|h]；共同law、滤过、真实条件核及费用时点是必要外部条件。
确定β折现的组合靠因子相乘，含中间费用的flatten须保持日期；新测试的零费用两半秒例满足这些条件。
原型没有验证真实联合law或后继receipt，也没有处理一般g、控制依赖核、隐藏信息、跳跃或共享NN全局优化。

## 3. 数值、身份及未知保持
ProbabilityQ32单项在0..2³²且128项raw和最多2³⁹，u64 checked sum并精确要求2³²；不做浮点归一化。
每行先拒绝非有限/越界continuation与负/越界fee；零权重行的Pending/Unknown也拒绝，未把无法计量解释为零。
概率、已限范围的Q32参数及费用原整数小于2⁵³，转换为f64后除2³²精确；后续减法、乘加及exp/ln没有严格舍入界。
实数域net∈[−128,64]，仅从正概率行取min，至少一个anchor概率≥2⁻³²。非正指数的partition在实数模型中≥2⁻³²，避免零质量极小行诱发整和下溢。
其它指数项仍可下溢；最终有限性检查、rounding_error_upper=None与无跨libm逐位一致性宣称准确，不能因此提供稳健排序或误差界。
input_digest保context、四声明身份、profile、duration、原history、原子次序/id/weight/continuation bits/fee raw；零行和±0原字差异保留。
Measured与非零摘要只是caller声明，既不认证过程/费用完整性，也不证明当前clock/budget；receipt只包含hash与数值，不生成完整来源或owner权利。
实际返回authority恒DENY_ALL，不调用journal/采样/模型/策略，不以普通数值结果自动接真实Group或effect。

## 4. 七叶与验收范围
手工核1/3两点的2、2−log cosh(1)、2/e及三种平移律；未运行这些算式程序。
右端fee例、两级同law递归、128/129原子与4096/4097字节、缺mass拒绝、history/profile绑定均走真实新入口。
非法η/β、NaN/Inf/65和负fee拒绝；η上下端与零质量−128/正质量64的anchor例明确覆盖该稳定化边界。
两级fixture均用0、2、4、6和半秒/一秒，无额外收费，不能被当作一般路径/成本一致性验证。
七项静态定义均唯一，尚无实际case数或执行结果；后续ROOT需以实际应用后的source运行whole NDU，再scoped fix/fmt。
既有150/691或菜单e281门均不覆盖这三个新文件的结果；postprocessed后像若改变仍须另审，原科学与生产权限保持原边界。
