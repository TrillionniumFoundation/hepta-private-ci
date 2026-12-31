# 有限计数校准接入原 crate：源码冻结

状态：**SOURCE_ONLY / NOT_COMPILED / NOT_RUN**。唯一基底 `cfd765bee95f5beff7a4985ab5b9d11f890d0e39`，tree `64c4f060edf63bfcf9dfd270dc6d98db75a79d81`。此提交不改变正在运行的 journal 源或 Agentd 资格对象。

## 最小实际接线

- 在原 `codex-hepta-bellman-operator` 增加私有 `research_count_confidence` 模块，公开原片段指定的三个类型与两个函数。
- 原研究算法直接移入 `src/research_count_confidence.rs`。唯一非代码差异为 `Statistical` 变体的范围文档；判定、返回标签、数值域与计算均保留。
- 原六项测试移入原生 sibling test 文件，函数名、输入、断言与调用数量保留。测试从 crate 根公开导出调用真实函数，并以 `ResearchCountConfidenceV1` 标注一个真实返回值；不依赖私有 `super::*` 来掩盖缺失导出。
- 原数字参数加入项目要求的准确参数名注释。没有额外控制、伪函数、CLI 或外部依赖。
- 原 Cargo/锁文件、BUILD 与 nextest profile 不改。`defs.bzl` 的 `src/**/*.rs` 收集包含新增文件；本次尚未执行 Bazel。
- 本 crate 没有 `pretty_assertions` dev 依赖，原六项继续使用标准断言，不为移植引入新依赖。

非执行性文本检查已实际完成：去除新增文档后算法文本相同；去除导出导入、单个类型标注、参数注释与空白后测试正文相同；旧 `lib.rs` 只加一行模块与五行导出。它是源码身份检查，**不是 Rust 编译或测试**。

## 统计与数值合同

计数必须是固定完整结果域内的实际样本，固定样本量、行内 iid 与语义一致性由调用者的真实证据承担。缺失样本和 singleton 的处理保持原定义；函数不会验证自然来源、采样独立、隐藏状态真值或提供执行权限。

`kind=Statistical` 表示进入过统计计算分支，不保证分数小于一。静态例 `[2,0], k=1, r=1` 仍返回 `2/2` 与该标签；这不是新增调用或测试结果。消费方必须判断实际 `numerator/denominator`；若需要非平凡半径则检查 `numerator < denominator`。本提交没有更改标签语义或制造新的准入 owner。

本模块只产出 count→TV 上界和失败概率预算判定；它不替代 NDU 备份的数值包围。原 f64 点估计的残差、独立 enclosure、统计误差、模型误差与物理费用依然属于不同证据。

## 精确资格与后处理

`QUALIFICATION_PLAN.json` 固定六个完整 test 名与原 22 次计划调用（14 confidence + 8 budget）：

```sh
just test --locked -p codex-hepta-bellman-operator --lib research_count_confidence::tests:: --test-threads=1
```

仅在真实六项全部准入后，执行：

```sh
just fix --locked -p codex-hepta-bellman-operator
just fmt --base cfd765bee95f5beff7a4985ab5b9d11f890d0e39
```

fix 失败不开始 fmt；不在后处理后重跑测试。保留原测试源身份以及后处理完整 patch，后处理衍生源不继承已测身份。执行前必须另行固定实际环境、进程/作业和完整 source；当前未派发任何新资格。

本基底实际 `Cargo.lock` blob 为 `f6e76802cbc4c30923a7324a28086d9860588155`，不是旧 715/525 对象的 lock。不能照抄旧资格记录或把原有测试结果归到此源。

## 仍然未闭合

这是实际库 API 接线及其待运行的有限整数正确性控制。自然校准、完整有限模型真实标签与行覆盖、采样成本、HIA 编译、端到端策略收益及一般 foundation model 训练仍需独立证据。没有新模型调用、真实数据采集、旧 unknown 测试复跑或权限扩张。
