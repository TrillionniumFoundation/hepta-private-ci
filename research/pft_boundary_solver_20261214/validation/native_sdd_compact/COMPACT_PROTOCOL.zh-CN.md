# 新 ELF 运输产物的固定三输入资格协议

本实验对象是原 ROG 构建产物的独立副本经 GNU strip 2.46 `--strip-debug` 后的新 ELF。原 16,461,792 bytes / SHA256 `3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399` 保持不变；该原文件的 Kaggle 私有输入路线仍为 `blocked_by_private_input_permission`，不更改其请求、账户、数据集或状态。

新 ELF 为 2,081,896 bytes，SHA256 `20f59dfcb902c08fb38bf7e319f4a14cc62103225dc932cd547f0fa223329cb1`。无损 xz 为 502,436 bytes，SHA256 `e915de93f735f19819d2722360a67262baa4dc72c346a0187eb37afd43c7a2bd`。本地已按版本固定的远程字节回收并解压重算完整新 ELF SHA，没有在本地执行它。

## 原始失败和明确差异

首次严格 SHF_ALLOC section 元数据相同检查失败，原报告和控制退出码保持不变。唯一非字符串表位置的 section 元数据差异是 `.init_array.sh_entsize` 从 0 改为 8；该 section 的类型仍为 SHT_INIT_ARRAY，地址、文件位置、尺寸、flags、对齐和内容 SHA 均未变。不能把这一记录改成所有元数据相同。

额外只读核对覆盖全部 12 个 program header 的所有字段及其引用的 file ranges。允许有差异的 ELF header 字节仅为：e_shoff 在十进制 40–47，e_shnum 在 60–61，e_shstrndx 在 62–63。实际有变化的字节仅是 40、41、42、60、62，逐字节 old/new 在 LOADER_INPUT_READBACK.json。其他 header 字节、所有 program headers、各引用范围（仅上述 header 字节除外）均相同。

PT_DYNAMIC 原字节和全部 29 项解析相同；DT_INIT_ARRAY=1413976，DT_INIT_ARRAYSZ=16，与同一 `.init_array` 地址和尺寸一致。该数组在相同 PT_LOAD 中，内容 SHA 相同，按 ELF64 指针宽度是两个条目。依据 [ELF ABI 动态链接规范](https://gabi.xinuos.com/elf/08-dynamic.html)，动态初始化数组的地址和字节尺寸由这两个动态标签给出；[section 规范](https://gabi.xinuos.com/elf/03-sheader.html)另定义 section entry-size 字段。这里把 0→8 视作本次已检查的新产物的具体元数据变化，不宣称程序一般行为等价；自读 ELF 或分析工具仍可能观察到区别。

## 固定资格

源码提交仍为原已测 `25cd3427e015c2a751617d6f6501c55cc375f951`，本轮不重新编译、不改 Rust、依赖或编译 flags。原 Python driver 22,383 bytes / SHA `1417afb5b8845cf8a9f58353ac7ad063531c71a4e48e060514d7523b9b5b59c2` 与正常、非对称、非 SDD 三份输入保持原字节。只运行 `run`，不运行 `prepare`，不带 raw rows/seed/probe，不重跑旧 consumer、不安装候选。

先冻结完整自包含 Python worker 和内嵌包。按正式安装 router 的 MAX_SOURCE=2,097,152 bytes 核对完整 Kaggle execution envelope，低于上限才执行。一次 ROG 与一次正式可用 Kaggle CPU 使用同一 worker 和同一新 ELF SHA，在各自 fresh cwd 解包、核全文件字节、只读 ABI 检查后运行原三输入。provider wall=300 秒，ABI/资格共享执行窗口并预留 30 秒打包；资格单项上限仍为 240 秒。保留原 27 项检查与所有数值预算，预期退出码 0/1/1。

本实验使用正式无附件源码提交：完整新产物和固定输入在单个受大小限制的 source 中一次运输，不访问被拒的私有数据集，不分段拼接规避上限，不修改接入校验。若完整 source 超限或 ABI 不兼容，保留明确失败，不改环境来消除结果。

声明产物为 sdd_compact_package.zip、sdd_compact_package_manifest.json、sdd_compact_summary.json。保留冻结原输入、新 xz、实际运行源码、ABI 与原结果/日志，按逐文件 SHA 核验。对比双方所有数学字段与完整 candidate，同时区分环境、执行与控制计时。这是同一小模型的产物及平台一致性核对，不增加独立模型数量，不给出分布式训练速度或隐私结论。
