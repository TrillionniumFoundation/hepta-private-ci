# 分块全局 law 梯度运输 V1

本运输只装载已审 SOURCE_FREEZE_V3 69bb81e737a7f7594d0b0f18e44944671fad608f675df478d26417a08637768f 的22源。不改两模态各四原子、两个固定大小为2的块、原checkpoint、输入、阈值或拒绝案例。BUILD_BUNDLE 只使用标准库 AST、字节和身份核对，不导入或运行科学源码，不执行模型、根、反传、native或训练。

## 来源和真实输入

原始源码 location、candidate、freeze 和 PRIOR_MANIFEST 都逐字绑定，科学路径维持 canonical repo。16件扁平输入总5,367,444 B：8原模型输入、4公开旧资格/审阅JSON、4私有原Tensor oracle。准备只读字节和复制，不反序列化Tensor。实际入口把它们分为模型和先决两个私有目录；原PRIOR_MANIFEST被逐字复制，未重写其内容。每个副本及原提供文件在唯一科学前后重新哈希。公开packet没有媒体、Tensor、原始输入或模型权重字节。

## 隔离入口与资源

薄入口只验证、解包driver/helper/packet，并启动独立OS进程。仅该driver设置affinity1和逐进程AS16GiB；不改变notebook宿主。独立SCIENCE_CHILD在同受管树内重新核单CPU、AS，并要求实际Torch2.9.1+cpu且CUDA版本None，然后唯一runpy进入已冻结qualify_global_law.py。线程1和interop1由原科学入口设置并实测记录。

本科学协议内部180s、整科学树240s，H外层600s、CPU100%、请求MemoryMax2GiB/nice10。实际cgroup path/memory.max/cpu.max/自身成员只记录观察；本问题不把aggregate2GiB作为科学前提，不从请求或AS推出整树强制。与已完成C阶段的强制aggregate合同不同。官方已完成环境观察2.14.1+cpu与本冻结版本不相容；安全观察、生命周期和installed能力报告保留。不新开observer，不安装依赖，不修改provider限制。未来2.14.1迁移属于独立版本资格。

复用逐字ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403独立subreaper。父leader退出后仍清理收养的后代，只有complete_tree_quiescent/ECHILD才做源/输入回验、日志hash、原件清单和归档；不能证明时落QUIESCENCE_FAILURE并拒绝artifact I/O。监督stdout/stderr在启动前直接打开写盘。任何超时或异常不启动第二轮科学，未知计量不写为0。科学false、完整或partial结果均保留。

## 固定计数及失败

完整结果应有8 model/stem/decoder调用、1,472 block events、9,908,224 dense forward MAC、312,320输出字节、2 scalar forward/2 backward、4 model backward、160二分迭代、6拒绝以及14私有Tensor。公共必需结果10个：PARTIAL、主QUAL、SOURCE/ENV/PRIOR/INPUT前置、FORWARD_METER、IMPLICIT_TRACE和两模态QUAL；FAILURE为可选原件。运输只比较实际字段和这些冻结值，不替代科学阈值或数值结论。结构失败允许部分文件缺失，保存原件并返回失败，不补跑。false与正常执行完整、运输完整、交付容量分别记录。

## 归档与容量

7个固定私有Tensor阶段组各含两模态同阶段，另有模型输入组、先决输入组和公共组，共10原ZIP。所有原ZIP保留在独立archive_originals；可交付目录只放原ZIP的相同字节副本或有序2MiB parts及最终manifest。parts必须重新组合成原ZIP SHA，不能改变精度、删Tensor或分多job规避provider合同。全部14私有原文件名称固定；未列路径仅本地保留且使完整交付门失败，不自动公开。

每个交付文件≤4MiB，含manifest总量≤96MiB，最多30用户文件（另外2个平台保留位）。manifest自身大小通过有限固定点求得，再实际统计完整artifacts目录。提供这些局部边界不代表云准入成功，也不声称未知provider完整额外产物总量符合；本次ROG可直接保存原ZIP和parts。科学失败仍保留全部可得组、日志、异常和原输入身份。归档失败不重新计算。

driver的分阶段时间从run入口开始，含来源解包、输入复制、监督及归档。最终manifest序列化/薄入口导入等外层时间另以H实际回执界定；不把MAC计量称作全物理成本。本运输不更新参数、不做新完整batch4参考、不重复旧科学。
