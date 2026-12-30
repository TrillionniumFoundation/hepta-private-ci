# Speech 阶段 A：原 TRAIN 末层捕获与精确域准入

本阶段只有准备源码和固定协议，尚未执行。它独立于原 `SCALE_FAMILY_DESIGN_NOT_EXECUTED_ZH.md`；旧设计、缓存凸域诊断、四个 CURRENT 和旧训练结果全部保持原字节。后续一维求解器、梯度方法和参数编辑不属于本阶段。

## 1. 固定输入与实际调用矩阵

四臂按 original_mean、original_ndu、context_mean、context_ndu 的顺序处理。每臂只 `torch.load(weights_only=True, map_location='cpu')` 一次原 FINAL CURRENT，合计最多四次；没有原初始 checkpoint 的额外加载，也不使用 unrestricted fallback。

先检查原 artifact manifest、对应 ARM 公开记录和六次 accepted update。实际 CURRENT 的 `accepted_steps=6`、generation 以及全部 44/48 个 image/speech/context 张量的 shape、dtype、device 和内容 SHA 必须与原 FINAL 记录逐项相同。这样才能复用原 ARM `final_train.content` 中前 64 个 image Yi。加载 image 参数仅供身份核对，不实例化 image 模型、不运行 image 前向。

speech 模型直接由原已 pin 的 Config/Stem/HCSNSpeech 类构造，转为 FP64 后严格加载 CURRENT state_dict；context 臂再严格加载原 context head。九个依赖模块均从已 hash 的原源码字节编译引入，保留原 `__file__`，不读取 pyc、不调用原 `construct()` 的初始 checkpoint loader。没有改写原 Predictor、ContextStream、Linear、Tanh 或 terminal 函数。

每臂使用原 64 个 TRAIN 输入，保持原 batch8 和原 source row 顺序，恰八次原 Predictor 调用；成功完成矩阵为 32 个 batch、256 个配置样本。实际独立输入只有 64 个，全部为原训练已见数据，不新增样本、不使用 VAL/TEST 做准入或选择。

## 2. 接线观察和原输出门

只在原 `decoder[2]` Linear 与 `decoder[3]` Tanh 注册不修改返回值的 forward hook。Linear hook 复制 h[8,64] 和 z[8,4096]；Tanh hook 检查它的输入对象确是这次 Linear 的原输出，且与捕获 z 的字节一致。原 Predictor 的返回对象必须就是该次原 Tanh 输出。检查后释放临时引用，持久缓存只有指定字段。

因此每个样本只执行一次原末层链，额外 Tanh 评价为零，没有拿独立重算代替原链，也没有把别处的 z 接进结果。context 原实现要求 versioned `no_grad`，所以不使用 `inference_mode`。记录并核对参数对象/version/值、eval 状态、输入/目标/lengths 和全局 RNG；没有 backward 或 optimizer。

每批直接调用原 `training_models.terminal`，目标和有效 mask 与原代码相同。全臂 64 个实际 Yi、per-example MSE 必须分别满足相对原保存 TRAIN 值的最大绝对差 ≤2e-12，同时单列字节完全相等与否。容差不按观察修改。若身份、加载、接线或基线失败，保存失败及已有输出，停止后续矩阵，不补算或重试。

## 3. 原目标与精确 A64 门

原 int16 PCM 字节保持固定 SHA；归一化严格执行 `int16 -> F32 /32768 -> F64`，实际 normalized source、target 和 int64 lengths 的 SHA 必须与原 `NORMALIZED_INPUT_IDENTITIES.json` 的 TRAIN 项相同。有效前缀 mask 是 `arange(4096) < lengths`。原零 padding、source row 和每个 selected record 的长度全部核对。

对捕获 z 的每个有效坐标，将 binary64 值通过 `as_integer_ratio()` 解释为精确 dyadic 实数。固定

\[
A_{64}=\sum_{n=0}^{63}\frac{1}{(2n+1)3^{2n+1}},\qquad
R=\frac{3^{-129}}{129(1-1/9)}.
\]

atanh 的正项级数给出 `A64 < atanh(1/3) < A64+R`。对余项，从 n=64 开始将每个分母 2n+1 下界为129，并求公比1/9的几何级数；后续项分母严格增加，故上界严格。

只有精确交叉乘法证明 `|z| <= A64` 的坐标才准入。`A64 < |z| <= A64+R` 记为未决，`|z| > A64+R` 记为确定越界。固定64项，不增加级数项、不调整 k 域或误差门。padding 不参与域检查。单臂域未通过仍保存不合格缓存并继续既定其余臂的只读捕获；它不会触发拟合、换阈值或补充前向。

通过时，可断言对该捕获 dyadic z 定义的精确实数代理 `tanh(kz)`，整个 k∈[0,1] 都满足绝对值≤1/3。它不等于证明之后浮点缩放 W,b 再运行 Linear 的整个机器曲线，也不是全参数模型的凸性证明。

## 4. 私有二进制契约

每臂写一个 create-only 的 `.bin` 与一个 `.manifest.json`，均为0600；目录0700。二进制没有 pickle 或 Torch 序列化，后续纯标准库消费者可以直接逐字段读入。

| 字段 | offset | shape | dtype | 字节数 |
| --- | ---: | --- | --- | ---: |
| h | 0 | [64,64] | little-endian binary64 | 32,768 |
| z | 32,768 | [64,4096] | little-endian binary64 | 2,097,152 |
| targets | 2,129,920 | [64,4096] | little-endian signed int16 | 524,288 |
| lengths | 2,654,208 | [64] | little-endian uint16 | 128 |
| image_y | 2,654,336 | [64] | little-endian binary64 | 512 |
| speech_y | 2,654,848 | [64] | little-endian binary64 | 512 |
| 合计 | | | | **2,655,360** |

targets 直接复制原 int16 文件，绝不由归一化值或输出逆推；lengths 是核过 1..4096 范围的原 u32 长度无损转码。manifest 固定每字段 offset、shape、dtype、字节数、SHA，以及整 binary SHA、原 checkpoint/generation、输入身份和准入状态。四个 binary 合计10,621,440字节；所有私有输出总 cap 64 MiB，单文件8 MiB。原参数不写进这些缓存，也不产生候选或 active pointer。

缓存落盘时最终全文件 after 检查尚未完成，因此 manifest 明确要求后续消费者同时绑定成功的公共 RESULT 和最终身份检查；不能只凭单个缓存的本臂 PASS 字段跳过全局终态。

## 5. 资源、失败与结果含义

固定原 ROG Python3.12.3 / Torch2.9.1+cpu，单线程/单interop，CPU affinity0、nice15、实际 cgroup `memory.max=2 GiB`、CPU quota一核。外180秒、内150秒；不安装环境、不占GPU、不启动其他模型worker。50个原文件身份包含33份完整源、15份 checkpoint/ARM/数据/元数据文件，以及原 Python 和 taskset；开始/结束大小、SHA、设备/inode/mtime/ctime/mode必须相同。自身五源、输入声明、协议也核前后身份。

`COMPLETED_CAPTURE_ALL_A64_DOMAINS_PASS` 表示固定四臂捕获、原基线、域门和最终身份均通过；`COMPLETED_CAPTURE_WITH_DOMAIN_REJECTION` 表示同一矩阵完整执行，但至少一臂的精确 A64 门未通过，该臂不能交给要求该盒域的严格求解器。身份或基线等异常产生 FAILED_OR_PARTIAL 和非零退出；不得更改原参数、预算、容差或 key 重试。

本阶段的求根、反向传播、optimizer、参数编辑、候选、image 前向、VAL/TEST 使用全部为零。当前没有任何捕获执行回执；仅有预声明源和协议，等待根与同伴完成源审后才允许唯一派发。
