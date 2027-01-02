# Gaussian 完整状态进入原 Cell owner：43 件生产源码合入

本次将单次原 CI 已验证的 **43 份最终源码**逐字写入实际 `codex-rs/` 与 `hia/` 路径：17 新增、26 修改，共 842,739 字节。此前研究目录里的胶囊和本次生产路径合入分别保留身份。最终源码包含原 fmt／scoped fix 的实际结果，没有拿初始未格式化胶囊替代受测末态。

## 改变的行为

`CellGaussianKernelV1` 使用独立的完整 Gaussian checkpoint，保存 1,712 B 模型、17,584 B 原联合状态和 216 B Cell 元数据，总共 19,512 B。两项小读出端口不代替 2,178 个联合质量 word。原 worker 生成的完整返回经原 owner 检查后进入同一 journal／witness；冷重开保留完整模型、历史、scope、objective、generation、sequence、输入与前身身份。

新的因果 forecast 读取同一完整模型和状态，19,328 B 输入产生 8 B 概率，不消费第 65 次观察，也不把上一观察前的概率当成下一观察预测。seed 与 Observe 的执行使用原 owned worker；同步 generic step 明确拒绝不兼容调用。Gaussian 保持独立的 typed kernel，Mixed 六个标签没有增加。

正常返回、原 deadline 之后的完整返回、取消、等待 future 被丢弃、lost witness ACK、冷 pending 不重派、错误 worker／invocation／模型／frame 拒绝均有固定用例。所有数值与恢复入口继续遵守原 effect authority；这次源码合入不部署服务或采用新模型。

## 原执行与完整原件

原资格基线为 `680b6f780c9f2d2f9d8b8817a6c809cb2caf8abf`，触发提交 `983150711b9ee3e90d1979c84b885a0370cac68e`；唯一 [run 53261957837](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53261957837)、attempt 1、job `164942795927` 成功。19 条原命令退出 0，4 项注册检查与 28 项精确选择测试通过。完整库清单 792 项中另有 762 项未选择、2 项原 ignored，不能把清单计成实际通过数。

正式 HIA 构建一次，193 模块＋2 平台组件；B1/B2/B3 的原机器码各 627,843 B、SHA256 相同。原 153,653,731 B 外 ZIP 的 176 成员以及内产品 ZIP 的 2,370 payload 均完成完整 CRC／SHA 读回。产品包括原 worker、故障 SO、静态库和三代编译器；测试 ELF 只保存身份，不声称完整归档。

[完整资格说明](QUALIFICATION_AND_CUSTODY_R1_ZH.md)、[原 28 项清单](ORIGINAL_28_REQUIRED_TESTS_R1.json)、[独立 reader 结果](INDEPENDENT_SAVED_RESULT_R3.json)及[原 reader 外层记录](INDEPENDENT_SAVED_OUTER_R3.json)分别给出实际范围。reader 在 RESULT 写入前记录 6,127 检查，外层闭合后为 6,128；这两个截点不能当成两个实验。两次较早 reader 断言错误与修正另行保管，原 CI 未重跑。

## 生产合入的精确范围

[生产清单](PRODUCTION_MANIFEST.json)包含每份源码的字节、SHA256、Git blob 和对应旧父像；[原最终源索引](QUALIFIED_FINAL43_SOURCE_INDEX_R1.json)固定原 CI 最后阶段；[root 读回](ROOT_SOURCE_REVIEW.json)记录全 43 源与 26 父像的核对。

主线同时有 Current120 的生产合入和其他 NDU 研究。此 43 路径与 Current120 路径不重叠，26 旧父像与当前主线逐字相同，17 新路径尚不存在。合入通过比较并交换 main 父提交进行，保留并发内容，不强推、不删除分支。

原 43 门具有自己的固定基线；路径互不重叠不等于所有依赖组合已经跑过。下一 tag9 非零终态扩展会以合入后的实际 main 为基线，包含 Current120 与本次 43 最终源，执行相应组合门。原资格不扩大为当前整个 workspace、所有 feature 或全部宿主已改写 HIA。

## 下一具体接口

非零 worker 失败应在原 Child 已实际 wait／reap 后，带原 request／invocation／worker 身份记入同一持久 journal，保留旧 checkpoint；成功持久化后才释放原 completion。未知 CPU、RSS 继续为未知。该独立 49 源扩展尚未借本次门获得资格。

可学习 prior 的原生状态、score 和 D5 selector 已有独立历史资格。接下来组合完整 episode 来源、实际参数字节、同历史联合态迁移、原 owner 采用／撤回及不同未来任务冷使用。局部原生成功与工程恢复通过分别有用，任务净收益与 RSI 仍需要这条完整链的实际结果。
