# 冻结执行合同：finite encoder / NDU reference v1

状态：source-only，全部实际槽为 null；不授权作者执行入口。
ROOT 审查后仅一次纯 V8 数学入口；不调用 H、Rust、模型、下载、网络或旧 reference。

## 固定材料

- 六件 source JS：ARITHMETIC、LATENT_MODEL、HISTORY_ORACLE、LATENT_DP、CHECKS、RUN_ONCE。
- FIXED_INPUTS.json 精确固定完整模型与16根；入口按固定字段/顺序核同，不接受覆盖参数。
- FIXED_TRUTH.json 固定独立N1全菜单分数、人口/slow损失及history组合计数。
- THEOREM_AND_HAND_TRUTH_ZH.md 提供自包含证明与边界。
- SOURCE_FREEZE.json、STATIC_CHECKS.json、REQUEST.json 绑定所有原字。

每件文件 UTF-8 长度必须小于524,288 bytes。ordinary refs仅Root处理。
建议分三至四个普通提交：算术/模型/history；DP/checks/entry；证明和数据；
manifest/审阅/actual按实际行数另分。每笔新增/删除行须小于500，不以压源码绕过。

## 唯一入口与捕获

1. 全量核成员bytes/SHA256；保全固定原件后才构造factory。
2. makeRunOnce = new Function(RUN_ONCE.js)()。
3. run = makeRunOnce(moduleMap, JSON.parse(FIXED_INPUTS.json), JSON.parse(FIXED_TRUTH.json))。
   moduleMap的key是五个其余JS的basename。factory只构造闭包，不创建Q或求值。
4. 唯一调用 run()。入口在任何实际检查/算术前永久 consumed。
5. 捕获返回原对象、外层 elapsed 和任何原异常。若最终OutputLimit抛出，
   只读 run.snapshot() 保留原完成前缀；这不是第二次run。
6. 永不重建closure绕过consumed。任何后继需另冻结原件、明确first failure和新身份。

预期状态没有强行设成pass。全部错误code/message/detail/stack与完成root行保留。
计量或输出失败不得被写成“模型不充分”或“原定理不成立”；须区分实现/预算与数学。
任何Root读取/包装本身错误亦保留，不重跑已经实际调用的科学入口。
成功输出仍只证明这个声明的有限模型和固定输入。

## 资源与报告

算术/位宽/state/time硬帽均写入源码，不从请求动态扩大。
报告实际Q请求/返回、整数/GCD/比较/结构、observed/preflight bits、state请求/完成、
覆盖域、每根实际策略/规划值/真值/损失及近似核最大实际误差。
正常N3近似损失允许0；没有“达到某收益否则调参”的流程。

原history oracle、latentDP和真实policy评价均完整保留4分支law；
公开x人口均值不是nominal planner的fake posterior。
N和normal/slow外部profile固定，不能跨profile合并state key。
预算/clock单位是本实验声明的离散量，不声称实测物理耗时。

最终UTF-8报告帽480,000 bytes，输入/源/单输出文件均小于512KiB。
若原结果确实超过480,000 bytes，保留OutputLimit失败，不能删字段后改称pass。
仅pretty打印或外部capture包装超过单文件帽时，按原字节lossless分片，每片<512KiB；
这种存储包装不改变原入口状态，也不触发重新求值。

## 未关闭项

本参考没有自然encoder、参数化训练、模型权重、随机采样覆盖或硬件评估。
没有检验真实NDU law识别、BSDE全参数梯度或共享神经policy可实现性。
它落实“同公开菜单、全条件kernel、终值和指数的一致性”这一有限充分性合同。
