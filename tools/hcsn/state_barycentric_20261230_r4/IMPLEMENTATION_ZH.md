# 实现冻结说明：尚未执行

本轮新增 primitive.py、model.py、arith.py、qualify.py，把 488f4f 的 42/78 状态协议落成待审源码。只做标准库 AST/字节身份检查；没有导入新模块，没有原语点探测，也没有科学面板。

## 保留的依赖

固定使用 d2c678 的 state_projection_20261230_r3/primitive.py、model.py、arith.py 及其已绑定 Gaussian 整数表。没有修改这些文件。

新 GridModel 只继承旧类的行向下存储、精确锚点初态和独立后向浮点递推。矩阵、hit 年龄两列奖励、曲率和 split gate 均由新目录定义。前向 dyadic 整数链与算术核验直接复用旧 run_chain；它调用本目录 BoundTables.checkpoint，因此没有旧 total nodal defect 回退。

## 接口与执行前提

源码入口是从仓库根目录执行：

    python -m tools.hcsn.state_barycentric_20261230_r4.qualify --output-directory <new-empty-directory> --source-commit <frozen-full-commit>

这只是入口说明，不是本轮已经运行。科学前须独立静审本次固定字节。实际派发器须在 NumPy 导入前限制单 CPU affinity、1 GiB RLIMIT_AS，并提供 240 秒外部硬超时；资格还检查实际限制和 180 秒科学门。当前不启动云任务。

关键实现约定：

- k=0 的活动/年龄局部缺陷精确为零；包含 u=0 的年龄时间段使用正距离的解析指数包络，不做区间除零。
- 活动 R=4 是真实节点；0 不作为 fresh 状态，最小正节点以下独立计费，R 之外一次吸收尾。
- 活动奖励为进入 R0 与 R1 两列之和；确定性年龄右移虽会进入 R1，但奖励仍为零。
- 所有初始原子、reset a 与年龄 .1 均是精确节点。
- 每种漂移的观察参考跨两网格共享，总计最多 39 次顶层 count_value；没有完整节点参考表。
- 唯一科学门是分项上界。它若超门即失败，不用 total nodal defect 补救。
- 模型、当前行、参考、曲率、误差表、case 和精确历史先挂载后推进；异常保留完整已有结果和当前上下文。
- 原理想权重的保一阶矩和存储后仅保总质量明确区分，存储偏差另计。

## 产物及限制

拟生成 BARYCENTRIC_RESULTS.zip、科学 JSON、最终执行收据、请求日志、矩/曲率/边界权重、F64 与精确整数轨迹、来源清单。未有这些实际新产物。旧 12 例数据只是历史基线，不移作本目录结果。

AST 通过不证明严格区间公式已经在当前环境运行成功，也不证明新 split gate 会通过。该项有效性与完整成本仍是本面板的待验证问题。
