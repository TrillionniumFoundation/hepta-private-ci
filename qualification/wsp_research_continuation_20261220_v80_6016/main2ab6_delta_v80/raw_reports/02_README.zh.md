# Twig / Weight-Space Programming：源码审计与实际参数重建

日期：2026-12-21，America/New_York。上游固定版本：`k-oconnor/WSPL@a6136debe19d6bb1dc52828bebac1597322370e2`。

## 1. 实际完成的结果

**原版 Twig Transformer 重建程序成功执行一次，51 个公开轨迹工件身份全部吻合。** 从作者的零参数模型出发，46 个公开编辑及 5 次保持操作重建了 26 个 F32 数组、1,479,938 个参数，最终 38,011 个参数非零。完整工件 SHA256 为：

`196c9b6c4e598830d889d2c12190a4a888a1595d33facb027d00ba02210b69ea`

执行后，根节点用独立的 Python 标准库程序从稀疏字表示还原全部参数，不导入 Twig 或 NumPy，再次得到相同的完整工件身份。全部 9 个输出成员、13 个传输片段的版本与完整 ZIP 摘要均已核验。

另一个事件完成了作者公开记录的 **9 个原版离线检查器**：控制、作者抽样、Go、MinAtar API、任务面板、保护投影、Seaquest、Transformer 和使用量。34 份公开 CSV 与原摘要一致，原检查器全部通过。

两个结果分别支持公开编辑程序的参数可复现性及公开记录内部的可重算性。本次没有新增 Go 对局、神经网络推理、梯度步骤、优化器步骤或作者 LLM 请求，因而没有产生新的游戏胜率、语言能力或 HeptaTrader 收益结果。

## 2. 固定来源与执行计数

来源包括同一提交的 README、论文 LaTeX、编译器、公开检查器、原 Transformer 重建程序、46 份编辑源、轨迹及许可。分批来源清单和本地逐字回读清单均保留。科学输入共 71 个文件、349,841 字节；清单为 16,883 字节，SHA256：

`98fc4ed370e6f8df700fbf4adec03a00634672ea7a2055a9feffadc96f9fd92d`

封装、协议及启动器加入后，载荷为 74 个文件、387,602 字节。实际 compiler implementation ID 为：

`15066695f0ee82540bdadabbb3f4325c930595bc4a22194a1ef472e9c49494ef`

implementation ID 覆盖上游规定的实现模块集合；外层清单另行固定实际加载所需的源码，不将二者混同。公开第 13 回合被拒绝的编辑没有源码，本次没有补写或重建。51 个成功或保持行与 52 个回合编号因此并不矛盾。

原 `reproducibility/twigformer/replay.py` 的源码保持原字，`main()` 只调用一次。外层记录原入口和结果，不修改编辑结果或验收阈值。

| 操作 | 实际次数 | 含义 |
|---|---:|---|
| 原版 `main()` / 零 bank 初始化 | 1 / 1 | 从原起点执行完整公开轨迹 |
| `compile_edit` | 46 | 每份公开编辑一次 |
| 初始 `plan` | 46 | 编译后形成计划 |
| `apply` | 46 | 应用计划 |
| `apply` 内部 `plan` | 46 | 原实现再次重建计划 |
| **全部物理 `plan`** | **92** | 不能仅按编辑数报成本 |
| 保持操作 / 公开身份检查 | 5 / 51 | 逐一匹配全部公开轨迹行 |
| 原版 bank 调用 | 143 | 92 次规划路径加 51 次轨迹身份 |
| 导出后的额外 bank 往返 | 1 | 验证所有存储字与最终身份 |
| 科学 forward / 游戏 / 梯度 / 优化器 / LLM | 均为 0 | 本次只复现参数构建 |

物理调用日志有 421 个进入、返回或身份事件，108,983 字节。初始 46 次规划累计报告 57,589 次循环迭代、17,395,166 个 operations、141,297 个 rounded values 和 246,182 条 statements；应用时的 46 次重放各项总数相同，实际规划成本须将两组都计入。这些是编译器内部计量单位，不等于 CPU 指令或模型 FLOPs。

## 3. 环境与实际成本

实际使用 ROG 已安装的 Python 3.14.4、NumPy 2.3.5、Linux x86-64 little-endian。作者的 NumPy pin 为 1.26.4。本次在运行前冻结了这一兼容性轴，验收仍要求全部 51 个工件身份严格相等。结果支持此环境能重建同样参数，并非恢复了作者原环境。

- H job：`1a29bd0974b-d253-78e4`。
- 唯一执行 key：`wsp0b80-twig-transformer-rog-execute-v1`。
- 请求摘要：`18704e2df10c54dc294612c9d7f1a8c6b980516ce0e9b5afdeee2e8c4a8f7c58`。
- 终态：durable succeeded，exit 0；完整 stdout 708 字节，stderr 0 字节。

| 项目 | 实测或冻结设置 | 口径 |
|---|---:|---|
| 同 PID CPU，ZIP fsync 后 | 17.967105915 秒 | 含同 PID bootstrap，不是整个宿主 CPU |
| 主程序 wall，输出落盘后 | 17.979410782 秒 | 轨迹构建与结果导出 |
| bootstrap 与主程序 wall | 18.098179599 秒 | 不含先前云路由检查 |
| 峰值 RSS | 651,668 KiB | 结果写入前的该 PID 最大 RSS |
| affinity / nice | `[0]` / 15 | 启动回执记录 |
| 内层 CPU soft / hard | 175 / 180 秒 | 同 PID 限制 |
| 内层地址空间 | 1 GiB | 同 PID 限制 |
| 内层 wall / H wall | 210 / 240 秒 | 冻结上限 |
| 逻辑输出 / ZIP | 804,915 / 805,969 字节 | ZIP_STORED |
| 包括 ZIP 的实际输出 | 1,610,884 字节 | 完整输出账本 |
| 独立字节核验 CPU / wall | 0.138586562 / 0.141523338 秒 | 报告序列化前，无模型/编译器调用 |

H 请求还设置 CPUQuota 100% 和 MemoryMax 1 GiB。补充 systemd 观察发生在任务结束、unit 卸载之后，看到 inactive、空 ControlGroup 及默认 infinity 字段；**这不能证明运行中 cgroup 的实际限制值**。请求设置、启动器记录和事后观察分别保留，未混报为独立的运行中 cgroup 核验。

“18 秒重建”是给定公开编辑程序后的构建成本。作者原 GPT 会话、提示设计和历史实践对局成本没有被测量，不能将其归零或称为“18 秒发明该策略”。

## 4. 云资源优先与完整失败记录

先使用 HeptaRuntime 的 Colab/Kaggle 路由。Colab 正式 plan 固定 qiqian 身份、CPU 和 240 秒请求。执行器返回现有而非本任务拥有的 endpoint，结果为 `REJECTED / COLAB_RUNTIME_NOT_TASK_OWNED / not_dispatched`，runtime 和 kernel submit 均为 0，reservation 已释放。没有使用或释放那个不属于本任务的 endpoint。

随后只读查询 Kaggle，三个可见账户均为 HTTP_ERROR、ready=false。ROG 环境通过只读探测后，单独冻结操作机方案：只改变资源路线、独立目录、执行 key 和已声明环境范围，科学输入和 51 项精确验收不变。根节点与同行完成差分审阅后，才执行唯一一次轨迹。

证据包保留未执行的先前封套、目录不存在造成的首次源码写入失败、完整 Colab 请求和拒绝、Kaggle 结果、ROG 源码准入、唯一执行回执和输出传输记录。云外层命令 exit 0 没有被记作科学任务成功。

## 5. 独立参数核验

最终 `FINAL_WEIGHTS_SPARSE.json` 保存各数组形状、非零索引、U32 小端浮点字和负零信息。独立核验器只用标准库完成：输出成员集合及字节检查；稀疏索引与形状检查；26 个完整数组还原；每个数组及整个 packed tensor 工件的规范表示重建；51 个公开身份及物理操作计数核对。

全部 1,479,938 个参数字通过，负零为 0，完整工件身份一致。非零比例约 2.5684%。这是从零构建模型的最终稀疏程度，不能解释为只改动了一个已有训练模型的相同比例参数。

完整输出 ZIP 的 SHA256 为：

`66713ace823d7f6b126443160e5d1ec6f3893c57bd93a3f1bbc372e628b95926`

原版程序、独立核验器、冻结输入和协议、调用日志、实际权重及回执构成复核链。哈希只确认工件身份，不替代任务质量评价。

## 6. 公开任务记录的重算

离线事件调用原 `run_checks.py` 一次，由它执行 9 个原检查器。waited children CPU 为 0.683691 秒，supervisor CPU 为 0.002875922 秒，supervisor wall 为 0.722460049 秒，均在结果写入前记录。原 stdout 8,390 字节，stderr 0；34 份 CSV 均按公开摘要校验。

以下是作者公开记录的重算，未作为本次新的任务成绩：

| 对照 | 公开结果 | 含义 |
|---|---|---|
| Seaquest，5 次作者抽样 | Literal 均值 21.4974，Twig 46.9046，Python/NumPy 46.652 | 相对文字坐标编辑的差距，不能直接归因于 Twig 优于通用 Python |
| Go，5 次 50-pass 会话 | Python 均值 51.01%，Twig 48.16%；会话间 SD 19.36 和 14.95 个百分点 | 最佳单个候选不足以代表稳定接口优势 |
| Go 两组各删去一次会话 | 5×5 共 25 种组合，Twig 优势 7 个、劣势 18 个 | 敏感性分析；这些组合不是 25 个独立样本或配对试验 |
| 公开 Transformer 最终记录 | 4,081 / 6,000 胜局 | 本次重建对应参数，未重跑这些对局 |
| 选择性 Go 编辑 | Black 329→383→1,301 / 3,000；White 1,322 / 3,000 | 轨迹摘要保持与完整原始轨迹重放是不同证据 |

作者材料记录了失败会话、重试和连接恢复，成本比较须保留。Transformer 架构也曾依据 pilot 成绩选择，现有记录没有独立隔离注意力结构贡献。公开记录来源见固定版本的 [接口章节](https://github.com/k-oconnor/WSPL/blob/a6136debe19d6bb1dc52828bebac1597322370e2/paper/04-interfaces.tex)、[Transformer 章节](https://github.com/k-oconnor/WSPL/blob/a6136debe19d6bb1dc52828bebac1597322370e2/paper/05-transformer.tex)及原检查器输出。

## 7. 源码审计结论

Twig 把结构化权重程序交给受限编译器：作者指定坐标、切片、循环、辅助函数及部分保护条件，编译器绑定父工件、检查资源和写入权限，生成确定参数。这适合 Hepta 的 GPT 规划、HIA 编辑、运行时保存与验收流程。

源码也明确了验证范围。读出投影通过目标与保护特征矩阵建立线性约束，用 FP64 数值线性代数求解；它保护绑定的特征条件，上游表示改变或轨迹进入未覆盖状态后，需要重新验证。Affine/ReLU 的实数图结论与实际部署浮点语义要分别检查，内部 FP64 求解不意味着最终权重是 F64 存储。

本次 Transformer 是 opaque weight bank：数组及编辑身份可验证，注意力、归一化、前向和游戏语义没有全部进入同一证明。因此 51 个身份匹配不能替代完整策略证明。层名、shape 或 activation 标签也不自行证明实际状态含义；Hepta 需要绑定真实 producer、计算顺序和特征模式。依据为固定版本 [语言章节](https://github.com/k-oconnor/WSPL/blob/a6136debe19d6bb1dc52828bebac1597322370e2/paper/03-language.tex)、[验证章节](https://github.com/k-oconnor/WSPL/blob/a6136debe19d6bb1dc52828bebac1597322370e2/paper/06-verification.tex)及本包固定实现源码。

## 8. 对 HeptaRuntime / HIA 的落实决策

Hepta 当前主要缺口是编辑目标与整条策略收益的连接。[196 维实验](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ee71992b317f7af6de27b6fd554d91e5303804c3)和[精确 QP 核验](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e487315222cf4c4400308b0c27ab33eb4a667676)已经显示：局部误差下降、半径满足及求解接近最优，可以与收益下降同时发生。Twig 改善编辑执行层；全局 NDU 改进仍需本项目自己的状态、成本与风险契约。

| 环节 | 应实现的行为 | 已有基础与待补项 |
|---|---|---|
| 理解模型 | 张量关联真实状态编码与 Call/Put/STOP/Continuation | 已发现共享读出及不可见状态，需要逐项绑定实际消费路径 |
| 规划 | GPT 提出有限修改假设，声明父版本、目标、支持域和资源 | REA 元数据辅助定位；仍需因果与行为检查 |
| 编辑 | HIA 生成确定字写集合，按 F32/F64 实际存储差值验收 | 已有小内核资格和 F64 事务，完整融合未完成 |
| 验证 | 实际 producer winner、DAG 策略价值、费用、风险共同验收 | 仅参数半径或 MSE 不够 |
| 全局目标 | 固定分布混合及 NDU；共享风险阈值或更强分布门 | 逐世界 CVaR 不升不自动推出混合 CVaR 不升 |
| 回滚 | 父版本 CAS、完整快照、字核对和失败恢复 | 已验证独立 F64 回滚；跨张量原子性待补 |
| 成本 | 计入 plan、apply、forward、teacher、验证和失败 | 本次 46 编辑实际有 92 plan |

固定隐藏表示时，147 维输出层可建立动作间隔、单步优势及共享风险阈值约束。修改 Belief 或状态表示后，须重新核查特征与状态覆盖。First-Passage/Reset 验收需要包括停止、继续、重置后状态和费用；Call/Put 需要保存双通道符号及竞争关系；NDU 则把收益、风险、调用成本、编辑成本纳入同一冻结目标。这些是基于审计的工程判断，不是当前已经全部集成的能力。

全局风险推导见 [NDU 数学结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/92ae30808e83e2de9daf9c642c99aa8cfef5caef)；实际参数事务见 [HeptaRuntime F64 回滚](https://github.com/TrillionniumFoundation/hepta-runtime/commit/323844955219b62b509b3e8b7bf3c1507b053544)。

## 9. 交付边界与复核入口

已完成固定上游来源、9 个记录检查器、全部公开成功/保持轨迹的真实参数构建、完整 F32 字导出与独立重建、资源和失败账本。

仍须推进新的任务质量重放、同信息及同预算 BP 对照、GPT 从实际 Hepta 权重定位缺陷的稳定成功率、全模型语义验证、HeptaTrader 未来窗口和全 HIA 原生事务/质量门集成。本次研究没有改动生产权重、服务或交易动作。

- [上游固定提交](https://github.com/k-oconnor/WSPL/tree/a6136debe19d6bb1dc52828bebac1597322370e2)
- [原 Transformer 重建](https://github.com/k-oconnor/WSPL/blob/a6136debe19d6bb1dc52828bebac1597322370e2/reproducibility/twigformer/replay.py)
- [原轨迹](https://github.com/k-oconnor/WSPL/blob/a6136debe19d6bb1dc52828bebac1597322370e2/reproducibility/twigformer/trajectory.txt)
- [原公开检查入口](https://github.com/k-oconnor/WSPL/blob/a6136debe19d6bb1dc52828bebac1597322370e2/reproducibility/run_checks.py)

完整证据包保存来源、协议、原始结果、最终稀疏权重和失败记录。上游材料保留 PolyForm Noncommercial 1.0.0 和 Required Notice，研究副本与产品实现分别管理。
