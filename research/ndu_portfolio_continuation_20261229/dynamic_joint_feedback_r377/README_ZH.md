# 同事件联合生成与动态反馈 NDU：最小有限参考 V1

本包是 SOURCE_ONLY_UNRUN，供 Root 逐字审阅后绑定正常资源入口。没有新科学、native、模型、训练或 provider 执行。

## 交付内容

- DYNAMIC_JOINT_FEEDBACK_ZH.md：此前封存并经 Root 全文审阅的主证明，原字节保留；Git blob 7909a3161417ea9df9dcfd82085ddcb886d7ce0b。
- OBJECTIVE_IDENTITY_ZH.md：递归/扁平目标的严格反例及已有原 NDU §4、§6 的精确映射。
- SOURCE_MAP_ZH.md / SOURCE_ARCHIVE.json：八件已全文读取的真实源及两个明确区分的固定 ref。
- IMPLEMENTATION_CONTRACT_ZH.md / NUMERICAL_BACKUP_PROOF_ZH.md：状态/预算/费用合同，完整覆盖与有理 H 计算证明。
- finite_joint_kernel.py、finite_backup.py：真正受 action 影响的联合转移、完整状态/动作枚举、所选反馈策略的独立递推。
- interval_h.py：正项级数和严格尾界，不把 libm 点值当精确逆。
- simplex_reference.py：已有资格的内层源原字节；不继承旧不同菜单的 PASS。
- finite_fixture.py、FIXED_MENU.json、run_reference.py：两例与四个接口拒绝的完整固定源，保留全部已发生 backup/state 行。
- STATIC_ONLY_CHECK.py / STATIC_ONLY_RESULT.json：只解析语法、源身份和完整原件身份，不导入候选或运行菜单。

静态阶段仅做读取、AST、SHA/Git blob 身份和源码压包；这些不是内核执行。SOURCE_FREEZE.json 与外部完整 packet/index 给逐件 pins。

## 重要区别

a 同时改变多个条件 decoder 的成功概率，所有输出在同一共享 shock 下产生。转移使用真实离散 next_state，随机费用与输出保持配对；没有用 a·V 或随机抽一个模态替代。

一般 p(a) 使外层失去静态凹性。本实现用完整 simplex 网格、完整 Bellman 递推及整个 continuation 盒上的覆盖误差，报告定义模型内部的连续动作最优值上界，不复用静态六例 PG 的 gap。

所选反馈策略另从自己的后继值递推，不将“当前选定动作＋未来最优 continuation”冒充这条策略已实现的价值。直接 STOP 不经过 H。

固定合成菜单的 beta*D=283/1024<1 是全盒余量，所以它自己的整个动态问题上单调算子与原阶段 NDU 相等。但这仍是逐节点递归目标，不是终端一次风险，也不是旧训练数据的结果。

## 未来唯一入口

根审核及正常 owner 接合后，以下命令运行全部固定菜单；本交付没有执行：

python -I -S -B run_reference.py --out /absolute/new/output_directory

入口保留隔离模式，仅在 source pins 通过后加入自身冻结目录。输出目录必须全新且在源外。最多六个 4 MiB JSONL 分片（数据总预留 22 MiB）及 2 MiB RESULT，总 24 MiB；normal owner 的 control、双流、源归档及 transport 开销另算。没有在包内创建/调用 provider。

H/risk/整数预算耗尽、缺失状态、费用/预算不合法、source 变化和原件写入失败都必须失败并保留已有数据，不改网格、精度、样本或目标补跑。

## 真实仍未闭合项

真实 encoder 充分性或统一误差、媒体 decoder 的完整受控 joint law、persistent latent belief、HCSN first-passage/reset/age、实际规划/setup/硬件费用及语义质量都没有由本包解决。不得把精确合成 law 内部最优称为非凸网络参数全局最优。

Root 已另行完成静态六例 normal 资格及 5590 项 saved-only 审计，发布至 32be7081bb81769946b0164a6aae1fa2cee98ade；本包没有重跑，也不把旧实际记成新的动态执行。
