# 共享 W 的真实有限步更新：完成结果与根审

## 结论

原 ordinary paid-J 目标下，共享 W 的一次更新已完成 producer、独立 saved reader、完整 reader 原件回传和选中权重回传。根独立完成 221 项归档、原始运行记录、源码身份、返回值、权重和精确差值连接。选中同起点预注册的 `1/512` 候选，J 从 `0.75261256214575223` 增至 `0.75261424457745096`。

精确 binary64 返回词差为

\[
\Delta J=\frac{15153997543}{9007199254740992}
=1.682431698735165\times10^{-6}>0.
\]

本次闭合的是**真实共享投影 W、完整实际端点、原 J 接受门与独立保存关系验证**。更新对象为一个 768×512 的 F32 矩阵，共 393,216 个坐标；同一 W 服务两个输入的八个模态投影输出。原 94 参数 head 固定，foundation towers 未训练。原程序结果中的 future reader 槽保持原字 null；本文件及新根审记录将后来真实完成的 reader 连接到原 producer，不倒改历史结果。[1–4]

## 两个预注册候选的实际结果

| 项目 | 当前 W | 候选 0：1/512 | 候选 1：1/8192 |
|---|---:|---:|---:|
| paid J | 0.75261256214575223 | 0.75261424457745096 | 0.75261266635218282 |
| 文本 H | 0.73365688766150017 | 0.73365688766150017 | 0.73365688766150028 |
| 图像 H | 0.98902216837302070 | 0.98902224010491613 | 0.98902216837283907 |
| 音频 H | 0.99939411505902120 | 0.99939404377942243 | 0.99939410985483168 |
| 视频 H | 0.98016351385934408 | 0.98016349473084574 | 0.98016351195587492 |

候选 1 的 J 词差为 `234652021/2251799813685248`，也为正。按照固定候选集合中 J 最大的规则选择候选 0。选择发生在两个候选均完成之后，没有增加第三个步长、用 trial 重新求方向或顺序累积两次更新。四个 H 按实际结果完整报告；接受门没有要求它们同时不降，候选 0 的音频和视频分量确有小幅下降。[1–3]

输入信任域也按真实投影后全部 6,144 个 F32 单元词检查：两个候选的最大坐标漂移分别为 `73069/2^29` 和 `2283/2^28`，均小于 `1/1024`。两次提案的所有 393,216 个落地词、量化位移和完整点积保存关系由独立 reader 核对。另有同行元数据审阅完成 64,683 项有限保存关系，保留其检查器早期 schema 修正记录。[2,5]

## 实际执行与保存范围

| 项目 | 实际结果 |
|---|---|
| Producer job | `1a2c4118b31-49c7-1af90`，退出 0，stdout/stderr 完整且持久化 |
| Producer 总耗时 | 2020.1967690490128 秒；其中工作 1847.6036241760012 秒 |
| Producer CPU / 最大 RSS | user 1658.698491 秒、system 32.390993 秒；728,060 KiB |
| 独立 reader job | `1a2c43e363b-49c7-1b41a`，退出 0；167.12938027601922 秒 |
| 完整 producer 归档 | 275,392,850 B；39,286 成员；展开 266,921,974 B |
| 完整 reader 归档 | 21,142,868 B；162 成员；全部已回传根工作区 |
| reader 无损 gzip | 4,104,269 B，解压逐字等于完整 reader ZIP |
| 选中 W | 1,572,864 B；全部 393,216 个 F32 词有限；完整已交付 |

实际计数是 3 个完整 N2 端点、6 行、54 个 hard bundles、768 个物理 q 步、24 次 Linear、24 次 Pool，以及一次共享 W VJP。native 是一个新 worker：HELLO 1、LINEARIZE 24、VJP 8、QUIT 1，共 34 条命令、24 个 context。旧 target 共三次端点释放；它们此前已曝光，结果不构成新留出集评估。[1–4]

producer 完整 275 MB 归档在原主机被独立 reader 全读，核对全部成员的 CRC、SHA 和 EOF。根没有将该 275 MB 档案全部下载到本地；根取回了完整 reader 归档、完整 producer 报告与结果、四份原始 normal，以及完整选中 W。两层读回的范围在 `ROOT_COMPLETED_ACTUAL_ADMISSION.json` 中分别列明，不能用报告替代尚未下载的 producer 大档。完整 reader 的 63 个运输块与选中 W 的 24 个运输块均保留原工具封套。[2–4,6]

## 对原研究目标的意义

这次结果将 encoder 的共享可训练投影接入实际 forward 初值和真实生成端点，证明当前实现确实可以在现有目标、固定原输入和有限候选集合上找到严格改善的已实现 W。它提供了继续做联合输出控制的有效工程底座。

其反向方向条件于 hard quality、离散选择和原记录接口；硬 codec 未被宣称可微。shared W 的 VJP 由实际 host 图及 Torch 完成，native worker 单独不能给出 W 梯度。独立 reader 复核保存的数值返回和接口关系，不重跑模型、codec、native、exp/log/cubic 或 target。这里没有新证明整条浮点程序梯度的误差上界。[1,2,5]

联合输出下一版本 `f4cb89…` 已实现真实四原子 T/A 转移、同 W reset、初始 G+、一次混合 J+U 共享 VJP 和双严格门。它的原起点固定为原 B W，未偷偷换成本次选中的 W。其 45 个新增 Python 模块已完成独立全文同行审阅，源安装、环境 observer 和 metadata draft 已实际完成；本审查时新 joint producer 与 reader 均未启动。两次实验的来源和结论保持独立。[7]

另外两个方法问题已进入并发工作：固定外部任务分布，避免跨输入权重改变冒作生成质量改善；从所有合法动作建立真正最优值上界，为无 target 推理的 Bellman residual 和状态混叠诊断提供正确参照。后续还需输入内初态分布、可训练连续组合份额、完整四模态联合分布、独立留出评估和实际原生 HIA 性能。当前有限更新不等同于这些问题全部解决。

## 可复核原件

所有相对路径基于本文件所在的 `root_shared_W_v1r2_execution` 目录。

1. `selected_metadata_readback/producer/run/RESULT.json`、`PROCESS.json` 与 `producer/RECEIPT.json`。
2. `saved_full_readback/whole_originals/RESULT.json`、`PROCESS.json`，以及完整 `ORIGINALS.original.zip` / `ORIGINALS.zip.gz`。
3. `selected_metadata_readback/normal/` 四份完整请求、start、status、logs 原件；根 `SCIENCE_*` 和 `SAVED_*` 工具原封套保留。
4. `ROOT_COMPLETED_ACTUAL_ADMISSION.json`（52,143 B；SHA256 `c50c4469eb0acc6148696abfe22b455b93aeab4bfb247d0b077d0186ad232b8a`）及 `verify_completed_actual.py`。
5. `../ndu_theory/ordinary_shared_W_v1r2_selected_actual_peer_v1/PEER_REVIEW_ZH.md` 和完整同行包。
6. `saved_full_readback/SELECTED_W.f32le`（SHA256 `65d06ff8ceb1f277a81a6e179eebe3832f40302a6375e4829268bb1881c0c94a`）、`TRANSPORT_HANDOFF.json`、`SELECTED_W_DELIVERY.json`、`FULL_TRANSPORT_VERIFICATION.json`。
7. `../runtime_hia/encoder_joint_initial_source_v1_delivery/HANDOFF.json`，`../repo_audit/encoder_joint_initial_source_peer_v1/REVIEW_ZH.md`，`../root_joint_shared_W_v1_execution/` 的安装与 observer 实际原件。

根核验脚本首版曾把远端 `run/RESULT.json` 路径直接用作 ZIP 内成员名；该归档实际以 run 内部为根。保存旧脚本和 `ROOT_ACTUAL_REVIEW_LOCAL_CORRECTION.json` 后按完整原报告修正，221 项检查通过。这是根元数据核验的路径假设修正，没有重跑或重新分类 producer/reader 的实际结果。
