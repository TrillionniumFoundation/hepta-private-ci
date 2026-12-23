# HCSN 仓库结构与实现复核

日期：2026-12-22（America/New_York）。基准提交：
`f3f73e2a24371ddea2d72e50733649bb4c50d298`；基准树：
`c815337cc5bd7f234b145acf101044563babafc5`。

**当前仓库已具备连续边界网络、原生反向传播和真实比较实验的研究实现。**
本轮工作应延续这些实现，并分别记录研究资格、任务效果与产品接入。
已有 PEN 产品消费路径不能作为 QVI／reflected 网络已接入产品的证明。

## 1. 覆盖范围与置信边界

本次完成的是 **full inventory：固定 main 的完整路径／blob／mode 清单，
以及远端 heads 名称与 tip 清单**。语义审阅聚焦 HCSN、神经元、训练及相关产品依赖；
没有逐行审阅每个文件、遍历全部历史版本或执行全部分支与 crate。
历史报告保存的测试数与训练结果不计为本轮新执行。

| 覆盖对象 | 本次统计／动作 | 可支持的判断 |
| --- | --- | --- |
| 固定 main | 17,829 个 tracked blob 路径，17,174 个不同 blob 对象 | 全部跟踪文件的结构覆盖；同一 blob 可有多个路径 |
| 远端 heads | 5,863 个；宽筛选命中 246 个，其中 244 个名称含 `hcsn` | ref 清单覆盖，不等于这些分支均已语义审阅 |
| HCSN 重点源码 | 核对 QVI、reflected、原生导数、比较训练、原金融通道和 PEN 消费路径 | 对具体模型与调用链的有界判断 |
| 指定 Markdown | 35 份文件、155 个本仓相对链接 | 检查目标在 main 树及审计时工作树是否存在 |
| 新 normalized 源码 | 静态复核与 19 份继承源码身份校验 | 未发现文档规定入口中的阻断性缺陷；不代替运行证据 |

宽筛选正则为 `hcsn|rrsnn|rollover|continuous[-_]?spik`；
两个仅由 `rollover` 命中的分支不纳入 HCSN 源码深审。
`REPOSITORY_INVENTORY.json` 的 `hcsn_name_matches=246` 是该宽筛选口径，
不是字面包含 `hcsn` 的数量。

主要目录的 tracked blob 路径数如下：

| 目录 | 路径数 | 目录 | 路径数 |
| --- | ---: | --- | ---: |
| `codex-rs` | 10,417 | `research` | 4,957 |
| `tools` | 732 | `qualification` | 689 |
| `docs` | 244 | `scripts` | 191 |
| `.github` | 159 | `sdk` | 118 |
| `apps` | 93 | 其余根项合计 | 229 |

按扩展名，含 6,961 个 Rust、1,654 个 Python、1,243 个 Markdown 和
13 个 `.hia` 文件；746 个路径包含 `hcsn`。
13 个 `.hia` 路径均在 WSP 研究目录。这是扩展名统计，不能用来否定
Rust 后端或其他形式的 HIA 实现，也不能据此认定已存在完整 HCSN 的 HIA 执行链。
完整统计与原始索引见
[REPOSITORY_INVENTORY.json](REPOSITORY_INVENTORY.json)、
[main_tree.json.gz](main_tree.json.gz) 和
[remote_heads.tsv.gz](remote_heads.tsv.gz)。

## 2. 已有实现与产品边界

| 部分 | 已确认的实现 | 本次判断的边界 |
| --- | --- | --- |
| QVI 神经元 | [hcsn_qvi.rs](../../codex-rs/hepta-neuron/src/hcsn_qvi.rs) 有 166 参数、8 单元、人口概率律与移动边界的 CPU 推理 | 源码明确为 research-only，未承担 selection、admission、publication、activation，且不兼容 HCSNPD01 |
| Reflected 网络 | [network.rs](../../tools/hcsn/reflected_network_20261221/network.rs) 用旧边界驱动 Call／Risk、递归与层间边界信息，并以有界目标松弛更新边界 | 独立反射上壁研究 profile；不能与原 QVI、原金融模型或 PEN 共用结论 |
| 原生导数及训练 | [qvi_sensitivity_20261221](../../tools/hcsn/qvi_sensitivity_20261221/) 与 [reflected_network_20261221](../../tools/hcsn/reflected_network_20261221/) 已有 tangent／reverse 和真实训练证据 | 历史保存的 750 项整网、134 项局部导数检查不属于本次重跑 |
| 原金融通道 | [boundary_channels_20261221](../../tools/hcsn/boundary_channels_20261221/) 已有原 He–Xiong 通道的近边界稳定求值 | 不能把这部分既有工作重新宣称为本轮首次实现 |
| 产品消费路径 | [hcsn_pen_model.rs](../../codex-rs/hepta-agentd/src/hcsn_pen_model.rs) 经 artifact owner／Replay 消费 HCSNPD01 | 确认的是 PEN 消费路径；`lib.rs` 导出 QVI 模块不等于 agentd／NDU 已分派该网络 |

QVI 每单元除边界外仍保留 40 个 active 槽、8 个不应期 age 槽与一个 escape
状态；按这组状态计数，8 单元共 400 个标量。**层间只传边界不等于神经元内部
只有一个标量。** 算力和内存比较必须包含人口律、反向传播及候选评估成本。
这些模型、数据格式和产品职责的区别以对应源码为准。

两个新分支的只读差异也已定位：

- `fix/hepta-hcsn-file-loader-20261221-518996`，
  tip `8f02921ee7593313dc5dadc42171668924626543`，相对基准 main ahead 9／behind 464。
- `fix/hepta-hcsn-parameter-partition-20261222-518996`，
  tip `8220f2c4b3744d0b38f415c1068c4b1d0224f9e6`，ahead 10／behind 464。

它们涉及 PEN 文件装载、cell-head artifact、参数分区、agentd 启动及资格记录，
不能充作 reflected normalized 续研源码。此次没有合并或删除分支；
后续接入应按功能依赖和实际差异评审，避免将整段分叉历史一并纳入本研究。

## 3. 已有实验能证明什么

原三臂匹配比较已在 Colab CPU 完成一次实跑，源、输入和结果身份保存在
[RESULTS_REVIEW_ZH.md](../../tools/hcsn/reflected_comparison_20261221/RESULTS_REVIEW_ZH.md)
及其关联归档中。32 个有效参数可变，134 个原始参数固定；本表仅复述历史结果。

| 路线 | Development CE | 正确数／1,495 | 训练窗口秒数 |
| --- | ---: | ---: | ---: |
| 公共 initializer | 0.8831609065662771 | 1,135 | — |
| BP + 八点搜索 | 0.8825013837894863 | 1,133 | 17.048734187 |
| Direct + 八点搜索 | 0.8831634244285529 | 1,133 | 18.219592977 |
| Plain BP | 0.8825013837894863 | 1,133 | 2.783270812 |

原试验没有显示 Direct 的质量或训练时间优势；BP-search 与 plain-BP 的
24 个检查点及终点逐字节一致。Direct 避开 body VJP，但仍有 forced-law、
回归及候选前向成本。共同的方向范数上限没有保证实际提议同长，
因此新增归一化 BP 是有明确动机的独立续研。

[历史多模态比较报告](../hcsn_audit_20261221/HCSN_HX_Prior_Comparisons_20261221_ZH.md)
还保存了 Digits、HAR、Flickr8k、笔迹、RAVDESS 和 Tiny Shakespeare 等对照；
其中的 HX profile 与当前 QVI／reflected 模型不同，部分金融通道变体落后于
attention 或 leaky 基线。它们既不支持“此前从未做过多模态实验”，也不支持
当前网络普遍优于 Transformer／SNN。本节没有重跑这些历史实验。

## 4. 三个历史断链与新的续研入口

审计仅覆盖：

- `research/hcsn_audit_20261221/*.md`
- `tools/hcsn/reflected_network_20261221/*.md`
- `tools/hcsn/reflected_comparison_20261221/*.md`

155 个相对链接中，152 个目标在基准 main 和审计时工作树均存在，
3 个在两者均不存在。已区分文件、目录及 fragment；存在的目标中含 3 个目录。
没有“Git 中存在但未检出”的目标，也没有锚点或 fragment 链接。
49 个外部／绝对链接不属于此核验范围。具体缺失项如下，行号对应本次基准内容：

| 来源 | 行 | 缺失目标 |
| --- | ---: | --- |
| `research/hcsn_audit_20261221/RESEARCH_REPORT_ZH.md` | 303 | `tools/hcsn/reflected_normalized_bp_20261221/README.md` |
| `tools/hcsn/reflected_comparison_20261221/README.md` | 29 | `tools/hcsn/reflected_normalized_bp_20261221/` |
| `tools/hcsn/reflected_comparison_20261221/RESULTS_REVIEW_ZH.md` | 124 | `tools/hcsn/reflected_normalized_bp_20261221/` |

旧目录在固定 main 中缺失；244 个 HCSN 名称的 ref 清单及有界提交检索
未定位其发布。这不足以证明所有历史对象或所有本地副本均不存在。
旧报告所称“已准备”也不能替代可取得的源码。

当前可复核的新研究入口是
[reflected_normalized_bp_20261222](../../tools/hcsn/reflected_normalized_bp_20261222/)。
它具有自己的源码身份，不冒充找回了旧目录。
建议更新当前比较 README 的导航，说明旧源码未定位并链接新入口；
冻结的旧研究报告和旧结果复核继续保留原文。本节记录的是导航修复前的基准快照，
不会把后续入口修复误写为历史报告原本没有断链。

## 5. 新 normalized 源码静态复核

在 [run.py](../../tools/hcsn/reflected_normalized_bp_20261222/run.py) 规定的控制路径中，
未发现阻断性缺陷。19 份继承源码 SHA256 全部匹配
[SOURCES.json](../../tools/hcsn/reflected_normalized_bp_20261222/SOURCES.json)。
本节只记录静态审查与身份核对；没有新增训练、数学扫测或完整工作区测试。

[batch.rs](../../tools/hcsn/reflected_normalized_bp_20261222/batch.rs)
拒绝非有限有效梯度，零梯度保持不动。非零方向采用
`D = -0.01 * (g / maxabs(g))`，先除再乘可避免对 subnormal 最大值取倒数造成
溢出或提前乘法下溢。固定的是 **L∞ 范数 0.01**，不是 L2 范数；
搜索系数、合法性约束和增益安装还会影响实际更新。
原全 166 参数／输入 VJP 保留在原梯度记录中，归一化另有 receipt，
134 个固定参数继续沿用原候选／安装保护。

`run.py` 核验输入身份，并验证原始未归一化 preflight 的
complete／passed 状态及无在途工作。一个需要保留的接口条件是：
**直接调用 raw binary 的外层 owner 必须承担这些完整校验。**
原生入口虽然绑定 initializer 字节，但继承的 FIT／DEV 读取主要校验结构和标签；
继承的 preflight 消费检查也不解析全部成功状态。绕过 wrapper 时，不能只凭
硬编码 parent commit、PASSED 标记或 SUMMARY 文件存在就声明完整身份绑定。

实际样本语义如下：

| 项目 | 实际范围 |
| --- | --- |
| fit fixture | 可用 5,999 行 |
| 本轮训练 | 24 轮 × 32，合计 768 个互异样本，来自前 1,000 行 |
| 行选择公式 | `(37 * (32 * round + j) + 17) % 1000` |
| fit selection panel | 256 行，完全属于上述训练样本子集 |
| development | 1,495 行，此前已暴露，不参与本轮方向／候选选择 |
| 单样本时间信息 | 8 个原始观测点，每点重复 10 次，共 80 个数值步 |
| 初始化与检验范围 | warm start；不是独立测试或从头训练 |

因此，不能把此轮描述为“训练 5,999 个样本”或“每样本 80 个独立时间观测”。
`run.py` 默认执行新的 normalized 臂；与旧 Colab 计时比较时，
还须有同一 host 上各臂的实际重跑及成本记录，才可讨论训练时间差异。

## 6. 建议的整理与后续验收

1. 更新当前导航并保留旧报告；对缺失源码使用“本次未定位”的证据措辞。
2. 复用已有源码模块，以 profile、commit、参数分区和数据角色标注每项结果。
   目录副本、历史 blob 与分支数量不应直接计为待完成 blocker。
3. 分支整理先建立功能／依赖／验证状态表；保留可复核身份，
   不依据命名相似或分支数量批量合并、删除。
4. QVI／reflected 的产品工作单独验收格式、模型选择、装载、资源界限和真实调用链；
   PEN 路径存在或单元测试通过均不能代替这一端到端证据。
5. 新实验 owner 绑定源、输入、二进制、执行环境与完成状态；
   partial／unknown 保持原状态。HIA 的贡献由数值合同及实际执行回执确认。
6. 把数学／导数资格、匹配训练实验、独立泛化和规模化速度分别列为验收项；
   当前证据不支持“所有科研与产品 blocker 均已闭合”。

精简机器摘要见 [REPOSITORY_REVIEW.json](REPOSITORY_REVIEW.json)。
本节及该摘要不包含主机家庭路径、邮箱、账户或凭证信息。

## 7. 三个新提交的定点复核

对下列三个**固定 commit 的直接父提交差异**，另行核对了完整改动路径清单、
生产接口源码、测试代码及分支保留的小型资格 JSON。
六份新增源码／文档由完整补丁重建后，其 Git blob 身份与对应树一致。
本次没有重跑分支测试，也没有展开其二进制资格归档；这里的通过数均为既有记录。

| 固定提交 | 直接父提交 | 实际新增内容 | 保留记录的范围 |
| --- | --- | --- | --- |
| [8f02921e…](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8f02921ee7593313dc5dadc42171668924626543) | `c4fe09f91c3d4082885ac3dabacdd0e80c0ea59b` | 5 个改动路径；给 `HcsnPenPhaseV1` 增加 `load_file`、错误类型、测试与说明 | 小型 gate JSON 记录一次成功执行，11 项通过，其中 7 项是文件装载案例 |
| [8220f2c4…](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8220f2c4b3744d0b38f415c1068c4b1d0224f9e6) | `8f02921ee7593313dc5dadc42171668924626543` | 6 个改动路径；增加原生 PEN 参数分区、完整图像重组与 `load_partition` | runtime projection 记录一次调用、19 项通过；原预测器未改，无网络、owner 或性能资格 |
| [1f152432…](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1f15243283b0e26380b466642b73bb41bd0153e0) | `8f02921ee7593313dc5dadc42171668924626543` | 13 个改动路径，全部位于该参数分区 qualification 目录；含 Python codec、证明、实验与证据 | outcome 记录 241 个案例、10,664 个字节逐一覆盖及精确还原；未执行 native 推理 |

两个参数分区提交是共同父提交的不同后续，不能将它们误写成一条连续合并历史。
三者都围绕既有的 **24 单元、10 类、8 观测点 HCSNPD01 PenDigits 后端**；
它们与本轮 8 单元、166 参数的 QVI／reflected 研究模型不同。

### 文件装载和参数重组具体完成了什么

文件装载接口接受调用方已打开的普通文件与独立模型 pin，在既有非阻塞共享锁下
先检查固定长度，再读取、验证 EOF／长度并调用原 decoder；成功返回完全拥有参数的模型。
它不自行发现路径、选择模型或取得 serving 权限。

分区将 10,664 字节原图像分成 **8,264 字节 shared + 24 × 100 字节 cell**，
含全部归一化参数、相位表、embedding、gain、readout 和 intercept。
Rust adapter 检查至多 8,192 字节的 canonical manifest、独立 manifest／model pin、
逻辑预算与各组件长度和内容，再恢复原字段顺序；`load_partition` 随后调用未改的
原生 f32 decoder。组件回调的存储权限、I/O 限制和已发生的副作用仍由调用方负责。

这个接口支持既有参数的精确保存与重组，没有给出新的参数学习或训练加速结果。
shared 部分约占原图像的 77.5%；25 个逻辑组件本身也不提供吞吐收益证明。
Python 分区记录中的 float64 诊断保留了四个超过 0.003 的 logit 偏差，
并明确不作为 native-f32 等价证据；原生版本的测试则要求重组前后原八行的
80 个 f32 logit 位模式、类别与 spike count 一致。
相关范围在上述固定提交的文档、测试和资格 JSON 中可复核。

### 对产品集成判断的影响

通过 Git 树对象直接比对，以下两个文件在 **pinned main 和三个新 tip 中身份完全相同**：

| 文件 | 相同 Git blob |
| --- | --- |
| `codex-rs/hepta-neuron/src/hcsn_qvi.rs` | `2494aed61430e9b3b712dd669d8b1e8de253cc67` |
| `codex-rs/hepta-agentd/src/hcsn_pen_model.rs` | `bfcfb952621d4603b6853455ffb329663b501336` |

因此应补充承认分支上已有 PEN 装载／分区／重组适配器，同时保留原结论：
当前核对到的产品消费路径是 PEN；QVI 仍有明确的 research-only 边界；
这些提交没有新增 QVI／reflected 的 agentd 或 NDU 分派。
三个 tip 也不含本次核对的 `reflected_network_20261221/network.rs` 与
`reflected_comparison_20261221/training.rs` 路径，不能当成 normalized 续研的替代实现。
本轮仅增加审计证据，没有合并这些分支。
