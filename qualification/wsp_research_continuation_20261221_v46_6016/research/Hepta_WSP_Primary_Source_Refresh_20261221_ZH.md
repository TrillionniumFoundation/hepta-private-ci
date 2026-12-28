# WSP 一手来源补充核对与 Hepta 实验含义

核对日期：2026-12-21，America/New_York。本文件只记录新检索和来源可获取性；没有执行所列外部模型实验。

## 已核实的来源

| 来源 | 本次核对所得 | 当前复现范围 |
| --- | --- | --- |
| [Nicole Koenigstein，2026-12-16](https://www.oreilly.com/radar/weight-space-programming-can-ai-agents-improve-without-training/) | 作者自述：同尺度随机方向控制远低于指定编辑；执行控制本身也可恢复表现；文章明确其单次、小模型实验范围，以及使用 IFEval 检查器反馈的限制 | 文中链接的 [radar_wsp_article](https://github.com/Nicolepcx/radar_wsp_article) 本次网页显示为空；GitHub 元数据 size=0。因此不能称已取得可复现脚本或已复现作者成绩 |
| [Alan Turing Institute 独立复现工作札记](https://www.turing.ac.uk/news/publications/replicating-weight-space-programming-writing-and-reading-neural-network-weights) | 研究者复现了小网络权重编写，同时将其能力与程序编译、输入布局识别区分；其分类任务表现低于简单模板对照 | 属于作者的独立研究结果；本次没有执行其模型或重新计算结果 |
| [WISP 官方项目](https://um-arm-lab.github.io/wisp/)及[原论文 v1](https://arxiv.org/abs/2612.29333) | 官方页面仍显示 Code Coming soon。控制器在 rollout 内运行，大模型在回合之间修改；输入历史、记忆与参数更新接口已公开 | 官方可运行代码仍未取得；不能把项目页面或另一团队的仿真实验写作官方完整复现 |
| [Lixin Xu 的 2026-12-19 实验说明](https://davidlxu.github.io/posts/2026/12/wisp-paper-notes/) | 作者公开了自建 MuJoCo 实验的 [network.json](https://davidlxu.github.io/files/wisp/network.json)，并明确其任务反馈、起始条件和模型与原 WISP 不同 | JSON 可读；其 ZIP 下载地址被当前网页检索工具报告为不可访问，不能由此说文件不存在。本次没有运行该仿真 |

GitHub 的仓库元数据核对来自 `https://api.github.com/repos/Nicolepcx/radar_wsp_article`：默认分支 main、size 0、archived false。元数据的 pushed_at 为 2026-11-20；该时间是平台返回字段，不当作文章实验发生时间。

## 对当前 Hepta 研究的具体影响

以下是根据本项目实际结果作出的研究判断，不是上述作者已经验证了 Hepta。

第一，必须把**修复既有能力的访问或执行错误**与**增加模型此前没有表示的能力**分别识别。当前真实 checkpoint 的 Q147 修改改变共享动作排序，而 body、Belief 与转移 law 的身份另有约束。因此获得更好的策略根价值，并不自动说明 First-Passage 或 Reset 电路也得到了修复。若缺失信息被固定表示合并，末层编辑无法创造该信息；这已由本项目的相同 hidden/mask 边界证明处理。

第二，直接编辑应与同输入、同目标、同保留要求的廉价替代方案比较。执行控制、固定解析策略、既有安全动作规则和传统训练都是不同对照。任何对照如果改变了可用反馈、mask、终止标准或 law，就需要另列结果，不能代替原同题对照。当前固定177的三个历史端点与新 e6 端点共享评价 law，但构造和选择总成本不同；表格只作已曝光集合的描述性比较。

第三，新 e6 的平均收益增长与部分根/内部状态退化同时存在。优化器应直接消费冻结的逐状态价值 floor 和根目标，而不能由编辑器在看到结果后自行选择成功指标。先找到有限参数族、证明其动作分段规律，再评价完整策略区间，可以明确区分“这个方向有可验证的改进”与“整个方向不足以闭合目标”。这正是本轮坐标56的4,339个F32数值域、顺序HIA读出单调性及完整根闭包排除方法的用途。

第四，预训练大模型提供语义规划，原生 runtime 提供明确的算术、所有权和回滚。大模型可以提出读出行、特征或状态电路的修改假设，但实际采用条件应由独立、固定的价值计算与完整状态检查决定。一次相同方向的回放或几个阈值样例，不替代完整参数族的覆盖证明；同样，一次成功的恢复也不替代并发、中断和真实生产采用的完整工程资格。

## 状态

本文件新增网页/仓库读取，不新增训练、Actor、DP、参数候选或设备动作。既有 WeightCode SCAN 九臂、Theta 200M 三臂及 Hepta 的实际结果仍以各自原始记录为准。没有将新的作者报告加入本地实测汇总。
