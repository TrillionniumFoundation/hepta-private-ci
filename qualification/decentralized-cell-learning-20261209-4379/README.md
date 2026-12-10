# Hepta 去中心化 Cell 学习：研究原件与准入部件

本目录固定了此次审计得到的可复算研究材料：线性权重编辑的可行性内核、已有 SCAN 实验的完整 BP 对照、Cell 路由与 Circuit 稳定性推导，以及一个冻结 HIA 整数检查程序的正式证明与原生执行。当前交付属于 qualification 研究组件，尚未连接生产 Cell、在线训练入口或链上奖励。

仓库基线为 `7b19b2269f57776d464d0f5364dd601a2765ba2b`。所有修改限于本目录。相邻的链侧研究改动在 [Trillionnium-Chain draft PR #1090](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1090)，其准入与共识边界应单独审阅；[原发布回读](audit/chain_publication/PUBLISH_DELIVERY.json) 固定 head `e88f40b549bc7ed5c27157279fb11ee54b516926`、tree `48166a8ad5eb9c712826829a11cdadc969d7a839`，该 PR 的目标是已有研究分支，未激活 main。

## 已有证据与适用范围

| 组件 | 已完成的工作 | 证据边界 |
|---|---|---|
| 固定特征权重编辑 | 最小范数精确解、不可行性见证、Rust checked-i128 内核、独立 Fraction oracle；当前格式化源码通过 Rust 8 项、Python 13 项、相同冻结 153 例跨语言对照 | 有限固定特征与有限 guard；整数容量超限为不确定。零模型调用的代数检查不能代表训练速度或全局保留 |
| 公开 SCAN 对照 | 回收三种 BP 方法的完整终态、24 次 checkpoint check、原预测与标签；独立复算 2,199 项身份、算术及数组断言 | 803,975 参数的公开单实例；2,568 新任务、1,000 旧任务。2,199 是断言数，不能当作新增模型样本 |
| Circuit 数学 | softmax 混合增益上界、共同参考点与延迟历史收缩、保持路由总质量的 clone 分裂、删除扰动上界、编辑向 DAG/固定点/argmax 的传播界 | 依赖已声明的域、增益、共同加权范数、调度和延迟假设；没有把这些假设当作真实模型已具备的性质 |
| HIA `row_gain` | 同一 Core/object/ELF 的独立精确证明、35 例原生控制与正式服务的三项 claim；正式 baseline/candidate 各完成同一 35 例 | `outcome=unchanged`、`adopted=false`。证明对象是一个固定整数检查函数，未证明学习收益或代码优化 |
| 网络增长与 PoUW | 固定函数空间的 oracle 增益、非 IID 联邦 ridge 充分统计、功能新颖度、条件性单调采用的限定推导 | 能力真实性、长期净效用、隐私和共识激励仍需集成与科学验证；可观察轨迹不足以唯一识别 teacher 的内部机制 |

## 阅读入口

- [线性编辑推导](weight_space/WSP_ADMISSIBILITY.zh-CN.md)、[当前源码冻结](weight_space/SOURCE_FREEZE.json)、[当前格式化源码实测资格](weight_space/native_formatted_v1/FORMATTED_NATIVE_QUALIFICATION.json)。
- [完整 BP 结果、成本与公平性分析](bp_comparison/BP_COMPLETED_COMPARISON.zh-CN.md)、[2,199 项原始独立审阅](bp_comparison/BP_COMPLETE_INDEPENDENT_REVIEW.json)。
- [路由与异步收缩](circuit/router_gain_derivation.zh-CN.md)、[编辑误差传播](circuit/edit_circuit_perturbation.zh-CN.md)、[HIA 正式结果与信任边界](circuit/hia_closure/STATUS.zh-CN.md)。
- [网络增长和 PoUW 设计](design/NETWORK_GROWTH_AND_POUW.zh-CN.md)、[Cell/Circuit 源码映射](audit/cell_circuit_source_map.zh-CN.md)、[链侧审计](audit/CHAIN_AUDIT.zh-CN.md)。
- [权重编辑剩余条件](weight_space/component_blockers.json)、[Circuit 剩余条件](circuit/component_blockers.json)、[独立审阅](independent_review/)。这些组件清单保留具体的科学、集成和协议边界。

## 当前源码与历史执行身份

`weight_space/` 顶层的三个 Rust 文件是通过仓库 formatter 后重新编译、重新验证的当前入口；Python oracle 维持 v3 原字节。新资格没有复用旧二进制的身份。

| 身份 | SHA-256 |
|---|---|
| 当前 `edit_admissibility.rs` | `836a7f50173434aaef62b45f85470d7d2fccabe55ed012e18296ee50d9e949b7` |
| 当前六文件 source freeze | `7a279076132c48f1c275ac231b810c6554f1d378edae11f9105f789b548d42df` |
| 当前实测二进制 | `4dbf6bfafa5fabe1d6ad5793ade907e5be97516c0208878f12dd8e6bf7281560` |
| 当前实测资格报告 | `412247ce26ed0ecd6f779a3aacfc760b21771fa20add93302ce5d4a0cd88d0c9` |
| 共同 153 例输入冻结 | `41df75ec9e658c350834cf85c5196b34e9f67f8d7be49477faf346cdc853467b` |
| 旧版 Rust 源码 | `27a3fd20f4b40746813d7e47090e80958b15bb187198ee28ed268ac8be713a75` |
| 旧版实测二进制 | `55497a89313afe98ea2d32441589935b34f8e07a228cc1e17dde480f5a0caf2d` |

当前资格实际使用 Linux、rustc 1.95.0，以及基线原始 `justfile`、`scripts/format.py`、`scripts/just-shell.py` 构成的隔离 formatter fixture，运行 `just fmt` 和 `just fmt --check` 后执行 8 + 13 + 153 检查。该 fixture 只改变当前研究入口，未格式化旧基线或历史原件。完整命令、耗时、日志摘要及原 formatter 字节在 `weight_space/native_formatted_v1/QUALIFICATION_BUNDLE.zip` 中。

旧版 v1、v2、v3 来源、先前 verifier 的 malformed-input 修复及失败历史继续保留。为了保留已执行字节，并防止 changed-`.rs` formatter 改写历史，旧 `.rs` 源和旧全目录快照收入 [EXECUTED_WEIGHT_SOURCES_BEFORE_FORMAT.zip](weight_space/history/EXECUTED_WEIGHT_SOURCES_BEFORE_FORMAT.zip)。旧 `WSP_ADMISSIBILITY` 报告、`SOURCE_CHANGE_NOTE.json` 和 `native_v3_snapshot/` 中的哈希属于旧执行域。历史文件不是当前源码身份的替代物。

`circuit/SOURCE_FREEZE.json` 固定 45 个最终文件；`circuit/HISTORY_FREEZE.json` 固定 59 个历史文件。历史旧失败与正式完成原件分开保存，冻结内容均按原字节导入。`.o`、`.so` 是该证明所绑定的原始 artifact，不能按名字重新编译后冒用原收据。

## SCAN 结果与完整成本

原模型在最终集合为新任务 0/2,568、旧任务 996/1,000。原结构化编辑 replay 为新任务 2,563/2,568，旧任务 996/1,000，257 个参数改值。完整 BP 网格下，embedding/head 的主要与严格规则都选择原模型；全参数 BP 主要选择为 2,561/2,568、992/1,000，严格规则选原模型；稀疏 BP 的两种规则都选择 2,557/2,568、996/1,000，152,718 个实际改值。

两个 rulegen 方法的拟合数据与最终新/旧集合分别重合 684/170 个 command ID。剔除这些 ID 后，全参数与稀疏 BP 分别正确 1,877/1,884、1,873/1,884 条新命令。公开任务、拟合交集与原编辑的任务结构先验必须一并解释，不能称为同信息盲测。原编辑原预测数组未包含在回收归档中；它的指标已核对原始结果、身份与计数一致性，未声明逐样本重算。

| 实际阶段 | 整阶段 wall，秒 | 专用 cgroup CPU，秒 |
|---|---:|---:|
| 原编辑已知程序 replay，完整 CLI | 179.3681 | 489.4438 |
| embedding/head 完整 BP 网格 | 345.3891 | 1,026.7950 |
| rulegen 全参数完整 BP 网格 | 6,448.2948 | 24,514.9097 |
| rulegen 稀疏完整 BP 网格 | 8,940.1696 | 32,523.5831 |
| 三种 BP 共享最终读出 | 111.2195 | 242.5109 |

原编辑真实 update 为 128.0504 秒，外层为 179.6895 秒；三臂 BP 网格与共享读出的阶段 wall 合计 15,845.0731 秒、CPU 合计 58,307.7988 秒。合计 wall 不是跨任务日历耗时。原程序历史合成、候选搜索与失败成本未知；单次执行也没有计时方差，因此本目录没有宣称通用端到端训练倍率。

## 完整性校验与只读复算

从本目录运行以下命令。Python 需 3.10+；完整数组复算另需 NumPy。第一条只使用标准库，校验完整文件集、大小与 SHA-256；`SOURCE_MANIFEST.json` 自身由 Git commit 绑定，不递归包含自己的摘要。

```sh
python3 -B verify_sources.py
```

原 BP 的 22 份 JSON 以 `BP_ORIGINAL_JSON_v2.tar.xz` 无损封装，三个预测 NPZ 与原始 sealed input 保留原 ZIP；SHA、ZIP CRC 与成员原字节均已核对。原 629,799 B JSON ZIP 完整保留在原 `e02b7677…` Git 历史和用户审阅包中；当前 139,780 B TAR/XZ 的 22 个成员逐一与原 ZIP 相同，包装变化与两种身份见 `bp_comparison/archives/BP_ORIGINAL_JSON_v2_REPACK.json`。下面只解包固定原件并重算原数组，不调用模型或训练。选择一个尚不存在、位于本交付目录之外的输出目录：

```sh
python3 -B verify_sources.py --extract-bp /tmp/hepta-bp-readback-4379
python3 -B bp_comparison/review_bp_evidence.py \
  --archive /tmp/hepta-bp-readback-4379/v2 \
  --editing-root bp_comparison/official_edit \
  --predictions-root /tmp/hepta-bp-readback-4379/predictions \
  --split /tmp/hepta-bp-readback-4379/sealed_input/data/split_sealed.npz \
  --out /tmp/hepta-bp-readback-4379/BP_REVIEW.json
```

预期 JSON 中 `all_checks_passed=true`、`checks_count=2199`、`raw_prediction_audit.performed=true`（终端摘要使用 `checks`）。输出含调用者的实际绝对路径，因此移动目录后的 JSON 字节摘要可以不同；原始输入摘要、数值结果与断言必须相同。`ASSEMBLY_VALIDATION.json` 记录原 ZIP 布局的实际只读复算；`bp_comparison/archives/ARCHIVE_REPACK_VALIDATION.json` 记录当前 TAR/XZ 布局的成员等价与同一 2,199 项复算。两者均不新增模型实验。

### 独立内核的复现入口

以下只用于有意重现当前原生资格。它是独立研究模块，未加入 `codex-rs` Cargo workspace；本次已经按上面的当前源码身份完成实测。编译产物放到交付目录之外：

调用方必须解析 CLI 的明确结果状态。其进程可能以 exit 0 返回 `error NumericalRange`；这表示有界整数计算未能给出结论，不能把进程成功退出当作编辑获准。

```sh
mkdir /tmp/hepta-native-recheck-4379
cd weight_space
rustc --edition=2021 --test edit_admissibility.rs -o /tmp/hepta-native-recheck-4379/edit_tests
/tmp/hepta-native-recheck-4379/edit_tests
rustc --edition=2021 edit_cli.rs -o /tmp/hepta-native-recheck-4379/edit_cli
python3 -B -m unittest -v test_edit_admissibility.py
python3 -B run_native_controls.py \
  --binary /tmp/hepta-native-recheck-4379/edit_cli \
  --out /tmp/hepta-native-recheck-4379/native_controls.json
```

HIA 正式资格依赖冻结的 installed checker、Safe Core/x86/ELF 模型、Z3、SysV caller 与 loader 假设；其精确请求和结果在 `circuit/hia_closure/official/`，独立脚本和 SMT 原件在同目录。请先阅读 `STATUS.zh-CN.md` 的信任边界，再决定是否重现远程服务操作。归档中的历史修复脚本是执行记录，不是本交付的自动安装入口。

## 交付约定

`SOURCE_MANIFEST.json` 是当前目录的最终身份清单；`INITIAL_COPY_MANIFEST.json` 与 `ASSEMBLY_COPY_RECORD.json` 记录历史复制事件，早期 destination 的摘要可能被后续明确记录的版本取代。原件中的绝对路径和旧状态保持原样，阅读时以本 README 的相对路径入口和各自 freeze 为准。

后续应首先把一个真实固定特征 CellHead 接入候选生成、拒绝不可行编辑、完整 Circuit 回放、成本计量与采用事务，再验证共同输入与预算下的净效用。开放科学与协议条件保留为明确的后续验收对象；本目录中的 source artifacts 和准入部件不等同于去中心化 foundation model 已实现。

## BP 归档体积修复

原发布提交的 JSON ZIP 为 629,799 B，超过现有 512,000 B 单 blob 上限。后续提交将完整相同的 22 份 JSON 改用 139,780 B 的 TAR/XZ 容器；没有改动阈值、allowlist、原 10 个提交或数据成员。`verify_sources.py` 在创建新输出目录前检查 TAR 的相对路径、重复成员、普通文件类型和总展开大小，并按原 `v2/` 布局逐文件输出。原 ZIP 外层 SHA 不移植给新容器。
