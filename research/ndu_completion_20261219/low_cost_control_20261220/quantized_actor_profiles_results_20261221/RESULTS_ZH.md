# 18个冻结actor的整数格式准备结果

唯一weight-only preparation成功：2026-12-21 08:15:43–08:15:50 UTC，exit0，外层实测6.953646651秒，未超时。18个既有actor全部生成profile，仅解码各自weight/bias共36个参数数组；源码、旧部署源、参数资产共33项及SOURCE_FREEZE前后身份相同。没有读取样本、targets或开展模型推理、训练、HIA编译与原生调用。

五源和freeze先发布于`7ac4d01038d0f81c6080cb95c81b1cb46d595148`。freeze SHA256为`f8e58cbabc520449f72fd6a668017a11beb2bb096c6a01310c19623cb6f7b1f6`；原prepare manifest SHA256为`2f55ad79e5ee1e7c11560d33c258198a2874728923061e29775c745928b20aba`。Python 3.12.16、NumPy 2.3.5与预声明环境相符。

## 格式结果与数学范围

每个actor独立考虑预声明的155个(s,t)，共同输入尺度2^s、权重尺度2^t，三个动作共同分母D=2^(s+t)。bias直接按D舍入。候选只由冻结权重、公共域和精确有理数误差决定，不使用任何样本、收益或回退率来选择格式。

| actor组 | 实际s | 实际t | 可行格式数 | 三列最大误差上界的跨seed范围 |
|---|---:|---:|---:|---:|
| raw confidence | 24 | 29 | 149 | 1.336978e−6–1.699852e−6 |
| raw state | 24 | 28 | 147 | 1.510425e−6–2.680558e−6 |
| raw blind | 20 | 30 | 143 | 1.639268e−6–1.736883e−6 |
| pre confidence | 24 | 23 | 134 | 2.148268e−5–4.673086e−5 |
| pre state | 20或24 | 27或23 | 134 | 3.621209e−5–4.823829e−5 |
| pre blind | 20 | 28 | 137 | 8.128622e−6–9.205655e−6 |

表中十进制只是显示摘要，完整三列有理数误差、全部整数系数/bias、严格逐对阈值和容量界都在原profile。18个actor均满足逐列`abs(c)+sum(Q*abs(A))<=2^62−1`；最大的已选界为4,491,035,971,762,233,936。实际输入整数范围远大于先前小域合成核，因此它的有限功能检查不能替代本批真实常量资格。

动作条件仍是`gap>=floor(D*(Ea+Ek))+1`。它充分保证精确实数线性argmax，未证明旧F64点积/softmax的全输入一致性。prepare成功也没有观察任何动作margin或通过率，不能据误差数值推断全部状态走native快路。

## 原件与复核方式

`profiles.tar.xz`逐字节包含18个profile及原STARTED/MANIFEST，共20个成员，66,696 bytes，SHA256为`574d8d4bd7f7c18bae27bcc17cee776a474aa5cc69f5e36d42a8f7f7c51f5ef0`。每个压缩成员已回读并与原件逐字节核对，所有原件保持不变。制作归档只整理已有结果，没有再次prepare或执行模型。

`PREPARATION_MANIFEST.json`是原manifest的无修改副本，`EXECUTION_PUBLIC.json`保留实际起止、退出码、费用、前后身份和私有完整执行收据摘要；只省去本地主机命令与路径字段。`PROFILE_SUMMARY.json`报告全部18个profile，精确误差保留为分子/分母字符串。所有文件由MANIFEST及随后独立审阅清单分别绑定。

下一阶段仍需真实HIA常量codegen、profile/ELF/loader绑定、原生整数箱与拒绝资格，以及新的576责任合同下的单路径运行。当前结果没有关闭这些事项，也没有新增速度、质量、NDU收益或全部策略等价结论。
