# X85 原输入恢复与确定性重构：审阅边界

## 已完成的只读恢复

本准备使用两个完整历史证据包，重新核对 design161 的 2485 个内容成员与正确 2026-12-18 fresh128 的 353 个内容成员。原 2288 行 = design1387 + fresh901；289 个世界的身份、state index、global offset、legal mask 均与原冻结输入相同。fresh901 的 5406 个已保存 BP4 score 字全部逐字相同。没有生成世界、计算 DP、修改标签或选择权重。

从保存的 `common_mass/common_bank` 或 old33 的 `mass/bank` 中按原顺序复制 96096 个 F64 字，即每行 mass33 + bank9。各行身份、原 public/state、来源输入和特征文件哈希、隐藏层 H49 原字以及 Q6 原字均单独保留。恢复结果为 `saved_feature_recovery/RECOVERY_RESULT.json`。此阶段 public43、represent、hidden、head、Actor、optimizer、backward 的调用次数均为零。

源 `NumpyPolicy.represent` 在实际 `family=renewal` 分支依赖固定 physical tables、confusion、coordinates 与 public/history，完全不读取 network。两域的完整 nonnetwork artifact 身份均为 `1a1feb47e0c83daf9bce1b451c3934702e7e87c84de5e351e15dcf3fb6cec5aa`。直接复制原保存的 42 个字是恢复原事实，不重新执行解析表示。

## 拟执行的唯一确定性重构

`reconstruct_x85_once.py` 按源 `legacy_task.public_features` 的原 36 个坐标顺序，接六个 drive 与 prior_distance，得到 public43。每个除法先在有理数上精确计算，再转换到 binary64，并用相邻 binary64 数的精确中点检查 round-to-nearest-even；正分母下保存的负零也保留。输入的其他 F64 标量只复制。原 profile 已确认 FE_TONEAREST；这里的源等价论证只针对这些标量特征表达式，不扩张到 BLAS 或 tanh。

随后仅做字节串连接：

`X85 = PUBLIC43 || SAVED_MASS33 || SAVED_BANK9`

`XBAR86 = X85 || F64(1)`

恰好 2288 次 public43 重构，0 次 represent、hidden48、head forward、完整 Actor、DP、optimizer、backward、世界采样、动作标签选择或权重候选。保存 PUBLIC43、X85、XBAR86 的 little-endian F64 文件及逐行 SHA。输入文件在处理前后重核；原标签不变。输出目录由唯一执行通过 exclusive mkdir 占有；未知或失败状态没有自动重试。

预算：单进程 CPU 10 秒、wall 20 秒、地址空间 256 MiB、总输出 8 MiB。这里不是训练或改善质量实验，输出状态明确为 `X85_RECONSTRUCTED_HIDDEN_NOT_YET_CHECKED`。

## 隐藏层核对尚未执行

下一独立审阅步骤才能计算 baseline `tanh(W1 @ X85 + b1)` 并与原 H49 的前 48 个字逐字比较。该步骤最多需要 2288 次 hidden48，仍可保持 represent/head/Actor/DP/backward 为零。不能把此步骤提前算进本轮数据恢复结果。

保存的 design 与 fresh 数值 profile 并不相同：design 的既有记录是 Python 3.12.16、SkylakeX；fresh 是 Python 3.12.3/GCC、Haswell，且原 fresh Python/libc/libm 映像在当前环境不存在。NumPy 与 BLAS 文件 SHA 相同并不足以证明两个执行环境等价。当前环境的有限 2288 行 H 比较即便全部相同，也只能作为这些输入上的实测一致性，不能升级为整个数学库、所有候选参数或原平台同源证明。

若 baseline H 不匹配，必须保留逐字差异与实际平台，停止把该 X85/当前平台视为原 Actor 的可互换执行；不能自动改 core type、换平台、调精度或重跑以寻找匹配结果。任何后续分域平台选择或原平台执行都需独立冻结其范围。

## 真实来源及传输记录

design 来源：`Hepta_Fit53_Reachable_Root_Repair_161_Full_Evidence_20261217.private.zip`，69732150 B，SHA256 `abbd17fa389f1b155f0a89b744cd80b877b3df20fa2bc81ff662df6f501d7dce`。

fresh 来源：`Hepta_Fit53_Five_Endpoint_Fresh128_Original_Full_Evidence_20261218.private.zip`，18125986 B，SHA256 `1c8a0394d047e56c602a5e319ecb9f1b8af12ca399821c39ea4bffc26a9511ee`。原 353 文件 manifest SHA `041df162d51dc62d5928bba340c489f4a60d50646378750c14a09e1e1399d048`。

其 Library verified-transfer 封装为 18147496 B、SHA `e82d03f377524c5a01bf749edc17d011e835039ea7cb1c1bfb53381997a01de2`。首个正规下载器调用整体 HTTP503、无 installed/warning/transfer entry；保留失败后，经 root 按 Library 当前规则审阅，使用同一完整 search JSON 与同一正规 helper 技术重取一次成功。没有自行处理 URL 或替换文件身份。

另一个 2026-12-17 fresh128 完整包被读到，但其 iid_17、iid_60 INPUTS SHA 与当前冻结世界不同，明确未混入本次 X85 数据。它不是科学失败，也没有据此生成新世界或标签。
