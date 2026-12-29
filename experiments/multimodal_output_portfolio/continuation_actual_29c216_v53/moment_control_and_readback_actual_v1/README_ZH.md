# Stage23：moment-NDU 控制理论、有限数值验证与来源读回

本批收录两次已完成的 Colab 数值实验、相应证明与独立事后审阅、固定 main 的完整库存，以及 F02 恢复和 deep 后继的真实证据。**这些结果不构成 ordinary-B 或 current-parent 科学生产者已执行／已准入的结论。** 本批 CP 只含 draft 和 f150 源码安装；六个 draft flags 仍 false，runnable 仍 false。后来的 final metadata 和科学状态由另批原件记录。

## 已完成的有限实验与保留边界

| 项目 | 原始实际事实 | 明确边界 |
|---|---|---|
| 鲁棒对偶 | tomas CPU，源 8d45；36 离散、48 连续、4 actor；工作 6.312306 秒；COLLECTED 并释放 | 高精度吻合不是严格机器误差界；q/d 搜索宽度不是参数误差界 |
| 有限 commit | tomas CPU，源 e4e5；4 案、2 状态、2 flow action、rank≤2；报告 9,828 策略；工作 11.331918 秒；COLLECTED 并释放 | 数值有限例，未证明真实模型／共享神经策略全局最优；没有保存全部策略逐项返回 |
| F02 原档恢复 | 88907 对 69 原正文依原 stored-ZIP writer 确定性复现，完整摘要相同后 create-only 发布 | 原 185 deep FAIL 仍保留；恢复本身不是科学运行 |
| deep 6fb | job 1a2c2d96e4a-49c7-1871c 实际成功；216 成员完整证据档；后续独立 2,197 条保存关系 | 原执行读完两份 F 档及 preparation；本地证据不包含两份 numeric frame 全正文，未重算数值 |
| CP draft / f150 | 9 成员草案逐字等于 expected；f150 22 成员、12 AST 源安装通过 | 六 flag 全 false，草案不可运行；f150 语义 consumer 尚无本批 actual |
| 有限预检 | 原解释器 NumPy 2.4.6 导入；六固定源根 1,350 文件及 token 稳定；两输出盘均过 64 GiB | 当时有限 current 状态；global inventory incomplete；不取代科学开始／结束门 |

鲁棒对偶最大保存 u 差约 1.1934911e−63、G 差 1e−69，连续共轭差约 8.88e−16；4 个 actor 保存 gap 均不高于 9.28e−12。完整审阅保留两反例、全部案例及已保存的 27 个进度点，不把有限采样或未保存的中间轨迹扩大为全域数值证明。

有限 commit 的原结果报告每案各 rank 计数 9、144、2304，合计 9,828；原 9828 个策略没有全部逐项正文。本批独立生命周期核对不重新求解这些策略。完整理论、原脚本、独立 source peer、实际数据与保存关系检查分别保留。

## 数学与代码范围

`math/` 提供根的连续鲁棒控制、离散 χ² 对偶、有限 rank commit/reset 三份理论及两份实际实验源码。`proofs/` 保存连续尺度、真实停止误差界、双对偶和有限 rank 的独立证明／同行原件。连续命题、障碍验证与有限 K 结论均有各自假设；fixed-control BSDE、有限策略例和可验证 actor gap 不等于已训练真实 law 的全局最优解。

这里的 main moment-NDU 使用 logcosh／方差风险项，与另一研究线的 paid-cubic J 不同。数学、实际源和原冻结身份均不混合。

## 完整证据导航

- `actual/ROBUST_COMPLETE_ROOT_ORIGINALS.zip`：robust 的全部原 normal、启动、状态、日志、两片结果运输、结果、stdout、释放及根报告；前面的失败包装命令完整保留。
- `actual/ROBUST_ACTUAL_PEER.zip` 与可读报告：503 条既存字节、字段和有理关系的独立复核，不重跑 oracle。
- `actual/SAVED_LIFECYCLE_REVIEW.zip` 与可读报告：finite commit 的全部原 normal/生命周期/单片结果、CP draft、f150 安装、有限预检及新检查器，共 1,605 条保存关系。
- `figures/`：根按同一 finite 结果作出的 PNG/PDF 和绘图源码；图不是新科学计算。
- `main/`：固定 commit 3b54ddc8006f0d0efe031ea5117fd77bd54cb8c0 的完整库存与原工具证据；29,072 路径，25,447 blobs，3,625 trees，九个证明源按新完整 map 核对。完整树库存不等于逐文件全仓语义审计，也不冒充未来最新 main。
- `restoration/`：88907 完整控制交付和实际恢复包。
- `history/`：185 的原 FAIL 整档和所有关键原失败/whole-readback记录；未重分类旧失败。
- `deep6fb/`：准确来源、formal normal、控制包、完整实际档和独立保存关系报告。
- `current_parent/`：完整草案档、f150 的安装-only根报告；全部原工具字节在 lifecycle ZIP。
- `preflight/`：原结果与根的有限 current-state 准入；原 source/normal/工具完整证据在 lifecycle ZIP。

## 字节、压缩与发布合同

工具封套、inner JSON、u64 数字和 frozen source 均按原字节保存。超过单次文本行数门的大件采用标准 gzip 或 ZIP；完整原 pin 和解压路径在 manifest，所有 gzip 已逐字往返验证。没有用摘要替换原件。185/6fb 整档运输的重复 base64 分片保留本地，Git 以完整原 ZIP 加 full readback 记录承载，不重复存放相同运输字节。

`FILE_MANIFEST.json` 列出每个发布正文的来源和完整 pin；`BUNDLE_MEMBER_INDEX.json.gz` 列出各完整 ZIP 成员摘要。`DEPENDENCY_REFERENCES.json` 显式指向未改的 16390 全源 immutable，避免再复制其 8.86MB。

独立审阅没有填 root 的科学 flags。此候选不发 H、不运行任何原科学函数、不建立 Git tree/commit/ref。发布由根选当前 lease，新增同一专用路径；旧来源、旧失败和已发布内容不改。
