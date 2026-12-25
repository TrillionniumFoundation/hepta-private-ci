# 内点混合与八步字值核验：计算前固定协议

本补丁只读取已保存的三组梯度、LP 方向、参考方向和原始 bias 字值；不运行模型、NPZ 或 USPS。
原 RESULT.json 及 9301 的 F64 half-guard 失败保持原样。本补丁不改变原 LP 的定义或结论。

1. 种子固定为 7103、8207、9301；维度固定为 64。
2. 半径 r=1/16，beta=2^-20；d_beta=(1-beta)d_LP+beta*d_ref，不重新归一化混合方向。
3. d_LP 取原 half_reference_guard 的精确 primal_direction；d_ref 取原 diagnostics.reference.direction，即原已保存的 r*h/||h||inf。
4. mi 取原 half_reference_guard.margins；必须精确核验 gi·d_ref=2mi>0、gi·d_LP>=mi 及两方向的半径。
5. 对每个种子完整计算 k=0,...,7，t=2^-k，共24项，不根据结果改变 beta、半径或步格。
6. 每项从同一个 original_bias_hex 开始，精确有理数形成 x=b+t*d_beta；不沿前一候选递推。
7. 每坐标先作 binary64 round-to-nearest、ties-to-even。以相邻字值的精确中点和尾位奇偶作独立核验。
8. 若精确 |stored-b|>t*r，则只允许一次 math.nextafter(stored,b) 的半径内向修正。若仍超界，记该项失败。
9. 保存实际偏移 s=stored-b、e=s-t*d_beta、完整候选字值、所有精确内积、余量、误差界及修正次数。
10. 每项分别报告精确实际 guard、保守充分条件 B_i<=t*beta*mi、更紧充分条件 B_i<=理想guard余量。
11. B_i=sum_j |g_ij*e_j|，另报告 ||g_i||_1*||e||_infty，二者均只覆盖实际字值舍入。
12. 根方向要求 g0·s>0；精确记录相对 t*V_LP 的损失及恒等式，不以小数或容差代替判断。
13. 初始条件、非有限字值、邻点舍入证书、修正上限或任一门失败均保留；不偷偷换参数或补做新的候选。
14. 即便24项中的某项失败，仍报告其他预定项；若输入证书失败，对该种子的8项记录 INPUT_CERTIFICATE_REJECTED。
15. 实验门另由 root 冻结：从同一基准按 k 顺序择首个实际根CE严格改善、质量非降、像素误差非升且1/4 Armijo通过者；全拒合法。
16. Armijo用实际保存偏移的参考预测 g0·s；根CE保守改善量可取 new_lower-old_upper。保存g不是q+梯度。
17. 不保证有限八步成功；三均值门不推出逐点、总体或动态全局最优性。

## 资源、证据和停止条件

本次仅一次64维×三种子×八步的确定性有理数/字值核验。
宿主执行限单 CPU 的100%配额、256 MiB、120秒；程序另有100秒单调墙钟看门限。
输入字节上限512 KiB、输出上限8 MiB；解析与序列化超限均报错，保留终态与已有日志，不重放。
分数输入和所报告中间/结果分数采用8192-bit上限；未观察的Python内部临时整数峰值不作声称。
记录每种子准备、每项代数核验及总过程的墙钟、进程CPU、max RSS；明确计时范围。
写入只发生在独立 interior_guard_patch_v1 子目录；H固定key只启动一次，UNKNOWN立即停止该步。
归档仅打包实际产物；manifest同时给 SHA256、字节数及行数，原payload只读核对。
