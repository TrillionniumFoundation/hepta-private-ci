# R11 有限逆邻域独立静审

方式：全文只读数学及源码核对，0 导入、0 保存算术执行、0 ODE/金融/模型调用。审阅不改变原 R11 面板，也不表示已经取得数值邻域。

## 固定来源

- 条件定理：dcf9ac07be66d9fb16f48920b43e93cfaf465ac7，FINITE_INVERSE_NEIGHBORHOOD_ZH.md。
- 保存算术：44c55ec2c8cdaba6543fbe7aef09e7ff03fac4ae，finite_inverse/bound_inverse_domain.py，8450 字节，SHA256 08a451b0e1b329a95a023937b89ecb281fbcfed63da9edebbd52d794469aaee7。
- 原科学核/资格：e3dbd647dd360f94e43e20546a8a891bdef00724。另核对了原 query/observables 的字段接口；本补充不改变科学源。

## 限定结论

未发现阻止该条件定理及固定保存算术使用的数学或接线问题。这是静审，不是新增数值验证。

**统一导数界与38常数。** 固定场不随 c 改变，K 的第 n 阶参数导数是 ((y−x)/D)^n K；统一负漂移提供指数支配。R 的界为 n!/beta^(n+1)。对 2 K R² 作三因子 Leibniz 展开，每个 i+j+k=n 项的积分界为 2 n! D/beta^(n+3)，共有 (n+1)(n+2)/2 项，得到 D(n+2)!/beta^(n+3)。沿 x 积分到 a 给正文的矩导数界。J'=m v''−m'v'−2v m'' 的三个上界系数为24、6、8，和为38。

**负 J 分支。** gamma=−j_upper 时，L_J rho≤gamma/2 仍给整盒 J≤−gamma/2。rho 的四个正分量保证严格处于原漂移盒，并保留 beta0/2 的统一负漂移。没有把正 J 当作隐含前提。

**扣除点值不确定性。** C'=J/m³，统一均值上界给 |C'|≥k。J>0 时左端 C≤C_upper−k rho，右端 C≥C_lower+k rho；J<0 时左右端交换，保证覆盖区间仍相同。故 C_low=C_upper−k rho、C_high=C_lower+k rho 的端点方向正确；必须实际通过 0<C_low<C_high，不能以区间中点代替。

**物理率域。** r>1/(h+1.5*m_lower) 给 1/r−h<1.5*m(c)；r<1/(h+m_upper) 给 1/r−h>m(c)。这对整个 c 盒成立，所以恢复的 s 严格位于 (1,1.5)。固定符号先给唯一 c，再由 s=(1/r−h)/m(c) 给唯一 s。目标是 F/(1−rh)² 落入指定区间的弯曲开域；唯一性限定于声明的参数矩形。稳定式(11)使用 r_low、m_lower 和统一 |m'| 上界，方向与分母正确，不等于浮点求根误差界。

**保存算术。** derive 使用 Fraction 从原四个严格正理想矩区间重算 J 和 C=v/m²，逐端点核对原 query/observables。正负分支、rho、均值盒、k、观察域及七门均与证明一致。原科学 SHA、固定输入和参数、十二门与调用计数作为准入条件。主程序以调用方给定的原 RESULTS SHA 绑定原件；实际执行和资源的来源仍须由原 R11 归档与包装回执支持，不能从任意自述 JSON 推断真实运行。

## 保留范围

本审阅未运行 bound_inverse_domain.py，未计算实际 rho 或目标域，未求联合根或写参数。原结果不接受、J未隔离、均值下界不正、半径非正或目标域为空时必须保留拒绝。源码四 MiB 输入上限如实生效，不能静默截断原结果。

结论只针对固定场、加性漂移 c、正常值活动时钟 s、独立再生的长期 rate/Fano；不延伸至任意函数场、有限时间经验 Fano、跨细胞耦合或语义网络权重。
