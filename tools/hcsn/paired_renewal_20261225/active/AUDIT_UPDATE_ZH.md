# 12 月 25 日仓库复扫

美东时间 03:23 重新抓取远端分支列表。[变动分支](head_delta.json) · [主树和分支目录](census.json) · [去重内容](across.json) · [复算脚本](refresh.py) · [原始审计](../AUDIT_ZH.md)

主树仍为 [c85ff8b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c85ff8b89a7111f5deb37e0c42434ab78dac2026)。从仓库根重新按对象读取 18,326 个文件和链接、311,899,662 字节。原筛选规则命中 1,268 个位置，30 个仅由内容命中。主树、匹配文件清单及各项计数均与第一轮一致。只从工作目录执行 git ls-tree 会限于该子目录，首次一致性断言检出了这个问题，复算时已显式切到仓根。

远端从 5911 到 5916 个分支头，5 个新增，13 个现有分支移动，无消失分支。重新遍历 5891 个不同头提交、5855 个不同根树、93228 个树对象，累计 86,019,370 个文件位置。248 个分支名含 HCSN，2809 个头有命中路径。对跨头相关路径上的指定源码和文档类型，按旧脚本去重后读取 14063 个对象、120222910 字节，比上一轮多 126 个对象。7374 个 Python 类型对象中 7372 个通过语法解析，两个旧失败对象与上次相同。范围是全部头的目录、主树全文与其余分支选定内容。无逐行人工通读历史、整仓编译或整仓 CI 通过的结论。扫描时点包含本研究的 392630a，后续提交独立核对。

## 与 HCSN 有关的同期变化

[联合研究 e1a213e](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e1a213ee99d0e24635c9eb653b06ff7c6cf60e4b/experiments/multimodal_output_portfolio/joint_feedback_20261224) 自 a137722 起有 219 个文件变动，包括终点编辑、观测细分、输出分配和 HIA 代价核算。这个目录的名字不必包含 HCSN，因此另查分支差异与内容。只使用归档的聚合统计，不读取或生成底层媒体。

[独立复核](audit_edits.py)从 Git 取训练和复评记录，检查 64 个候选编辑、决策一致性、费用、停止、反馈与路径计数，按原始汇总重算确定性等价的差值。[结果](audit_edits.json)中训练所选的保护方案 plain2 在八个复评包上，直接交付的增量为 .005028，多路径中的最小增量为 .004254。各比较都为 7 胜 1 负。最差变化分别为 −.002805 和 −.002367。两个任务都出现轻微分项退步，原方案判定均不准入。该证据来自固定提案路由中的末端校正，不能视为全网权重编辑代替 BP 的实验证据。两份记录各有 152 个文字节点、64 个反馈、72 个策略与 584 个叶节点。复核没有重训归档报告中的大模型。

[信息细分](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e1a213ee99d0e24635c9eb653b06ff7c6cf60e4b/experiments/multimodal_output_portfolio/joint_feedback_20261224/FILTRATION_ZH.md)说明递归偏好下购买观测即使没有改动操作，也可能改变估值。衡量边界信息的价值需冻结控制器和可见历史，并单列观测、验收和推理开销。[HIA 调用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e1a213ee99d0e24635c9eb653b06ff7c6cf60e4b/experiments/multimodal_output_portfolio/joint_feedback_20261224/DISPATCH_ZH.md)已有付款、读取和路由方面的接口证据。可以与本研究的模型内核分别验收。同期 rewrite/hia-native 的两个头之间只有 .github/workflows/hepta-contract-gate.yml 改变，未将这一工作流变更记为新增算法。

复扫从本目录执行。参数依次为 git ls-remote --heads 的快照文件、上次固定的本地远端引用前缀、从未用于其他快照的新引用前缀 refs/remotes/review-hcsn- 后接唯一名称。新建的是本地审计引用。若主树或旧清单变动，脚本必须拒绝沿用旧基准。分支差异用固定提交重放，运行 python3 audit_edits.py 即可。
