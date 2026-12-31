# 优化 rank2 联合候选：一次原生 scorer 回放已完成

既有候选 `579ea3716bd21974a1d8eda2fe368993b689ffb63ba7f76bf966ed35a75c8a13` 通过唯一一次实际原生回放。原生 scorer 包含 LayerNorm，六组 baseline 与原捕获 h1/z/h3/logits 全部逐位一致后，才执行六组 candidate。两组调用 started、returned、verified 均为 6；encoder 前向 0，新候选构造 0，F64 reference 前向 0，科学重试 0。

十个实际应用的 F32 参数字段与封存候选相同，并从实际 tensor readback 归档。h1、未选中 body/head 的原始位、另外八字段均固定。Source、协议、全部输入绑定在执行前后验证成功。采用 NumPy 2.4.1、Torch 2.13.0+cpu、单线程、CPU 亲和 1、有效 cgroup CPU 1 core / memory 512 MiB。运行没有使用会妨碍 Torch 映射库的 512 MiB 地址空间上限；cgroup 限额在科学导入之前验证。

六组目标全部正确。float64 诊断概率依次为 0.9010088536687397、0.9009798148015624、0.9010034095278604、0.9010034093063257、0.900997964566615、0.9009689221915317，最大目标分布绝对残差 3.10778084683383e-5。最小 F32 selected preactivation 为 5.999997615814209，**不声称达到设计值 6**。

这些概率是数值观测。此原始回放结果中的 `strict_real_probability_bound_completed` 保留 false，严格实数 softmax 界由后续对本次保存 F32 logits 的只读审计另行绑定，不能修改原始回放文件补写成 true。已保存 logits SHA256 为 `1f100e812a6bf4b4ac9d55511705a9a1f8119eb20e99a1614c9bbe70f28be61a`，全数组归档 671,168 B，SHA256 `b4d501a82b91a4bab20cafa9c898bf15f5b32c1164354954bfc72e149e5b767c`。

外层实际 child wall 1.276061443 秒，child CPU user 0.718754 秒、system 0.117779 秒、peak RSS 275,644 KiB；该 wall 包含子进程导入和最终输出归档，货币成本未知。内层 runner wall 1.034535281 秒是其子区间，不能与外层相加。cgroup leaf peak 为 336,515,072 B。构造、资格、文件传输、远端准入和独立严格审计不包含在这 1.276 秒内，因此本结果不是端到端去中心化效率评测。

执行解码真实原始输入 16 数组、候选 15 数组，各 NPZ 只打开一次；已有原始参数归档只验证原始字节 SHA，没有数组解码。实际 readback 字段检查 70/70、参数 tensor copy 20/20，Torch import 1/1；正常终态确认退出码 0、输出完整且持久、无 timeout。

24 项事前资格全部通过。第一次只读前置核对额外要求了实际 adapter 不需要的 SciPy metadata，因此失败；其原件匹配、缺失项核对与成本保留。补充检查仅核对实际依赖和 cgroup 后通过。传输中一次 Broken pipe 未确认块按原 upload identity 和 offset 幂等续传，没有重提科学任务。实际材料仅对缺失的十三文件发布，无覆盖；五份既有引用前后复核。

范围仍为三个已暴露历史样本的两种排列，共六组 scorer 检验。这里没有完整 LLM encoder 训练、未知样本泛化、持出遗忘、跨节点冲突或端到端通信效率证据。此回放把“封存优化候选能否在原生浮点 scorer 中实际应用并保持目标”从未执行状态推进到有原始终态与参数归档的已验证状态。
