# 固定 HIA Bayes 内核的全有效域执行验证

## 执行结果

使用 Linux x86_64 的 `/usr/bin/python3` 3.13.5，实际执行全部 **67,108,868** 个有效输入组合，零差异。遍历耗时 **3.773865289 秒**，完整子进程 **3.970759273 秒**，退出码 0。

域为 ready_q24 ∈ [0, 2^24]、action ∈ {0,1}、observation ∈ {0,1}。每组含 16,777,217 个 ready 值，包含两个端点；四组各 17 个连续、不重叠的 batch，共 68 个 batch。独立结果审计再次检查区间无空隙、无重叠、状态正常和完整计数，见 EXHAUSTIVE_COVERAGE_AUDIT.json。

这覆盖指定有限有效域的完整实际执行。它不是已安装 Safe Core 的独立形式化 lowering 证明，不覆盖任意非法 u64 输入，不提供硬件故障保证，也不扩张为整个 provider 或 foundation model 的证明。

## 被验证对象与不可变性

| 对象 | SHA256 |
|---|---|
| binding.json | 8ab3564fba24848d5dbf55d065f997ab28c4d336a00538c247221a567aec65b6 |
| bayes.so | a8a351deb6c9116848c781fc03bf3a92cde5bdb9eb624e9cfc91495450035d67 |
| profile.json | 3f3adf610f499c5151c31b46af22d95a4646ee99c421681c4fc2a02efe2f3d6f |
| 冻结 loader | 10c314c69e6df871f5e1a9df5f8a6033b7a89399235581c2f8fe3c83d71e6f50 |
| 独立 C oracle 源码 | 27bd514419277a7908150dc82a4b3a3087be301f6a49fc3731c62ffb3808d6bb |
| 最终 runner | 6f589324258bd6fe4a8af36d43dcf5e95c86ef420bc11684767dc88a20b8368c |
| 编译后 oracle.so | 57ccd03088c656060c4e6a1080bc02e542e3a67bf52d08e362241d7613fe2b4c |

Bundle 的九个文件已按原 FILE_MANIFEST.json 核验。Loader 按调用方固定 pin 验证原生字节，然后创建 sealed memfd。本轮额外读取执行前后 memfd 字节摘要与实际封印：13,720 字节保持一致，四项封印的要求值和观测值均为 15。没有修改 loader，也没有补填缺失常量或放宽封印检查。摘要表示内容身份，不是远程发布者认证。

## Oracle 的独立性和整数范围

C oracle 接收实际 HIA 函数地址，对每个输入调用该函数一次，以独立 `__uint128_t` 运算计算期望结果。设 S=2^24，四个事件权重按行依次为 w00、w01、w10、w11：

```
left  = (S-r)*w00 + r*w10
right = (S-r)*w01 + r*w11
j0 = floor((2*left  + S)/(2*S))
j1 = floor((2*right + S)/(2*S))
expected = floor((2*j1*S + j0+j1)/(2*(j0+j1)))
```

这实现 profile 声明的分阶段最近舍入、半点向正无穷：先舍入两个 Q48 点积，再舍入比例。检验对象是声明的量化法则，不是未经量化的实数后验或 FP64 完全相等。

有效输入与权重均不大于 S，未舍入点积不大于 S²，已舍入 joint 不大于 S；oracle 中间结果远低于 128 位上限。分母为零显式报错。循环终点为不含 S+1，因此 r=S 确实被执行。

执行前用 Python Fraction 交叉校验每组的 0、1、S/3 的整数部分、S/2、S−1、S，共 24 个点，C、Fraction 和实际 native 输出全部一致。另把函数替换为故意恒零的 C 函数，16 次错误输出全部检出。各点预期值、构建命令和编译器版本已保存。

## 审阅后修正的实际验证器问题

原 runner 的关键检查使用 Python assert，可能被 `python -O` 移除，同时仍写出 passed=true。已改为显式条件验证，并实际在 -O 下检查错误条件仍会抛出异常。C oracle 计算源码没有变化。

Runner 还验证 oracle 使用的 profile 字节与固定 binding 一致，拒绝异常的权重数量、类型和范围，并记录实际 loader、runner、C source、oracle binary、Python 解释器及执行前后 memfd 身份。

## 环境失败与证据位置

先使用原 runner 复现主运行时 Python 3.12.16 的环境失败：fcntl 缺少 F_SEAL_SEAL，冻结 loader 在加载原生库之前抛出 AttributeError，穷举尚未开始。命令、源码身份和 traceback 保存在 exhaustive_environment_failure_v1/。

成功运行改用本机已存在且完整支持封印的系统 Python 3.13.5。结果在 exhaustive_valid_domain_v1/；子进程命令、stdout/stderr、退出码及 -O 检查在 exhaustive_execution_v1/。没有覆盖失败记录或弱化 loader 来获得成功。

仓库原格式化器没有给这两个 tools/ 下的 Python/C 文件分配 formatter，结果保存在 FORMAT_SCOPE.json。本轮没有 Rust 源码变更，没有声称运行全仓 Rust 测试，也没有 staging、commit 或 push。

## 保持分离的结论

已得到固定 HIA 原生制品相对于声明 Q24 法则、在全部有效输入上的零差异执行证据。已安装环境的 Safe Core 独立形式化 lowering 仍未支持；完整非法 u64 域、硬件故障、恶意执行环境、通用模型能力与产品部署不在覆盖范围内。量化后验相对于原实数法则的全局误差界由父任务的独立 global_bound 工作处理。
