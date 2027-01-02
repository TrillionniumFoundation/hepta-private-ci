# Causal ridge motion initialization — source and derivation only

本包回答 Root 对“四帧 causal 运动初值”的新任务，保留当前视频 100 更新质量不改善的实际结果，并明确不把端点失败解释为 STEP100 方向无效。

主要内容：

- THEORY_ZH.md：符号、二维盒 ridge 最优性、纹理/边界、条件误差、递推、HCSN 扩展初值及 COPY/运动候选组合。
- proposal/causal_ridge_motion.py：固定四帧 RGB32 的最小源码提案。未 AST、未 import、未资格、未执行。
- INTEGRATION_PLAN.md：原 HCSN 的准确接合位置；特别保留可训练 decode 的梯度，避免误用 no_grad 基线。
- CONTRACT.json：拟议固定域、算术/维度计数及未取得的实际资格。
- SOURCES_AND_OBSERVATIONS.json：原视频实际的描述性投影与官方来源范围。
- evidence/：完整原 RESULT 与完整原 local_motion_hcsn.py，原字节不改。

本轮新增模型调用 0、forward/backward 0、H 调用 0、候选资格菜单 0。只执行了保存数据读取、源码文字写入和字节封存。源与证明不是实际质量结果；根应先接纳 audit 对现有 STEP100 保存 validation 输出的 A/B/c 分析，再决定是否需新运动初值。

Git 仅创建不可变对象，不移动普通分支。Library 保存完整交付；没有新的任务调度或科学运行请求。
