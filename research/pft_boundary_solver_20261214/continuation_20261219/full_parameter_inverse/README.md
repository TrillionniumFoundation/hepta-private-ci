# 完整参数场的局部逆动作：固定两维观测实验

这是已完成真实模型执行的注册实现。它连接一般参数场局部逆问题的推导与一次可审计的完整参数实验，复用已冻结 calibration_forward 的原样 CPU loader、模型／配置和两份已曝光 calibration 输入。旧冻结源码保持原字节。

## 当前执行状态

[原完整结果审阅](RESULT_REVIEW_ZH.md)记录了 Pythia 的76个参数张量、14,067,712个参数条目及225,083,392字节的完整两行F64 Jacobian。两次 reverse VJP、六个预注册候选和14次 canonical 模型前向均已完成；六臂安装、恢复与输出账户通过145项只读记录一致性检查。该检查复核已有原件，没有再次运行模型。全参数参与和有限目标的局部动作已经有真实执行证据，历史权重恢复及一般训练效率仍未成立。

原结果的父观测与候选使用不同执行模式，不能将全部实测剩余项直接称为纯 Taylor 余项。后续[模式与方向导数诊断](precision_diagnostic/ACTUAL_RESULT_REVIEW_ZH.md)已完成18次普通前向和一次真实JVP；[固定J纠正实验](frozen_j_correction/actual_v1/ACTUAL_RESULT.md)的三组共36点均未达到原绝对残差L2≤1e−6门限。这些后续结果及失败终态分别保留，不能由“流程完成”推论非线性目标已经解出。

## 固定问题与两种动作

只用 adaptation_calibration 的第0、1行真实标签，定义二维观测 F(θ)。完整 GPTNeoXForCausalLM 以 F32 计算128 token 上下文的最后位置全50,304词表 logits；将 logits 转为 F64 后，用 Torch log_softmax 取真实标签的 log-probability。保护面板固定为 protection_calibration 前16行，仅作实际变化测量，不对本次全参数动作施加硬保护约束。

每个 canonical named parameter 都开启自动微分，包括输入 embedding、全部 backbone、归一化参数和完整输出头。输出各做一次 torch.autograd.grad，一共两次 reverse-mode 遍历。返回的 F32 导数逐参数提升到 F64，并在 F64 中累加

\[
K=JJ^T=\sum_pJ_pJ_p^T.
\]

不是只提取输出头。未连接的参数梯度显式填零并列出；正常连接但部分词元未出现而得到的零条目仍保留。共享同一参数对象的别名列入记录，按实际独立参数对象只计算一次；不同参数对象共享存储则拒绝，以免重复计量坐标。

度量固定为所有参数条目的 Q=I。对 ε∈{0.001,0.01,0.05}，目标增量固定为 r=(ε,ε)，按该顺序比较：

\[
\delta_{\rm inverse}=J^TK^{-1}r,
\qquad
\delta_{\rm gradient}=sJ^Tr,
\qquad
s=\frac{r^TKr}{r^TK^2r}.
\]

实现以 solve 求系数，不显式求逆。第二个系数是最小化 \(\|sKr-r\|_2^2\) 的单步标量解。它的缩放只来自同一线性化，未查看候选真实输出，也没有后续调参。

inverse 分支要求 K 的数值秩为2：特征值阈值是最大特征值的1e−10；另外条件数不得超过1e8。没有 ridge、伪逆或重新选取观测。gradient 分支独立检查分母为正且有限、分子非负且有限以及缩放有限；即使 inverse 被秩／条件门限拒绝，预注册的有效 gradient 分支仍可作为单独结果测量，不会被替换称为 inverse。

每个目标 F(parent)+r 必须有限且各项严格小于0。这是有限 log-probability 的必要条件，不保证两条非线性目标可以共同达到。失败时保留原样的拒绝记录，不替换行、标签或 ε。

## 安装、实测残差和恢复

三组 ε、两种方法的六个候选都从同一个父模型独立安装。每个参数块执行 F64(parent_F32)+delta_F64，再一次存成 F32；逐参数检查安装后所有字与预期一致。不同候选之间不累计增量。

记实际有效参数增量为 δ_eff，安装误差 e=δ_eff−δ。报告明确区分：

\[
F(\theta_0+\delta_{\rm eff})-F(\theta_0)-r
=\underbrace{(J\delta-r)}_{\text{线性拟合误差}}
+\underbrace{Je}_{\text{安装误差的线性影响}}
+\underbrace{[F(\theta_0+\delta_{\rm eff})-F(\theta_0)-J\delta_{\rm eff}]}_{\text{实测剩余项}}.
\]

所有三个向量、范数及分解舍入差都保存。实测剩余项含非线性效应及前向／自动微分的数值误差；其与参数范数平方的比值只是这一个点的描述量。它不是整个球上的 Hessian 上界，也没有提供 ε_J 的认证上界。

每个候选实际重新执行完整模型，不复用缓存 hidden。保护16行报告全词表 logits、真实标签 NLL、双向 KL、top1 改变和父胜者 margin；这些都来自已经曝光的 calibration。

完整快照保存所有 named_parameters 和 named_buffers，包括不进入 state_dict 的 nonpersistent buffers。finally 恢复并逐字节核对参数／buffers、参数 requires_grad 与空 gradient slots、各模块原始 evaluation 标志；再核对整体 SHA。部分安装溢出、候选 forward 抛异常、梯度失败、产物写入失败都会经过恢复。实验结束还使用原 runtime 的完整 parameter_sha 再核对父模型，并重读所有输入／源码 SHA。

存储字变化数与数值变化数分别报告，避免把 signed-zero 字差或舍入后消失的增量混为一谈。还给出总参数数、改变的参数张量数、head／backbone 的改变字数、ideal/effective 范数和安装误差。

## 资源和费用

全部分支准入时，实验自身有14次 canonical 完整模型 forward：父保护一次、构造两维观测图一次、六个候选各两次。共126个 prompt、16,128次输入 token 访问；此外原 loader 有两次 backbone probe，32次输入 token 访问，其中一次是完整 canonical model，一次是 backbone 加 head parity 路径。实际 started/completed 次数、逐阶段时间及两次 autograd 遍历单独记录，拒绝或异常时不会用预算数冒充实际完成数。

两种方法共享同一个完整 J 的构造费用。每个候选还单列系数计算、安装、完整 forward、恢复和产物读回的 CPU／墙钟费用。仅计算 Jᵀr 的常规梯度本可使用一次加权 VJP，不必存完整 J；本次共享 J 的对照不能被表述成标准多步 BP 训练速度比较。

每个参数条目需要16 bytes 存两个 F64 Jacobian 坐标，父快照另需通常4 bytes；模型、图、F32 反传结果与临时数组还有额外内存。保存每个原始 F64 Jacobian 块以支持复查，不把2×2 Gram 的大小误作 Jacobian 构建费用。实际进程峰值 RSS 使用平台 getrusage，在 Linux 将 KiB 换算为 bytes，在 macOS 直接取 bytes；不支持的平台明确为空。它是进程全生命周期峰值，包含库和 loader，不是精确的数组分配账本。

建议调度上限为8 GiB RAM、至少512 MiB可用输出空间和900秒。代码不自行创建后台任务或自动重试，真实调度由主审执行。

## 源码准入和启动

使用新的字节码为空的 bundle，保留两个兄弟目录：full_parameter_inverse 与 calibration_forward。SOURCE_FREEZE 的11个条目包括本次六个源码／协议文件，以及原样的五个 forward 源码／协议／manifest 文件。README、测试和本地验证记录不在执行 manifest 中。

标准库 launcher 在模型子解释器启动之前核对外部给定 manifest SHA、全部条目 SHA、文件集合及无旧字节码目录，写 SOURCE_ADMISSION.json。然后用同一 Python 启动新子进程，固定四个 CPU 线程、offline 模型加载和不写字节码。子进程重新校验相同准入记录，按刚核对的源码字节编译 helper 和原 worker，不读旧 pyc。

必须使用已验证包含 Torch 2.13.0+cpu 与 Transformers 4.57.3 的解释器。与旧 ROCm 环境的数值资格不互相转移。入口示例中的 manifest SHA 从最终冻结文件取值，不是从运行结果选出：

```sh
"$FULL_PARAM_PYTHON" -B "$FULL_PARAM_BUNDLE/full_parameter_inverse/launch_registered.py" \
  --source-manifest-sha256 "$FULL_PARAM_MANIFEST_SHA256" \
  --model "$FULL_PARAM_PARENT_MODEL" \
  --config "$FULL_PARAM_PARENT_CONFIG" \
  --inputs "$FULL_PARAM_CALIBRATION_INPUTS" \
  --out "$FULL_PARAM_NEW_OUTPUT"
```

模型、配置、INPUT_MANIFEST 及两份 calibration NPZ 的 SHA 全部沿用原 forward 协议。只打开这两份已曝光 calibration NPZ；不读取旧 FINAL 文件或其结果，也不载入旧训练候选来初始化本次全参数动作。

## 产物和状态

- SOURCE_ADMISSION.json 与 LAUNCH_RESULT.json：启动前身份核对、子进程退出状态及完整 launcher 墙钟。
- JACOBIAN_BLOCKS/*.npy 与 JACOBIAN.json：逐参数完整 F64 导数、原始文件及数组 SHA、2×2贡献和 Gram 准入。
- PARENT_OBSERVATIONS.npz：固定行上下文／标签、完整父 logits、观测、保护指标和 K。
- 每个 ε/method 的 JSON 与 OBSERVATIONS.npz：系数、目标、实际 logits／log-probability、安装与恢复记录、残差分解、保护变化、费用。
- FULL_PARAMETER_INVERSE_RESULT.json：完整注册流程结果。complete=true 允许存在被明确拒绝的候选；另用 all_registered_arms_evaluated 标明六个候选是否都实际评价。
- FAILED.json：异常阶段、调用计数、已有文件与恢复状态。文件存在本身不证明中断产物完成读回；没有恢复成功就没有有效完成结果。

全部候选均如实报告，不做胜者选择。J 与固定父模型足以按所存系数重建候选；不另存六份完整模型 checkpoint。所有梯度块和观测产物都有写后读回核对。

## 实现阶段的本地验证范围

实现阶段的本地环境没有 Torch／Transformers。当时测试包含独立 NumPy dense 最小二乘对照、非线性观测残差分解，以及模拟 tensor/autograd 的控制流程，不能冒充真实 Torch API 或 Pythia 前向的执行证据。Mock 明确检查两次 autograd 调用收到全部参数、unused slot、partial-install 异常、buffers 与元数据恢复、六个固定分支、目标拒绝不重选、产物回读和前置源码准入。

后续真实 Torch／原模型运行及其证据范围见上方“当前执行状态”和链接的原结果审阅。API语义参照 [PyTorch autograd.grad 官方文档](https://docs.pytorch.org/docs/stable/generated/torch.autograd.grad) 和 [Module 的 named_parameters／named_buffers 官方文档](https://docs.pytorch.org/docs/stable/generated/torch.nn.Module)；可运行版本由实际入口的严格版本检查固定。

本次实验不恢复历史权重，不证明整个非线性模型的全局最优或一般可识别性，不提供新留出收益，也不证明高效去中心化训练。它直接测量：在固定两个真实输出、完整参数 Jacobian 和同一父模型上，输出空间预条件的一步动作相对同 Jacobian 梯度方向产生了什么局部结果。
