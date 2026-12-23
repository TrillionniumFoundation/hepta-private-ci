# Cell 系统审计与修复增量：2026-12-23

本目录接续固定 c7828c2 研究发布线，保留旧源码冻结、失败记录和归档。主线审计以 e5514004 为基线；发布前核对的 main 17568f4 只新增 HCSN 研究，不改变本次所审 Rust/docs 路径。完整源码发布关系见 `SOURCE_PUBLICATION.json`。

| 目录 | 本次新增结果 | 明确范围 |
|---|---|---|
| `canary/` | 旧实现六项回归全部 FAIL；修复后 86 测试 PASS，fix/fmt exit0 | 累计回归不可回退、迟到分类重算成功数；终止统计为保守下界 |
| `persistent_frame_validation/` | 完整成功帧校验；旧16故障子例、修复7测试；真实重编译、43边界/173调用、四进程owner恢复 | 修复宿主transport；HIA源、ABI、schema不变；未知原请求保留 |
| `colab_transport/` | 实际Colab CPU运行3组测试/22调用，产物完整下载验真，任务runtime已释放 | 有限功能资格；未在云端编译、训练或运行完整owner |
| `journal_transition/` | 原版8故障失败；修复后330测试PASS，最终字节与测试/独立审查一致 | live/cold共用完整转移校验；旧日志格式不变；记录真实产品消费断点 |
| `bounded_uniform_v1/` | 固定float64状态候选；128前缀/12拒绝PASS；真实Colab 12×512、12臂；独立重放73,728动作并核对144分数 | 开发D、声明生成参数；不同总成本；新训练/native/E均0；HIA和产品owner仍待接入 |
| `asynchronous_stability/` | 条件性异步增益/扰动界、独立复核、381条精确轨迹/46,479项检查 | 数学资格；未证明生产调度前提或任务收益 |
| `asynchronous_stability/switched_extension/` | 在线切换共同度量／变化扰动／驻留推导；432网格轨迹、69,879检查；新增HIA核695真实调用 | 分别稳定不能推出任意切换稳定；共同历史窗已独立复核；原生小核资格不代替产品集成 |

源码修复已经推送：主线候选 canary `57a3fc0`、规范 `b0d63e3`、journal `4ff2b138`、实际产品消费规范 `b6113f5`（PR #8792）；七族数值源码 `bddd9d8`。最新研究分支原先冻结的 runtime 与被修复的 cbae9bf 文件一致。修复源可直接采用新提交，旧实验仍指向原身份。

当前推荐方向：一套执行与状态生命周期合同、四种内核家族、七个功能谱系和可调整实例数。保留现有owner/journal/readback/预算，先让现有neural slot的提交状态和输出被真实Agentd评分消费，再解耦Sparse专属状态与重放；新增真实persistent kernel后必须经过实际消费者及冷恢复。七名称与11值CellRole枚举属于不同层，当前联合学习实验主要实际更新MEM/PRED。

最新研究的进展与缺口同时保留：gate-pair 18,305真实调用/6,144owner宏事件/12冷重放零新增调用；独立风险核262,148真实调用；joint belief、rollout、精确Uniform参考均有具体实现。但joint-risk的S损失0.010728386仍高于强margin的0.010703933，E=0；Uniform有理参考最多8步；本轮新增固定存储近似已跑通512步D。数值一致与恢复PASS不代替未来任务增益。

后续验收顺序为：live/cold转移判定一致→第二状态的真实owner和产品消费→带因果读集的CTRL/MEM/PRED链→同信息同总预算未来任务收益→四臂分化比较→同target的改进器多代对照。完整数学与matched-budget/RSI协议见异步目录的研究说明。该协议区分初始冻结、标准再训练、强archive/search与递归改进器，并将meta开发成本和部署期成本分别计入。

`python3 scripts/hepta-docs.py verify --profile development` 在恢复69个固定版本小型依赖文件后真实exit0；算法文档门禁也通过。development profile未重新验证历史实验，未评价lease activation，也不授予生产启用。

本轮Uniform 64-bin风险策略开发目标0.006277380，冻结Gaussian已选margin为0.011442008；收益主要来自noise-shift家庭。Uniform使用声明生成参数，Gaussian为先前估计，64-bin状态28,736 bytes而后者1,008 bytes。独立重放全部状态／调用／分数通过，不能把这项D改善扩写成同预算优势或RSI。完整综合审计见本目录 `AUDIT_ZH.md`。
