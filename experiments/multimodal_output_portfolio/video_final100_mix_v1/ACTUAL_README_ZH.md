# final100 COPY 混合：首次实际结果

唯一冻结诊断已完成，H `rog/1a2c2f48700-49c7-18a9c` 返回 0，stdout 1388 B、stderr 0、完整且持久。外层原结果同时通过科学入口、源码/输入/解释器前后身份与完整归档门。

| arm | 训练集 γ | 训练集 COPY MSE − mixture MSE | 验证集 COPY MSE − mixture MSE |
|---|---:|---:|---:|
| HCSN | 0.8676432977852819 | 0.0005240651762694597 | -0.00015910212676539836 |
| MLP | 1 | 0.0001916301854841991 | -0.00013067066429826076 |

两个训练策略均在验证像素解压前持久化。验证集是已观察过的开发数据；它没有参与本次 γ 拟合。HCSN 混合减轻了原 final100 验证损失，但仍未超过 COPY；MLP 选择原 final100 端点，也仍未超过 COPY。原 selected_step=0 与 learned_path_qualified=false 保持。

实际计数为 2 次初始化、2 次原 final100 权重加载、28 forward、204 窗口、816 输出帧、742 Linear 调用、376092768 dense MAC、56 HCSN stem 调用、2 次 train γ 拟合和 12 次原 metrics。backward、神经参数更新、NDU 求根、测试像素解压均为 0。正 γ 需要完整模型激活；当前没有绑定实际成本的效用换算，不能由 MSE 变化声称 NDU 净改善。

远端完整归档 11174588 B，SHA256 `62781c62b49c19030e4e63f7653ab5fc642a2dd30de42aaf5ae59c574ccb1c59`，41 成员，已完成远端逐成员回读。它包含全部四件 final100 F32 预测。固定版本 171 页现已全部下载，41 成员的完整字节已逐件核对；独立审阅完成 1031 项回收检查、550 项保存数据检查、6 项旧资格接合和 8 项 H 身份接合。4 个验证 capture 与全部 68 个验证窗口仍为负；MLP 的 horsejump-low 训练 capture 负值也保留。

[OUTER_RESULT.original.json](OUTER_RESULT.original.json) 与完整 H 原回执已提交；[ROOT_OBSERVATION.json](ROOT_OBSERVATION.json) 给出目前已核范围。完整科学源和唯一 owner 仍保留在 [ORIGINAL_SOURCE_PACKAGE.json](ORIGINAL_SOURCE_PACKAGE.json) 与 [ORIGINAL_OWNER_PACKAGE.json](ORIGINAL_OWNER_PACKAGE.json)。新增 source 文件逐字来自已执行冻结件。

完整审阅见 [PEER_REVIEW_ZH.md](PEER_REVIEW_ZH.md)，原审阅程序与完整文本原件保存在 [COMPLETE_PEER_RECORD.json](COMPLETE_PEER_RECORD.json)。四件 F32 预测共 10027008 B；完整原归档保留全部二进制。程序第一稿 AST 读取失败和 7 次只读运输失败均保留，科学菜单未重跑。

历史 peer 中的首次格式准备失败维持原文；随后正常 `just fmt --base 114e61e566e16f945b99fe5f12085bbbf27de7af` 已在 `5c4cac79` 返回 0，原 formatter 对该 244 路径集合没有所属文件。这项结果不扩大为 research Python 格式或整个 CI 通过。
