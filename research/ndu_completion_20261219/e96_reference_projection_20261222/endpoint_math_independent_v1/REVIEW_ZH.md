# mixed96 数学与字值接口独立静审

## 结论与范围

对 endpoint_math_review_v1 的全部 10 件、SOURCE_BINDINGS 中 7 件依赖全文，以及 3 个既有保存槽的身份/资格字段进行了只读核验；未发现该有限数学接口的确定阻断。20 件读取前后全文、字节数及 SHA256 一致。源码清单为 1183 B / 3ce1c00c472325385c62ed61e367be57d617a1d6fdb453b4a01d0aefd35bd191。

没有 import、AST、form/verify、NPZ 解码、模型、AD、LP、rank、资格或科学运行。保存槽仅检查 7103/k7、8207/k5、9301/k4 的原字段与来源；不将此写成全部 24 槽已独立验证。本结论覆盖下面的源码与符号性质，不是实际端点通过。

## 逐项依据

1. e96_sparse_fields.extract 保持四行的原单位与顺序：root、quality、负 pixel、负 MAC；新核 prepare 对同一原始输入重核 Bz=0、正 gamma、至多四项支持及无穷范数 1。新 32 字来自原 STEP600 的 parameter::model.theta.image_refiner__0__bias，shape32、<f8 与 reservation 中该角色 SHA 绑定，不以 hidden 激活代替参数。原字提取器仅消费外层已按完整文件 SHA/ZIP/NPY 合同解出的数组，不假装完成整个模型来源验证。

2. 原 64 proposed 字串原样保留，并核其候选 SHA、实际步和原盒。旧 p_i 与 m_i 仍由原 strict proof/slot 的外部完整验证提供；new prepare 的 getter 与字段检查没有冒称可替代原 backtrack_math.admit/candidate。既有 old_reference、proof、mapping 与 sparse provenance 的完整来源绑定明确属于调用端。

3. 对非零 z 坐标，form 先形成有理 target=原字+t*rho*z，再一次 float 转换；仅越过实际半径才至多一次 nextafter 向原值。verify 不再次用 producer 的 float 转换判同，而复用 strict_slots.nearest 的邻接值、偶尾位与有限溢出边界检查。原有 nearest 对确切零要求 +0，对非零目标舍入到零保留符号；次正规邻接和中点同样走该规则。z=0 单独复制原 hex，包括 -0，不经过 Fraction 零重编码。最终 steps 与盒和稀疏支持再次精确核验，单次修正不够会拒绝。

4. metrics 的精确分解为 delta_i=b_i·s_new，delta_0=t*rho*gamma+b_0·e，其他三行为 b_i·e；full_i=p_i+delta_i。误差在原支持外为零，因此支持行 L1 范数乘 ||e||∞ 是有效上界。四个 full_i 重新与旧 m_i 比较，而非把 Bz=0 当成舍入后的 Bs_new=0。附加 delta_0≥t*rho*gamma/2 是预声明的新块形成门，不改旧五门。

5. actual_directional_products 的前三项保持 root、quality、负 pixel，第四项把 signed 负 MAC 转回 cost；Armijo 阈值用完整 full_root/4。THEORY §6 将真实 root 区间下端、quality、pixel、MAC 和该完整阈值分开，cheap 拒绝时 CE/Armijo 仍未评，不以参考正值代替真实端点。

6. 位数上界依赖运行时实际核验的行高度 (110,112,104,3667)、z 公共分母高度 G≤15535、支持≤4、旧 p/m≤16384 位。盒内实际步是分母整除 2^1074 的 dyadic；t*rho 的分母至多 2^11，因此 ideal/error 可取共同分母 D_z*2^1074。至多四项的新实际 dot≤15744 位，error dot 与支持范数误差界≤31279 位，旧 p 加新 dot≤32129 位，根值再除4仍低于32768。target/邻接距离的有限 binary64 整数部分也在所列17634位粗界内。零坐标不会给 dot 引入更多分母。未约分整数与 GCD/LCM 不被冒称逐个 Book 登记；超位数仍明确 incomplete。

7. 每 API 的 Book 有独立 10 秒 cooperative 时间门、50000 Fraction/200000 登记操作及32768位返回门，run 返回前有 time_check；这不是整个未来24槽程序的硬墙钟保证。异常保留 observation.failure、已完成 partial words、attempted/returned 及费用，不把未完转成几何不可行。真正全程 H/IO/外层预算由尚待冻结的调用端承担，API 文稿已准确列为范围外。

8. 对任何旧最优非负 dual lambda，Bz=0 给 (b0+B^T lambda)·z=gamma，且 ||z||∞=1，故对应 L1 范数≥gamma；在所述独立盒弱齐次 LP 上可得 Gamma≥gamma>0，但未求 Gamma 最优数值。旧 max-min kappa 仅保留其旧64维范数对应的裕量，未称96维归一化最优。rank/纯新块零空间见证不足不推出扩块无收益；文稿给出的旧坐标补偿反例正确。

## 完成语义

源码允许 formed+qualified、formed+unqualified、unresolved_incomplete、not_run，并明确 first-feasible 不是全网格根最优。rho=1/16 与八个固定 t 的选择未依赖 USPS 调参；实际参考正见证后的新提议身份也明示。共同参考的正线性收益不自动覆盖 F64/q+、批量到 row-wise、质量/费用余项、有限格点或外部分布收益。

下一步可以由 Root 按原合同绑定完整父证据及实际输入、执行预定原字提取与 form/verify；本静审不授权或代替这些执行。两角色 endpoint 及其父端保存检查尚不在这个数学小包内；不因此编造已完成接口，也不增加新外围资格层。
