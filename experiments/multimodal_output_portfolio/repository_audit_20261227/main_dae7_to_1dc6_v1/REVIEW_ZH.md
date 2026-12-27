# 当前 main 有界差异审计

固定比较 `dae7d4d28e332fc0e6d1569a2b64e87ef4c3e958` → 本次实际读取的 main `1dc642a0fa2ed57099c962476e4bbdd75de66ce9`。后者领先 15 个线性提交，基准是共同祖先；此处不保证 main 在该观测以后不再变化。

## 完整路径结论

共 241 变更：240 新增、1 修改、0 删除。41 个在 `research/hcsn_audit_20261227`，165 个在 `research/wsp_continuation_20261226_29b5`，35 个在 `tools/hcsn`。唯一修改项为 WSP README。通过相等子树剪枝及三个不同子树的完整展开，重建并核对 527 个 Git tree 对象，形成完整路径/模式/大小/blob 身份清单。

`codex-rs`、`docs`、`scripts`、`apps`、`.github` 等 54 个顶层条目相同，因而该区间没有产品 Rust、NDU/Runtime 调用器或 HIA ABI 的源码变化。这个身份结论不要求重读未变化的产品代码，也不构成产品全语义审计。

## 实读内容与意义

完整读取 20 个 head 文件，其中 13 个 Python，以及唯一修改 README 的 base 版本。19 个先读文件经 132 项原字/对象/映射检查；README 两版本另按字节数和 Git blob 核验。其余 221 文件只有完整差异身份，未宣称逐行阅读。

WSP 新控制核使用明确 public scope 和 root terminal 动作，真实 native 返回决定是否运行 child；共享前向绑定原 predictor AST、原 tanh 与相同 encoder 权重，未把另一模型公式替代原实现。共同策略绑定完整可观察有限上下文，末端风险参考使用共同预提交阈值。公开 README 把新 root-terminal 图、共享复放、native 集成与旧 216 项未通过的质量门分开；本审没有再运行 32,768 世界或私有资产。

HCSN 新源码分别处理配置受限的收缩、固定有限级联的加权范数、固定头监督目标、保留动作的顺序编辑和有限因果轨迹目标。源码保留可达性、共享权重相容性和实际 replay 门；顺序发布锁仅在进程内。加权收缩不能据此变成小瞬态保证或一般深层训练结论。该仓库自己的 BLOCKERS 仍明确保留全局 NDU 联系、深时间信用、完整训练成本、真实多模态泛化及持久发布等缺口。

HIA 两份完整已保存 backend/manifest 的内部 SHA 和 installation 相互对应；其 native ABI 为 integer/bool 标量输入和最多一个 scalar/unit 返回，没有浮点或 exp/log/矩阵数值 opcode。这是保存时的观察，不是本轮 live 查询，也不替代另有合同的 native C0 路线。language 原件虽 Git 文件读取完整，内部 next_cursor 非空，只有第一页，未声称读完全语言合同。

## 云资源记录的明确边界

新增仓库报告记录了既有 `tomas` 账户上 Colab CPU 的 source-bound 资格，状态为 collected、owned runtime 已释放。报告的五份文件大小/Git blob 与完整 tree 清单一致；没有新下载和重新核验其完整数值归档。它能证明仓库存在这一历史来源记录，不能替代当前 readiness，也不是更换账户或启动云训练的授权。本轮没有 cloud 调用、登录或凭据访问，早先 qiqian 观察保持。

## 审计自身的失败记录

全根 recursive 请求曾 Transport closed，随后完整子树读取关闭差异清点。两个本地元数据小脚本先后误用最终清单字段 `new`（实际 `after`），以及把单源文件放进 colab 子目录（实际在 cloud_v2 父目录）；原失败和脚本均保留，修正后原件完全核对。它们没有执行候选或改变仓库源。

详细逐文件身份、实读范围、引用来源、保留风险和不可推断事项见 REVIEW.json。全程 0候选导入/编译、0科学/CI、0新目标/媒体/权重正文、0Git引用写入。
