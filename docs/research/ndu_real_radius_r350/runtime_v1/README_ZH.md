# R350 执行器与固定私有输入

本目录保存已审阅的真实半径执行器、冻结部署载荷与完整旧输入。源码原包的 SOURCE_ONLY 是封存时状态；本轮正常 Colab 请求已由根启动，实际成功与结果以随后独立发布的收集包为准。

## 运行对象

- 两个 seed，16 条原保存方向，在共同实数半径上求整个 80 参数网络的包围。
- 每条方向四个公共 context，共 64 个完整 NN 与保存控制求值。
- 320 个旧根中心的新 residual 包围，32 个 context 和 16 个 split 比较。
- 所有正、负、未判定结果保留；不自动采用参数，也不以旧二进制初始收益替代新的实数基线。

## 部署关系

同级上层的 source/ 保存十个数学核心文件。本目录 source/ 保存八个执行器模块；完整可部署的 21 文件原字均在 r350-source.json 中，逐件受 SOURCE_FREEZE.json 约束。LAUNCH.py 只通过正常私有输入协议进行 create-only 部署。普通手工 import 这八个模块不是完整部署。

ROOT_EXECUTION_BINDING.json 是作者封存的待绑定模板。真实账户、正常 plan 和唯一 execute 请求由 ROOT_PRE_DISPATCH_REVIEW.json 保留，不能把模板当作已经执行。唯一显式产物是 R350_EVIDENCE.tar.gz；输入和进程资源证明文件由正常 planner 自动添加。

## 验证与原件

七项纯元数据故障回归实际通过。独立 peer 完成 1,120 项身份及菜单检查；两者不计为新科学运行。OWNER_AND_PEER_COMPLETE_ORIGINAL.json 无损包含完整 19 件 peer 原包，其中包括 53 件 owner 原包、37 件科学父包、完整元数据核对记录和历史原字。

R350_PRIVATE_INPUT_COMPLETE_ORIGINAL.json 保存完整 3,499,785 字节 gzip 的 base64，不是裁剪结果。restore_input.py 先核整件身份，再仅向全新目录恢复原归档；它不运行科学代码。原归档包含 163 件旧数据和独立索引，全部 164 件均有完整 bytes/SHA 接合。

SOURCE_FREEZE、作者协议、原 peer 用词与执行前后原始记录全部在无损原件中保留。可读 peer 文档仅把“全局最优证书”改作“全局最优证明”，未改变结论。当前交付不声称全仓语义审计结束、真实媒体质量优势或全局神经训练最优。
