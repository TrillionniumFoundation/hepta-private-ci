# 单一 owner 的固定 checkpoint 生成机制

状态：源码与有限可信调用图已审查，实际八项资格运行尚未执行。

九个可读 Python 文件实现私有参数 owner、完整恢复、边界全量权重检查、每步元数据检查、不可变输出接口与固定 E0–E7 菜单。原 HCSN 状态更新、decoder、状态检查、预算、STOP 和失败后部分提交观察沿用原实现。

该实现用于测量减少每步重复权重复制/哈希后的新费用合同。已完成的旧生成过程的 STOP 结论不会自动转换为新机制的收益证明；须取得新实际费用并重新进行 NDU backup。

完整正确 handoff 依赖为 30381 字节 / 3c8b57b06e01deff097d3d40d8bc9b82e29ede025579125e45e1f73f22fe9269。失败旧版及修复记录另行保留。

原依赖、新 Python 和原48张量绑定共 221386 字节，尚未包含完整普通入口、运输与产物保存代码。现有 262144 字节源上限与 CPU600/AS16GiB/artifact96MiB 合同均须在派发前实际核对。

有限前提、计费相位、失败菜单和未闭合的运行条件详见 THEORY_AND_OWNERSHIP.md、QUALIFICATION_MENU.json、ROOT_SOURCE_REVIEW.json。COMPLETE_SOURCE_PACKAGE.json 保留全部27件候选与原依赖原文；运行时逐件摘要在 SOURCE_FREEZE.json。
