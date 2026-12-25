# Fourier 原始数组独立只读核验

本片读取 commit `1449b6fe1fe9b5497fbf9b1e7d96af7dad158486` 的唯一首次资格原件。原科学结果、完整 ZIP、所有 u/du/adjoint 数组及数值门不作修改。当前仅源代码候选，尚未执行本 reader。

## 核验层次

1. 固定完整 ZIP 的 SHA256、字节数与 723 项目录；逐项 CRC、722 项 payload SHA/长度和原落盘字节一致；核原 16 成员 source closure、完整 commit、原环境与实际 CPU/AS/FSIZE。
2. 56 组 u、8 组 du、20 组 adjoint 的 little-endian F64 字数、全部已完成层数、状态文件 SHA、原 JSON/二进制梯度端点一致。读取含符号零的原数值字，未将 signed reconstruction weights 当概率。
3. 每一层局部残差均使用两张已经保留的相邻数组；不会用本次算出的层代替下一层输入。反向核验也使用已经保留的全部 cotangent 层，另由其进行局部 channel 求和。它不会重新调用 forward/reverse，或生成第二条科学轨迹。
4. 对已经保存的 Fourier 项和导数项进行复数乘积/求和及原标量归约；不重生成特征值幂、傅里叶相位、Brownian path 或解析解。原科学 reference 的正确性仍依托已发表推导及原四层比较，不能将本 reader 描述成另一套新 reference solver。
5. 原 24 项 FD 从已保存的正负结果重算差商，原 144 项遗漏见证逐项关联同一份 FD。原科学阈值完全沿用。另核 18 次先验拒绝未进入主 kernel、三个 fake-writer 原返回、实际日志和全部已付工作。

为核验保存归约，reader 会进行普通 F64 算术、`fsum`、标量 `log`、running-factor 的 `exp` 和参考 reward Jacobian 的两个局部 `tanh`。这些是原件只读核验工作，不计作新增科学 forward/reverse/reference/FD，也不被隐去运行成本。

## 解释边界

- 原科学例限于有界周期终端、常系数、固定光滑参数、`rho=kappa=0`。此核验不扩大其范围。
- 核验重复保存公式的算术关系，并要求相同 Python executable/version。它不能证明 libm 的严格实数误差界，也不能证明一般 BSDE 求解器正确性。
- 原 external moment 约束阈值固定为 1。已保存的不满足约束结论会原样保留，不作为本 reader 的失败条件，不调参、不训练。
- 同一首次运行的 CRC/SHA 与层内一致性只是证据链核验；不得称为第二次独立科学实验。

## 执行接口

完整 source manifest 审阅和发布之后，只能执行一次：

```
/usr/bin/python3 readback.py \
  --expected-manifest <this reader manifest SHA256> \
  --reader-commit <actual full published commit> \
  --archive <frozen first_qualification_q1.original.zip> \
  --original-root <frozen first_qualification_q1 directory> \
  --output <new separate first_readback_q1 directory>
```

由正常 h 请求施加 `nice15 / CPUQuota100 / MemoryMax1GiB / timeout90s`。实际 reader 设置 CPU 30/35 秒、AS 768MiB、FSIZE 8MiB 并读回；源准入后开始 50 秒协作期限。输出上限 2MiB。失败保持原件不变，保留 reader 已写前缀、标准输出/错误和首次异常，不自动重试。启动科学源、安装依赖、读取新数据与新训练均不在本合同内。
