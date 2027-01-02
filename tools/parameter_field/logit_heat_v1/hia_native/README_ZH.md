# HIA 原生读出：实际结果与成本
日期：2027-01-02。独立研究 checkout 实际编译并调用限定的 binary64 SSE2 GEMM profile，未修改安装环境。
原始 1,797 行 digits Q24 gate 的 8 个有效特征填充至 128；原系数先明确保存为 F32，再精确提升为 F64。系数转换最大绝对误差 4.02755e-7，gate 无损。任意 F64 优化器值不属于该输入域。

## 实际执行

899 个两行调用覆盖全部数据与一行零填充，三轮加三控制共 2,700 次原生调用。143,840 输出字节与独立固定顺序 Python 和本次 NumPy 完全一致。错误 N 和非 F32 精确提升操作数分别返回 1、2，输出缓冲区不变。训练/测试正确数保持 1,037/1,347 和 347/450。

原生库 SHA256 为 fb9a4d7078c8d34c856ebc77698e45b1e7009bdd62221ce80b66697cc7c1599e。准备、编译、独立重新构建验证和测量耗时 0.6780 秒，未含远端调度和采集。

## 性能口径

原生每轮 0.043923–0.044094 秒，含 899 次 Python-to-C 调用、状态检查和原生输入检查。固定顺序 Python 为 0.042176 秒。NumPy 对同样填充的 1,798×128 输入执行一次整矩阵调用，为 0.00060455 秒。批量 API 边界不同，未单独测纯原生内核；8 维填充到 128 也带来冗余。

这次消费路径没有显示加速。不能由此宣称 HIA 普遍快于 BLAS，也不能把不同批量路径的时间当作纯指令速度比。结果支持限定域的实际执行与字节一致性；完整训练、exp、Gaussian、Cholesky、任意 F64 迭代和物理多节点收益仍需分别实现和测量。

## 原始证据

hia_native_v2_evidence.tar.gz 为 535,343 字节，SHA256 5abc1e7ae0ccc739793205e2af1286e1196bc67ebbe4f07e3c84f056cb25beb5。包含冻结驱动、输入、协议、Core、object/shared ELF、构建/独立验证回执及逐值观测。

基础 Hepta commit：11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc。可选 profile patch SHA256：9f63ff6018c58ec0dd36e094f5b3de381ce447b48bcd8028c5eb641651e26803。补丁和安装合同位于 hepta-papers 的 research/pft-r17-risk-boundary-20261228-ed55 分支 research/pft_fbsde_hepta/r17_risk_boundary_20261228/hia/hardware_binary64_gemm_v1/integration_v1/。

首次驱动因缺 threadpoolctl 在 admission 阶段退出，原生调用为零。成功轮改用进程启动环境控制 BLAS 线程并检查实际线程数，未安装依赖；原始成功/失败回执均保留。
