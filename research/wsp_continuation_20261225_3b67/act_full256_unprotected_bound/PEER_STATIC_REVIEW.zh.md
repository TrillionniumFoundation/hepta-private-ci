# 全 256 维独立坐标核验与无 PRICE 必要界：静态互审

本次只读 SOURCE.py、PROOF.zh.md、PROTOCOL.json；没有执行源程序，没有求解、分解、重算输入或调用模型。

审核身份：

- SOURCE.py，15191 B，958d03207c833dec6475f9732f31f8e5b5c0962b3fd08cc90b4860918dbd1d3c。
- PROOF.zh.md，3935 B，f595c6f4b01bf8c8062f9828980e8f88c2c6457a7655487cb6bd93f525ea7c46。
- PROTOCOL.json，3807 B，3dd18fbf56f7ddbb7f45ee38f59b2522bc82bb53a459ea422fae4f13a51df95c。

## 结论

未发现阻断唯一一次冻结执行的数学或实现问题。

1. 原整数 PRICE Gram 与 42 个 RHS 由原 K 独立重建，GZ=D RHS 残差使用保存解但未把保存 D 自称重新求得的行列式。G 的非奇异性明确继承已绑定的独立原始 F32/mod-prime 证据。
2. 原坐标投影 r=D K−P0^T Z 的 1280 个 PRICE 正交式以及 M_ij=s_i s_j(r_i·r_j)/D² 的 1600 个内积尺度正确，不复用原 cross-Gram Schur 推导作为核验值。
3. 两参考的 PRICE 位移分母包含 D 与各 RHS 的共同分母；中心、C=E+||d||²/2、原参考 N 与旧半径 L²N 保持独立。原 saved rounded base logits 仍为截距，没有重新解释为实数 W h+b。
4. 无 PRICE 闭区间单行精确最小值 E+dist²/(2||h||²) 正确。与 PRICE 条件下最小值逐行比较方向正确。这里只形成多行任务的必要下界，没有构造候选或宣称共同分类充分。
5. raw ACT 的弱门、ESC 的严格上门，理想 v2 外区间和原 OOD 覆盖边界均与原方案一致。最近闭端点等于严格上门时，预算恰等于下确界也不能接受；包括距离为零时。原错误身份来自保存的原 raw/recommendation，不从新界重新定义。
6. 80-bit isqrt 是向外有理包围，旧相对预算保持原 binary64 0.005 的精确值。M 对原行范数的比率与其平方根分别标为平方范数/幅度保留比。
7. 61 成员 ZIP、逐成员身份、原 source/protocol、12 项旧 after 门、当前输入前后门与资源 readback 都在完成合同内。科学源码不导入模型、原科学求解器或生成新参数。

## 故障保存边界

当前逐行 unprotected/ratio 文件在全部循环完成后写出。异常时 RESULT 保留计数、已完成的任务汇总及错误；未完成循环中已在内存计算的逐行值不会全部自动持久化。因此失败结果不得表述为“全部已算逐行值均保留”。这不改变完整成功运行的证书内容。资源请求或 readback 也不由本次静审证明实际 cgroup enforcement。

审核者：methodology 子代理。此报告是静审，不替代实际终态和结果原字节核验。

