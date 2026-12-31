# 真实 image/speech 内容梯度：一次固定资格运输 V1

这是 source-only 包装候选，不授权模型、权重反序列化、native 或训练。科学源码用资格 V2：仅 compare_gradients 补齐既有 AD/chain 梯度的三组 max/L2 摘要，其余 13 源、28 完整前向、两次 implicit backward、两次独立 chain backward、所有阈值及原私有 Tensor 证据不变。V1 资格原件独立保留。

## 原件与路径

公开 packet 按 SOURCE_LOCATIONS_V2 逐字嵌入 14 科学源，按其 canonical 相对路径物化 science_repo。科学 SOURCE_FREEZE_V2 的 schema 不变。六份原标量 V3 实际资格、RUN、GATES、ENVIRONMENT、freeze 和独审均是既有公开原件，绑定完整 bytes/SHA。原 ACTUAL_DEPENDENCIES manifest 保留；driver 仅派生新的六角色绝对执行路径清单，逐一验证同字节，原清单与派生清单分别保留。子进程核其实际 SHA，运行后再核不变。

新八件私有输入是纯 stdlib prepare 实际产生的七文件加 INPUT_MANIFEST.json；确切身份只在准备成功回执之后写 RUN。首选正式 HEPTA_PRIVATE_INPUT_ROOT 的真实 flat files；已授权 ROG fallback 的原固定私有目录单独记录。每一文件复制前完整校 SHA，复制后和原提供目录均做运行后核验。公开 source.py 不嵌像素、PCM、checkpoint 或 private Tensor。准备回执及原文件身份不等于已做模型资格。

## 唯一科学入口与资源

薄入口只验证和物化独立 driver、helper、packet，然后启动独立 OS 进程。它不在 notebook kernel 内设置 AS。driver 取原允许 affinity 中一个 CPU，设置且读回逐进程 AS soft/hard 16 GiB；继承上限更低即拒绝，不提高 provider 限制。Torch threads1/interop1 由原资格入口实际设置并验证；Torch2.9.1+cpu 必须真实匹配。

一次 qualify_content.py 带 repo、八件输入目录与 manifest SHA、14源 freeze 与 SHA、六角色执行 prerequisite manifest 与 SHA、新结果目录。原资格内部180s，逐字 ff8dcce9 subreaper 给整科学树240s硬期限，driver最多等待248s再有界清理，外层H总600s。H请求 memory2GiB 和 CPU100% 独立记录；逐进程 AS、请求值不能冒认实际 aggregate cgroup 已建立。aggregate 不作为本阶段科学前提，实际资源由本次外部原件说明。

本阶段0 optimizer/训练更新、0 native；模型前向必须28，stem/decoder各28，dense forward MAC69,357,568、block events10,304、逻辑FP64输出2,186,240B。这个成本不包含 backward、非线性、I/O 或未知失败kernel内部工作。普通失败保存活计量、部分阶段和原错误；任意硬kill不声称 finally 成功或未知工作为0。没有科学自动重试。

## 完整树停止与归档

只在 qualified subreaper 给出 complete_tree_quiescent（真实 ECHILD 门）后读取/hash模型结果、日志、源后身份或归档。若没有这个证据，写失败元信息后拒绝artifact I/O。监督器的边界与科学执行耗时单列，打包耗时不当作模型计算。

公开白名单是 SOURCE_BEFORE/AFTER、六依赖BEFORE/AFTER、ENVIRONMENT、INPUT_BEFORE/AFTER、FORWARD_METER、IMPLICIT_TRACE、QUALIFICATION、ENTRY_RECEIPT、PARTIAL.jsonl、image与speech的BASE_GRADIENTS及QUALIFICATION；失败时另允许FAILURE.json。只收精确列名，拒绝未知条目。成功要求全部16个正常公开文件、38个实际私有Tensor、完整原数值门与全部身份不变；原错误仍留在失败原件。

私有38个Tensor按固定七组归档：两模态 INITIAL、DIRECTIONS、AD_GRADIENTS、CHAIN_GRADIENTS、RESTORED_STATE 各一组；14个前向标签按固定顺序前七/后七各一组（每组含两模态）。第八私有ZIP保存八件原输入副本。固定标签为 base，按g=0..2/h=0..1/plus,minus排列的12个FD，以及restored。少于38件时只封装实际已有文件，空组ZIP代表没有产生该组，绝不造Tensor填充。

最终十个 regular artifacts：一份public ZIP、八份private ZIP、一份artifact manifest，均位于 content_gradient_work/artifacts。每ZIP完整CRC与逐成员SHA校验；保留单件4MiB、总96MiB声明，正式installed数量/体积合同须由本次operator独立核验。若实际封装超限，保留原文件和失败，不重跑科学、不擅自压缩数值精度或删证据。正式CLI只声明实际regular路径，不加平台保留名，也不声明目录。

RUN_RECEIPT中的passed是科学/身份/完整结果集合门；最终archive门由独立artifact manifest给出，archive失败不能反写原科学结果。公共ZIP不含input、weights、state、gradients、reconstruction的数值。发布只用公共白名单，private ZIP在授权存储保留。

## 解释边界

这是两份互相独立自然训练batch4的真实图、一阶局部数值资格。固定0.5初态仍未改成输入编码初态；新FP64副本不是旧FP32质量结果逐位复现；不报告质量提升、泛化、同语义四模态、完整训练误差或全局最优结论。旧image/语音/视频不利质量与速度比较全部继续有效。
