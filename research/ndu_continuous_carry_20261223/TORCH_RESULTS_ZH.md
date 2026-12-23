# 持续状态 Torch 接线：首次三组 Colab 结果

固定源码 [6afe18a5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6afe18a573d9441f52302c67b4af50aa99ddd4d6) 已在现有 HeptaRuntime Colab CPU 环境执行一次。三组全部通过；四份完整记录中的457个数组字段已回读检查，443个被比较梯度坐标与保留的参考VJP的最大绝对差为 **0**。

## 已执行的连接

| 组 | 实际核对 | 结果 |
|---|---|---|
| 单反馈步 | 全部16个物理状态、持续输入，以及旧状态、反馈、28个动力学参数和45个投影参数的VJP | PASS |
| 连续两反馈步 | 第二步使用第一步完整端点，反向传到第一步；共享body/projection参数贡献相加 | PASS |
| 零物理步与F32读出 | 完整F64状态字节恒等，反馈/参数梯度为零，原生F64→F32 cast的反向约定 | PASS |

这是Torch与已核物理VJP之间的接线验证。NumPy参考VJP已有另外12个方向的有限差分检查；本次没有把这些检查重复执行，也没有将参考VJP与自身相等解释为又一次独立物理证明。三个Torch案例没有增加新的有限差分方向。

实际前向的transition由autograd上下文持有，反向沿原轨迹计算；写盘原件保留NumPy完整基准轨迹及实际Torch输入、中间量、输出和梯度字节。记录没有另行序列化Torch内部ctx对象。

## 环境、完成和资源

同一科学进程实际导入：Python3.13.18、Torch2.14.1+cpu、NumPy2.4.6、SciPy1.16.3、mpmath1.3.0。Torch计算线程与interop线程均实测为1。staging/import/check/postcheck合计 **3.0213876520001577秒**，未用于推断训练速度。

唯一请求 `hcsn-continuous-carry-torch-checks-54bd-v1`，实际科学exit0、submit_attempts=1、执行已停止。完整provider stdout378字节、stderr0；四件原始产物及日志共247,279字节，两个保留位置逐字节一致。普通collect实际exit0，router为 **COLLECTED**，所属runtime和kernel均已释放，release_submit_attempts=1。

科学原ZIP：246,481字节，SHA-256 `12ee42263d815b5c460b544b1044a913f0c60bd8b4f3ecc51e601da7ad7011ad`。50成员合计696,965原始字节已完整核对，18份嵌入来源及ENTRY共19份源码前后身份一致。

完整操作原件包：643,580字节，SHA-256 `1887e445e764b620047206f5b37ed99ecc2994d8d941629d97c6faae13cc33f7`，31成员/1,056,819原始字节，已核命名空间、CRC、SHA并分别保全。普通collect原stdout12,217字节，SHA-256 `25f4bdf0ce2558aee494af7a14fa316a3449595aef8aed1aa8ced9d50ff3e040`。

## 原件读取过程中的一处修正

首次只读reader把两步共享投影bias的期望值一律当成array字典；原pack对两个0D NumPy值的和合法保存为JSON F64 scalar，导致reader退出1。首次异常、源和输出均已保留。reader后继只补充该scalar表示并独立核对其两个原始raw summands；科学源码、四份记录和容差保持不变，三个科学案例没有重跑。

这一差别在公开汇总中明确记录：科学首次通过，原件读取器有一次表示解析修正。原读取回执16,556字节，SHA-256 `6ace8e289772967b8b9de269a5a4261aeae05b02eefd5e8748248ecefe821a9a`；首次reader失败回执20,633字节，SHA-256 `c6756b201b1b0841a37ec1aeec9bf25ba490d598f8dbd4a16f1260cb601329e5`。

## 对下一项实现的作用

现在可以把旧状态、公开反馈、非零输入耦合和共享参数接入同一Torch一阶训练图。接下来要在实际生成器中保留F64物理态、让文本/图像/音频/视频头分别读取它，并用正确的递归NDU返回cotangent。现有旧模型的MLP advance、F32 public-state键和真实离散codec不能仅靠导入本桥就完成替换。

本次没有更新模型权重、读取自然数据或测量NDU/条件匹配收益。原先文档与manifest里的SOURCE_ONLY时点保持原字节，实际完成状态由本结果及原件汇总给出。
