# 纯张量双接触算子：真实 Colab T4 / FP64 资格检查

## 本次结论

新请求 `hcsn-contact-tensor-gpu-20261214-v1` 实际在 Tesla T4 上执行，
[原始结果](contact_tensor_gpu_result.json)的五项检查全部通过。
该请求已经完成官方 collect，最终 inspect 为 **COLLECTED**，
release effect 为 **confirmed**，资源 receipt 的 phase 为 **released**。
这与 [原请求的远端缺席退役](CLOUD_RECONCILIATION_ZH.md)是两个独立事实。

通过的是已固定源码、已声明参数盒内的 FP64 数值/一阶反传检查。
这首次为该纯张量 contact 内核提供了真实 CUDA 证据；不改写旧 CPU 结果，
也不把前一天未执行的 Hermite-table contact 实验改成成功。

## 固定来源与执行身份

| 项目 | 身份 |
|---|---|
| 内核基准提交 | `2227fe33e952be8f7e84c045aeab1e7879823edc` |
| 内核路径 | `tools/hcsn/native_contact_20261213/tensor_kernel.py` |
| 内核 SHA-256 | `46299907b5e98541b8763048ef8c10fcb6e50cbe32c8e4f6444c1ba9ddc3b8d3` |
| 冻结单文件 harness | [contact_tensor_gpu_qualification.py](contact_tensor_gpu_qualification.py) |
| harness SHA-256 | `242585d6e2c94042412045f1df39504619a95e089f56b2e2c4fddb451cec4a14` |
| router request digest | `b4940b94c1b3525625d39174dcdf110c7aaf7259637cc8ca26fce8b39eef1015` |
| provider request / provision key | `hc-e48e069750f61ae66d0cfa08c667f787c39b0bc0` |
| adapter job | `4ccbb683-85f4-4d6e-ab0f-f489faabfb45` |
| bound profile hash | `581383077205ec500787126b247431c035ac2e8851f1a0671b493773e157fd2c` |
| 原始结果字节数 / SHA-256 | 7257 / `e26f526c7db3cca538524d8d6462e6918f80ab4b479a34751a483f21debb9c30` |

harness 内嵌原内核的完整、未经修改字节，并在执行前复核内核摘要。
没有另写一个更简单的 CUDA 近似模型替换被审计实现。
完整身份链与原始 CLI 步骤见 [执行回执](colab_tensor_gpu_20261214.receipt.json)。

## 数值设计与结果

输入顺序为 `r, delta, tax, coupon, principal, sigma, liquidity, maturity, x`，
其中 `x=log(V/B)`；输出为 `B, alpha, A=E/B, R=1-M/M_infinity`。
检查包括全部 256 个物理参数角点和 64 个固定种子的内部点，
每个参数点取八个 log-margin，总共 2560 个输入，完整 Jacobian 形状为
`[2560,4,9]`。角点与内部点是有限采样，不能称为遍历连续参数盒。

缩放误差定义为 `max(abs(actual-reference)/(1+abs(reference)))`。
下表的阈值在提交前已写入冻结 harness，没有看到结果后放宽。

| 检查 | 实际结果 | 预先固定阈值 |
|---|---|---|
| CPU/CUDA 前向 | 最大绝对误差 3.553e-14；缩放误差 7.718e-16 | 缩放误差 ≤ 2e-10 |
| CPU/CUDA 全部 4×9 一阶导数 | 最大绝对误差 6.821e-13；缩放误差 1.490e-14 | 缩放误差 ≤ 5e-9 |
| 固定 V 时内生 B 的完整参数链导数，24 点 | 导数最大绝对误差 6.821e-13；缩放误差 1.232e-14 | 缩放误差 ≤ 5e-9 |
| 九坐标 CUDA autodiff 对前向中心差分，12 点 | 最大绝对误差 2.205e-9；缩放误差 1.882e-9 | 缩放误差 ≤ 3e-6 |
| 接触点解析一阶恒等式，320 点 | 最大绝对误差 1.110e-16 | ≤ 2e-12 |
| 左右一阶极限，320 点/侧 | ε=1e-7 时最大 Jacobian 缩放差 7.241e-7 | ≤ 1e-4 |

第一、第二行属于同一个 CPU/CUDA 组合检查，因此原始结果总计五项检查。
中心差分使用物理参数盒宽度和状态尺度 0.1 对坐标归一化，
归一化扰动为 1e-5，并避开接触点。它独立核对 autodiff，
但使用同一前向实现，不能替代原论文方程或独立定价 oracle 的验证。

接触点核对了 `A(0)=0`、`dA/dx(0)=0`、
`dR/dx(0)=R(0)-1`，以及 B、alpha 对 x 的零导数。
左右极限使用 ε=1e-4、1e-5、1e-6、1e-7；完整历史保留在原始结果。
一般情况下接触点二阶导数并不存在，本实验没有宣称 Hessian 连续。

## 实际适用域与设备

| 参数 | 下界 | 上界 |
|---|---:|---:|
| r | 0.0795 | 0.0805 |
| delta | 0.0198 | 0.0202 |
| tax | 0.268 | 0.272 |
| coupon | 6.36 | 6.42 |
| principal | 61.5 | 61.86 |
| sigma | 0.228 | 0.232 |
| liquidity | 0.0345 | 0.0355 |
| maturity | 0.995 | 1.005 |

内核允许 x∈[-0.1,0.3]；本次八点为
-0.099、-0.03、-1e-7、0、1e-7、0.03、0.15、0.299。
数值积分仍使用原实现的 16 点 Gauss–Legendre 规则。
内核的严格数据相关 guards 在 CUDA 上会同步；未验证 graph capture 或编译优化。

实际设备为 Tesla T4，compute capability 7.5，40 个 SM，显存 15637086208 bytes；
Python 3.13.18，PyTorch 2.14.1+cu130，CUDA runtime 13.0。
脚本 elapsed 为 12.1246 秒，peak CUDA allocated 为 41847808 bytes。
elapsed 包括导入、CPU 对照和 GPU 检查，不是单独 kernel 延迟或训练吞吐。

## 云端执行、取回与释放

分配前指定账号别名 qiqian 的 active_runtime_count=0；只使用该账号。
runtime_submit_attempts=1、kernel_submit_attempts=1、科学 submit_attempts=1。
bind 回执确认 owned_runtime=true、owned_kernel=true。
原始科学结果、stdout、stderr 均按 manifest 的大小和 SHA-256 取回核对。

科学任务本身 succeeded / cloud_execution_stopped=true。
第一次执行控制器在其后的只读 inspect 等待 80 秒超时，因此控制器 exit=1；
这一控制错误保存在 `colab_tensor_execute_20261214.stderr.txt`，
没有据此重交科学任务或修改原结果。
同一 request 的后续 inspect/collect/inspect 成功，UTC 05:30:14.188347
最终确认 COLLECTED；release_submit_attempts=1，phase=released。
完整步骤见 `colab_tensor_{stage_plan,execute,collect}_20261214.jsonl`。

## 已闭合与仍需独立证据的事项

本次闭合了“该固定纯张量 contact 实现尚无真实 CUDA 前向和完整一阶反传证据”
以及本次资源回收问题。旧请求也已另行确认远端缺席并退役。

FP32、其他参数域、二阶可微、离散事件梯度、长序列训练稳定性、实际任务质量、
训练速度或能耗优势、多模态扩展以及 HIA GPU 后端仍不在本次结论内。
CPU 与 CUDA 的一致性也不能证明该金融类比已经成为更好的神经元模型。
下一阶段应复用同一身份与取回合同，对独立任务做公平基线比较。
