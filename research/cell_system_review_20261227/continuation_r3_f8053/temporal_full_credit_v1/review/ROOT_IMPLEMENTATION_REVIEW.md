# 完整信用实现：源码、编译与资格实验边界

本批把 `PREEXECUTION_BINDING.json` 绑定的 18 个 `full_credit_v1` Python 文件作为 HIA 生成器、独立参照、资格 harness 和传输工具推送。每份本地文件的字节数与 SHA256 均逐项匹配该冻结绑定。`full_contract.py` 和 `full_design.py` 已存在于预注册提交 `22314480f689a5a986ea2bcd7c6f73f85e4c487c`，本次保持原字节。

## 已核实的编译事实

Root 直接读取 ROG 的原始完整反向 build receipt 和 cost，另用独立 file-info 读取实际 ELF。其大小为 138,368 bytes，SHA256 为 `cdcff163cb014e460c956218e4928ad38b15ff0ed041ced7e4270c86c0e378de`，与 build receipt 一致。原始 receipt 的 SHA256 为 `1831a8db797c0991f55c11e0c25a9215dfb0a5bb4ee5d6b87838726b3d96f52c`，按原字节保存。

编译器固定为 `e8e4620c38ddad64a57a8fc54aed027fb85b82b7`。receipt 记录直接机器码及外部 linker；ELF 的未解析导入为 `abort/calloc/free`。输出 645,416 bytes、工作区 651,784 bytes、最大输入 307,616 bytes，保留原每个 foreign range 1 MiB 限制。原 receipt 明确是 `native_emitted_not_executed`；编译成功与模型科学资格通过是两项事实。

## 静态审查范围

已对照预注册协议审查完整 RMS pullback、两层逆序状态路径、reset 对初态信用的切断、参数/初态/输入导数只在末尾除一次 T、规范 32-block 参数布局及反向数值拒绝。heads slice 与完整反向分别导出，不把 1,820 个 head 坐标算成 37,212 个参数的完成结果。

资格 harness 对每个成功输出比较全部 80,677 个 i64 字；连续参照逐坐标误差、32/14 个 block 的非平凡性门槛、完整 912/384 个有限差分比较、全部步长记录及最细步长判据保持原协议。测试还包括首事件 reset、四个全 reset 单事件的正确加权组合、8 个 malformed 输入和预先指定的 8428 隐藏伴随量拒绝例。拒绝检查原输出填充值保持不变，实际输入/输出使用不同分配。

传输工具只处理已冻结原始 bytes：校验私有输入总包及各文件、固定模型/ELF、完整归档、12 个分片和总 manifest。它不计算或选择新的科学样本。i64 不经 JSON 浮点数传输。`PREEXECUTION_BINDING.json` 是打包时的状态记录；其中请求的 Colab provider 不能替代后续实际分配回执。

## 仍需实际结果

本批没有宣告任何新的 native 科学执行通过、完整训练闭环、七个认知功能或 RSI。最新正式 Colab CPU600 plan 遇到 `AUTH_KEYRING_LOCKED/NO_READY_ACCOUNT`，代理正保存原始拒绝并检查官方 Kaggle readiness。若使用 ROG，结果须明确标注实际 provider。实际资格结果、全部失败、原始输入输出和资源成本将另行追加，保持预注册设计不变。
