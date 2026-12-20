# 完整参数逆动作真实结果：独立审阅清单

本清单适用于冻结协议 `pft-full-parameter-inverse-20261219-v1`，SOURCE_FREEZE SHA 为 `73b9b18072c755c39c5ec501aaadbccf1f1c88953821c4dbc9e567dbcaa33f9f`。只读取结果和已固定源码，不导入科学模块、不运行模型、不改冻结源、不触及旧 final 数据。

## 一、记录准入与来源

| 检查 | 本次观察 |
|---|---|
| 完整原科学 JSON | 1,338,443 B；SHA `ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d` |
| 原外层回执 | SHA `302faebb82c92bae124da36c2d3b0779c1b51d965006a0d302909a8a45c777fa`，与原科学文件的 bytes／SHA 一致 |
| 协议和源码 | 本地 11 个冻结源与 manifest 逐字匹配，outer 记录相同 11 项，并在 ML 启动前核对 |
| 数据范围 | 输入身份包含固定模型、配置、INPUT_MANIFEST 及两份原 calibration；输入 NPZ 名单没有其他 split |
| 运行 | CPU Torch 2.13.0+cpu、Transformers 4.57.3、4 线程；outer succeeded／exit 0／owned group stopped，未自动 retry |

单独的原 LAUNCH_RESULT.json 和 SOURCE_ADMISSION.json 未提供给本次汇总器；它们在结果中有身份记录，但不能声称此处又独立读取了其原文件。汇总器支持以后通过显式参数加入两份文件。

## 二、完整参数与调用计数

1. 以 canonical named parameters 的完整名称、shape、参数条目数和 alias 值集合交叉检查；本次 76 张量、14,067,712 条目。不同参数对象共享存储在冻结 runner 中拒绝，同对象 alias 不重复计量。
2. 每个参数块有两行 F64 Jacobian，原 F32 autograd 数值提升后存储；共 225,083,392 B。全部块在结果中有数组与文件摘要及写后读回标志。
3. 实际 VJP started／completed 都是 2，parameter_blocks_requested=152，无 unused slot。仍可能有已连接参数条目的零导数，不能把零条目排除出参数空间。
4. 六个预定 epsilon／method 名字完整，不因评价结果换行、换 epsilon 或补 ridge。complete=true 允许预注册的拒绝分支；必须另看 all_registered_arms_evaluated。
5. 若六臂均评价，实际计数应为 14 canonical calls、126 prompts、16,128 token visits。本次全部符合。若有合法拒绝，按实际评价臂数 k 检查 2+2k calls、18(1+k) prompts，而不是强行补满预算。
6. loader 的 2 backbone calls／32 tokens 单列。它们包括不同 parity 路径，不能直接合成“16 次 canonical model calls”。

## 三、数学与数值账户

独立以所有参数块的 2×2 contribution 重算 K，用 80 位 Decimal 从记录矩阵求谱，核对原阈值、秩与条件数。本次谱为 114123.34046123955、890564.5991942055，condition=7.803527267909527，rank=2；满足原 inverse 准入。

对每个已评价候选，核对 inverse 的 Kν=r 或 gradient ray 的预注册标量公式，核对每个参数的安装摘要与总和。实际目标残差按

\[
F_{actual}-F_{parent}-r=(J\delta-r)+Je+
[F_{actual}-F_{parent}-J\delta_{eff}]
\]

重算。六臂的各向量、范数、ideal／effective 预测及分解舍入差均一致。本次使用的数值比较容差只检验序列化和账户，不是新的科学接受阈值或严格舍入包络。

**解释限制：** 父两维观测以 `with_grad=True` 计算，候选以 `torch.inference_mode()` 计算，双方均 `model.eval()`。原协议没有同父、同行的零步 inference 控制。因此最后一项称为“实际前向相对有效线性预测的偏差”，包含潜在非线性、导数误差及执行数值差异；不能只称 Taylor 余项，其除以参数范数平方也不是统一 L。

## 四、安装、恢复与保护

每次安装必须从同一父参数字开始，逐块进行 F64 加法、一次 F32 存储并逐字核对。全部参数均进入安装程序；实际改变 59–71 个张量，不代表其余张量未参与 Jacobian。存储字变化与数值变化分别记录。

本次有 1 个 named buffer，父快照含该 buffer。恢复清单包含 after_parent_protection、after_full_parameter_jacobian、六次 after_arm 及 outer_probe_finally，共 9 次；verified=true、errors=[]、完整 parameter／buffer 摘要相同。冻结代码还核对 requires_grad、空 gradient slots 和所有模块原 evaluation flags。

本审阅依据完整结果中的逐字读回记录和冻结源语义，没有重新获取全部 Jacobian／NPZ 大数组，也没有独立读取远端内存。不能把“结果内部一致”描述成第二次模型实验。

保护固定为已曝光的 16 行、全 50,304 类，不施加硬约束。六臂 top-1 变化均为 0/16、accuracy=.25；NLL 多数上升。报告 NLL／双向 KL／最大 logits 变化／最小父胜者 margin，不能由 top-1 未变推论所有分布或未见能力保持。

## 五、成本与可执行汇总

VJP、forward stage、每臂、完整 probe、科学入口和 outer 是嵌套时间范围，不能相加。两方法共享 J；常规加权 VJP 可以不物化完整 J，当前计时不支持一般 BP 训练加速比较。组采样 RSS 可能重复计量共享页；wait4 与采样峰值分别报告。

汇总器仅用 Python 标准库，没有 future import，不写结果源文件；JSON 输出到 stdout：

```sh
python3 -B research/pft_boundary_solver_20261214/continuation_20261219/full_parameter_inverse/summarize_result.py \
  /absolute/path/to/FULL_PARAMETER_INVERSE_RESULT.json \
  --expected-sha256 ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d \
  --outer-result research/pft_boundary_solver_20261214/continuation_20261219/evidence/FULL_PARAMETER_OUTER_RESULT.json
```

原审计目录脚本 SHA：`f1f1b244aa59df72107531aa57ccf48df132cf98e7e4207afdebb97682c858de`。真实结果实际通过 **145 项记录一致性检查**，输出 `FULL_PARAMETER_RESULT_REVIEW.json`，SHA `5774a9f2bb6ed86d8066d091bb589c833b34920b0aa35c91fe39172b7ad00095`。仓库版本仅将固定源目录定位改为脚本所在目录，便于从任意 checkout 重建；它的脚本摘要相应变化，原审阅记录保持原字节。结果状态 `record_consistent` 只表示所列记录检查未发现矛盾。

初次汇总脚本尝试有一处未闭合括号，语法解析失败，未读取或运行科学模型；修正后在原实际 JSON 上核对。原空 stdout 留为 `FULL_PARAMETER_JSON_REVIEW_INITIAL_SYNTAX_ATTEMPT.stdout`，141 项无 outer 的中间只读汇总另保留为 `FULL_PARAMETER_JSON_REVIEW_v2.json`；本次最终采用含 outer 的 145 项版本。
