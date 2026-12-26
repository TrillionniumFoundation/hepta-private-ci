# 两 owner 共同乘子协议：独立静态审阅

仅覆盖最终源码、协议、证明及分析器；未执行真实两 owner 数值求解，未读取第三面板或实际模型数组，不预判物理运行结果。

固定 disjoint cells 的 q/s/alpha，目标 E=sum a_i²/(2q_i)，约束 F=sum softplus(s_i-a_i)<=alpha。各 owner 对同一 lambda>=0 解 a_i/q_i=lambda sigma(s_i-a_i)，局部 loss 归约即完整 F。rog 偶数 17 项、ai395 奇数 16 项，分区完整互斥。任意预分配独立 local loss budgets 一般增加约束；只有共同全局乘子条件满足时才恢复原全局最优。

最终证明明确 Hessian(E+lambda F)>=diag(1/q)，残差强凸下界方向正确。固定每 cell 80 步、每轮 65 点/64 区间共 8 轮加最终一次，共 9 逻辑轮、18 物理 owner 进程、521 个全局 lambda、1375440 个标量二分步。固定 [0,1] 若不能包住边界就拒绝；无静默扩大或重试。理想区间宽 2^-48，实际宽及残差另外验收。F64 exp/log 与归约不是严格实数区间证明。

controller 对两个 host 发送相同 hex lambda；检查 owner、cell IDs、轮次及返回身份。稳定幂等键避免未知 job 被重新求解。超时、缺日志、身份/数值失败均保留。调用和资源成本有记录；payload 字节不被称为网络 wire bytes 或纯 RTT。

最终 analyze.py 验证原始请求字节 SHA、冻结 q/s/alpha、完整 lambda 网格、source/protocol 身份；从最终完整 33 个系数重新计算 F/E/驻点，严格检查保存 F64 的 F<=alpha。中央参考同样绑定输入并重算。中央与分布式的数值容差不是逐位等同或精确实数最优性证明。

未发现阻止所列版本冻结的数学、分区或接口实错。此结论限于固定 33-cell 凸系数问题；不保证权重识别、动态 cell bank 一致性、隐私、全网络训练加速。真实耗时与通过状态需物理运行终态另评。

## 最终身份

- SOURCE_MANIFEST.json: 25ddf4dc06d92c6e6e8acff006d7af4a283acda38fd79457ecb82ef3dfaab792
- shared_dual.py: 12358936ef55f74e8288a1a3b7ceb35be7197c2223138ca83cf920b9ed3447ad
- controller.js: b3afb143e5f2170bb2cd0ca501098492a9261e085cbdec2a3dcb1fb778fef778
- PROTOCOL.json: 34fc4404bce3724c6d040f8743ea505e90e935c4772d1d61453f0aa9f15faa1e
- PROOF_ZH.md: 6b909d5c9cd5b8bda254e31748abc7a8b1743798389d272bdc99c199b7458a16
- analyze.py: 3c7462865a95abc09be2d0da2a2d2f61264dd3e5e4df26b4193467030c3782dd
- INPUTS.json: 4143311add2d7c0fe5d2edc9bcb9421f1fb6853fb971b4ad51924c299e0189d8

未改上述文件，也未重跑其合成检查。
