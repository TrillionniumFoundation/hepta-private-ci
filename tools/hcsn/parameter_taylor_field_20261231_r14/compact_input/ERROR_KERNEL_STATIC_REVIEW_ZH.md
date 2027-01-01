# error_kernels.py 限定独立静审

对象为 25dd00d733b2ce10323577f73ef1b9d7defcc720 的 error_kernels.py，11168 字节，SHA256 9f26cb3e4ecf446ec659d0c9f395745f29f3733dc883d1c1cd7afa6591d4eed8；同时全文读取 ERROR_KERNEL_INTERFACE_ZH.md。此为 theta_interface 源码/公式静审，0 导入、0 核资格执行、0 ODE、0 参数字段。

已核对五核 N=48 偶部分和上界、N=49 奇部分和下界与积分表示；每项 Q192 舍入向外，加减同格点精确，末端与已证明非负域相交，lambda*t<1 在入口核验。psi 系数 t^2/(n+2)、chi 系数 t^2/((n+1)(n+2))、zeta 系数 t^3/((n+2)(n+3)) 正确。

error_bounds 中 Emax=max(E0,epsR/lambda)、名义范数 BR+Emax、K=2(BR+BtildeR) 取上界；EW 三角项为 E0*t*e+epsR*psi。局部读出用四个包含原函数的区间差，未用上端减上端，未增 ODE 步。未请求读出与空交集分别 None 和零。

query_moments 对实际 c 解码的 d/rho 作向外 Horner；numeric_l1 联合半径只加一次，场误差按 |z|^k 分项求和。有号七次余项来自正七阶导数，m 为 a|d|^7/beta^8，v 为 72Da|d|^7/beta^10，负 d 落负半区。正 m/v 门和 C=v/m^2 端点正确。入口/项/端点舍入均先 tick 尝试。

未发现阻止此固定接口的数学或接线问题。结论以调用方证明的 true_R_bound、field_coeff_error、参数盒和保存字段身份为前提；不自动证明金融场或系数 ODE。根节点另行发布的解析核实际资格 de0c75122e0645019d723a03ed4d0f224ab2f08b 不属于本静审运行，也不重复。
