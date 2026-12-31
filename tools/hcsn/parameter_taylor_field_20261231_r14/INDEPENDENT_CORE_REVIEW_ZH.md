# R14 dyadic 14状态核：独立全文静审

固定审阅 e9686aec7e92a004a3611088bd2eb4a24b40bce8 的 jet_core.py、DYADIC_IMPLEMENTATION_ZH.md、error_kernels.py、TRIANGULAR_READOUT_ZH.md及源清单。原核20001B，SHA256 915d3008fc1988923dd9b302350d5dd6dbe93bf5976016969e48e3fbc6b4009d。本记录0新ODE、0模型导入、0字段构造/查询。

## 数学与实现一致性

固定 D=8/25、epsilon=1/10、rho=1/200，故1/D=25/8、epsilon/D=5/16、rho/D=1/64。公共指数 H 与 B=H+192 下，h乘状态公分母、低阶jet移位 B−198、常源25的移位及W的2R乘R项 B−383一致。面板宽 w=2^{-W} 时，Q192递推分母 (n+1)2^{B+W−192} 正确。floor-divmod后的最近偶数规则也覆盖负数。

残差完整核对 degree0..64，而非止于已求的0..31：32阶多项式导数在n>=32为零，h乘积至52阶，W平方项至64阶，53..64项没有遗漏。绝对值上取整后除实际面板宽，得到物理坐标上的联合L1残差。初值R_k、W_k的闭式、初始RNE误差、整数字段端点求和与零拼接跳跃均一致。

反向坐标读出正确映射物理区间[0,a]：每片重叠为[right−x_hi,right−x_lo]，归一化除w，原函数积分乘w。初值和各步误差均按7维1范数记账；读出不重复乘7。

beta_saved=−c0−rho−eta包含中心场、参数扰动rho与字段误差eta；它给R三角系统的负对数范数界和真实R和上界，不等于完整非线性14状态系统任意全局收缩。W耦合2(B_R+B_nominal)与e/phi/psi/chi/zeta卷积方向一致，包括积分 e*phi=psi。

参数读出有符号p6部分与独立七阶余项分开。均值 a|d|^7/beta^8、方差72Da|d|^7/beta^10符合Green高阶导数界；原场/P差异、实际数值字段误差与参数截断误差没有混同。

## 固定计数

静态手算4 solves、349 steps。递推h乘积2257332、平方5159616、移位134016；残差h乘积3385998、平方10641708、移位138204；系数舍入156352、残差上界317590。核心乘积槽合计21716874。核函数最坏舍入534319低于535000限额。这些是源码计划核对，不能当作已执行计数。

## 身份缺口与单独差量

原e968仅凭MappingProxyType接纳field/solution，调用者自造代理也可通过；外层代理亦不保证嵌套对象不可改。冻结驱动直接调用合法工厂时推导有效，但公共任意对象API身份保证不足，已反馈作者。

另全文读取89cebbd23d693acbcca8746e85d1d1e50ccca4b2的64行FACTORY_IDENTITY_REVISION.diff，blob3feae6884a72afcfb4ed8fa9e8fcc62c81e92fbe。两个工厂登记同Budget的field，solve要求is命中；成功solution才登记，query先读owner再is命中。差量只收紧身份及成功路径，未改变递推、残差、传播、读出或计数。此新版本审阅范围为完整差量，未重新做其AST或数值资格。同进程任意Python改写私有注册表或对象仍不在防御范围。

## 已执行的静态身份检查

ROG job1a2cd691b01-13a23-555f，key hcsn-r14-r15-independent-ast-e968-08e8-20261231-v1，succeeded/exit0、输出完整持久。0.010593507991870865秒，CPU1、128MiB cgroup、最大RSS23028KiB。只解析原e968核与R15纯库08e8；0导入/科学。见R15目录INDEPENDENT_AST_RESULT与执行绑定。此检查不代替实际ODE资格、误差门、完整生命周期和产物验收。
