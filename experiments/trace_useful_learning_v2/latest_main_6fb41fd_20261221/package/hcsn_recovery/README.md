# HCSN v3/v4 封存源码闭包恢复

这是main@6fb只读审计之后的独立恢复增量。审计包保持原字；当前checkout、publisher与原冻结协议没有修改。这里提供可显式选择的历史源码布局，解决直接使用main@6fb文件时training_common.rs与v3/v4源码pin不符的问题。

## 已恢复什么

从固定6fb的tools/hcsn/inverse_force_20261221/RAW_RESULTS.zip实际下载并校验：

- 归档850524字节，SHA256 fb59a7aa13244c79c9b1281063090a52ff76f00eeae32cf9681a122eaca5d113，Git blob 5dc74c257849ab7955783ea0f50e7c92ca081807。
- 唯一精确成员tools/hcsn/qvi_sensitivity_20261221/training_common.rs，5014字节，SHA256 701577d4b2c9bed77c6112132d1ddfbe99dfe38ed78d47bf601230af495671d8。
- 未编辑、格式化或从当前4953字节版本推测生成；原字恢复。归档原件不重复装入本小包。
- 其余闭包源码来自固定6fb原字快照。12个payload文件均与原执行input_manifest中的对应SHA相符。
- v3声明5项源码pin，v4声明7项；共12项检查，覆盖7条不同路径。两个冻结PROTOCOL.json保持原SHA。

原件路径、来源URL、归档/成员身份和逐文件执行输入对应关系见[RECOVERY_PROVENANCE.json](RECOVERY_PROVENANCE.json)；完整源文件清单见[SOURCE_CLOSURE_MANIFEST.json](SOURCE_CLOSURE_MANIFEST.json)。

## 使用方式：只写新隔离目录

用Python3标准库执行：

    python3 restore_frozen_sources.py --output /absolute/new-hcsn-frozen-v3-v4

输出路径须绝对、父目录已存在、目标本身不存在。程序先核对整个payload的长度/SHA/Git blob，两个原协议的完整SHA，以及全部12项源码pin，才创建目标；复制后再核对全部12 pins并生成RESTORE_RECEIPT.json。它拒绝已有目录，不能就地覆盖checkout。

此命令只恢复源码，不编译、不启动owner/worker、不进行模型前向、回归或训练。它不修改Git索引、ref、生产服务、权限或当前源码。payload不是整个仓库，恢复范围是v3/v4的直接源码闭包。

从现有checkout重放时，明确把native编译入口和Python owner入口改为新隔离根下的相同仓库相对路径。源码中原相对依赖保持原样：

- Rust v2 worker依赖force_collocation.rs、hcsn_qvi.rs和恢复后的training_common.rs。
- Rust v3 reachability worker依赖相同primal/shared helper。
- v3 Python owner依赖force_solver.py与reachable_targets.py。
- v4 Python owner依赖feedback_parent.py，及经原pin检查后导入的v3 Worker和force_solver。

恢复工具只要求Python标准库。未来真正重放仍需要独立选择/记录Rust edition2024编译工具链、Python/NumPy和数据输入；原实验使用Rust1.95.0、Python3.12.16、NumPy2.3.5。此轮未重新编译或执行，不能称新二进制已获得数值或质量资格。

## 仍须另外提供的原始输入

| 输入 | SHA256 |
| --- | --- |
| trained_raw.hcsnq，1526字节 | 143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299 |
| 原fit输入5999例，965859字节 | 02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b |
| 暴露开发输入1495例，240715字节 | ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6 |
| v4所需完整父v3结果ZIP | f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73 |

本包不复制这些模型/数据/父结果；原owner继续检查它们。v3复用已完成的v2 baseline，不在本恢复中重跑。数据恢复入口仍参照原qvi_sensitivity目录的RESTORE_TRAINING_INPUTS.md及已发布脚本；本小包不额外安装运行环境。

## 实际纯字节资格

[evidence/QUALIFICATION.json](evidence/QUALIFICATION.json)及逐案stdout/stderr保留实际执行：

1. 新隔离目录成功恢复12文件；写前12/12、写后12/12源码pin相符。
2. 同一输出目录第二次请求被拒绝，原目录身份不变。
3. 修改training_common.rs并同步更新普通manifest，仍被冻结协议pin拒绝，目标未创建。
4. 修改原PROTOCOL.json并同步更新普通manifest，被原协议完整SHA拒绝，目标未创建。
5. Python -O被拒绝，目标未创建。

这些是恢复工具的实际文件互操作/拒绝控制，不是新的native、solver或任务实验。实际1次成功物化、4个拒绝控制；模型/solver/compiler调用全部0。qualify_restoration.py可在另一个全新workdir重现这些检查，不导入实验模块。

verify_origin_archive.py另可用原ZIP复核恢复来源：

    python3 verify_origin_archive.py --archive /absolute/RAW_RESULTS.zip

它只读指定成员并与payload原字比较，不解压任意路径、不执行ZIP内容。

## 精确关闭范围

封存源码版本缺口已通过可选的隔离恢复路径闭合。main@6fb原路径没有被自动替换，默认README命令的原失配仍作为历史审计发现保留。后续使用者须显式选择本恢复输出。实际任务质量、泛化和速度结论没有变化：v4 fit改善但开发变差，没有新的训练优势。原审计与本恢复是先后两个独立工件。
