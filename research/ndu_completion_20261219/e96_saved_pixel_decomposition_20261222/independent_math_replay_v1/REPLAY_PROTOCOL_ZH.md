# 保存像素精算的会话源码与后写重放适配

## 身份与执行状态

本目录四个 session_*.js 与本会话实际调用的字符串完全相同。它们是已执行的 helper 原文，不是根据结论重新实现的算法。各自完整 SHA 在 SOURCE_MANIFEST.json。replay_saved_pixel_math.js 则是独审完成后新写的组合适配，本次只保存和逐字读回，未执行该完整适配。四个 helper 已实际执行，不等于新组合入口已执行或已通过资格。

原工具 read/chunk 编排、Root H 和元数据费用对接没有伪装成新适配的一部分。原实际独审与精确输出在 /home/qian-qi/.cache/ndu-e96-saved-pixel-decomposition-independent-review-282018167c22-v1/actual_v1。EXACT_CHECKS.json 为 21888 B / 4fca3e7446d0b505b4bd08a88dbc10187f9eb29137f848965941f05dd03e95a8。原三组为 7103/k2、8207/k3、9301/k2，后续 k4/k6/k4 不在本包范围。

## 调用与输入

按顺序连接普通 JavaScript 源：session_identity_helpers.js、session_gzip_decode.js、session_pixel_math.js、session_extra_math.js、replay_saved_pixel_math.js。随后调用 replaySavedPixelMath(fileBytes)，fileBytes 是恰好七个 Uint8Array 的名称映射。没有 import、文件或网络访问、H、NPZ 或模型执行；实际文件读取由获准调用者负责并单独计费。REPLAY_INPUTS.json 列全部原路径、bytes/SHA、gzip 解压身份和比较原件。

适配先核每个完整输入 bytes/SHA，再以 lossless JSON 读取。unsafe 十进制整数保留字符串标签，分数直接由 signed hex 转 BigInt；只有展示数字转 Number。exactOnly 只在比较已保存审阅结果时剔除名称含 display 的字段，不参与符号或恒等式判定。

## 已实际执行的数学范围

三个 gzip 都是单成员 flags=0 的固定格式，原完整压缩 pin 在解码前核验；输出必须恰为登记大小，最大 32 MiB，块上限 8192，完整消费、CRC32 和 ISIZE 必须相同。本次每组实际 1025 块、512 行，解码原文总 7203619 B。该 decoder 是固定保存输入的独立复核工具，不宣称通用 gzip 全规范资格。

逐行核十三项精确有理数、L/Q 分组、Rscore/X/G 恒等式、非负平方、160-bit floor/ceil、完整均值、全部共同污染顶点、原 actual-word reference 外包、最大支持及所有 attaining indices。所有精确比较用 BigInt。helper 保留 16384 位中间检查；本次最大 341 位分数、660 位交叉乘积。核心复核统计与原 EXACT_CHECKS.json 须逐项一致，额外严格比较和解码工作不冒充原科学费用。

适配每次只处理当前一组解码结果；固定七个输入约 5.2 MiB，三份解压原文合计 7203619 B。这里只冻结复核源码，没有创建 H owner。Root 如实际重放，应保存新的执行事实与费用，不能沿用过去成功状态。

## 未覆盖

本包不重新计算 NPZ 中图像、320 叶、scorer、模型、AD、LP、exp/log，不重新执行原 53/158/73 来源账的元数据复核，也不产生新候选或策略通过。完整实际身份与费用在独审报告中分别列出。Q 必要是固定保存 L/Rscore 的代数比较，不是可删除 Q 的物理操作；X/Rscore 不能识别唯一 AD 错误或参数曲率。
