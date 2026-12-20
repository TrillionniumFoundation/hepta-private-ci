# 待由 ROOT 执行的窄功能验证

状态：纯静态计划；本包未运行格式化、Clippy、测试、编译或项目入口。

## 先检查身份

在 ROOT 选择的隔离工作副本中，将两个生产目标文件与 PREIMAGE_POSTIMAGE.json 的原 bytes/SHA/Git 比对，再应用 PATCH.diff。只有 exact preimage 相同时才可直接采用候选；分支有差异应另做明确整合，不修改本冻结包。

仓库根 justfile（Git a215a76cf407ace9715bca39c20497014e7dd4dc）第 49–61、87–93 行定义 fmt、clippy、test；test 转发原参数至 scripts/run-nextest.py，第 222–272 行保持 cargo nextest 的实际过滤/构建语义。包清单 Git 753e54835f933be4bf647417b2fb4c90a5e55181 明确包名为 codex-hepta-types。下列命令是尚未执行的具体建议：

```sh
just fmt
just clippy -p codex-hepta-types -- -D warnings
just test -p codex-hepta-types -E 'test(cell_split)'
```

ROOT 需正常记录所选工作副本、Git preimage/postimage、命令、终态、完整 stdout/stderr 和真实选中测试数；0 tests、构建未开始、未知终态或仅静态源码不能算成功。格式化若改变候选字节，应另记录精确 delta 与新身份，冻结原提案不覆盖。

## 验收目标

应覆盖已有 cell_split 模块 9 项加新增 5 项，共 14 个测试声明。实际 test selector 的选中结果以正常 nextest 输出为准；若模块命名在整合分支变化，应由 ROOT 给出保留原范围的准确 filter。关键预期为：

- 原 base/organ 的 SharedImmutable 契约仍成立。
- cell adapter/head 各自 SharedImmutable 以相同兄弟 digest 成功，以不同兄弟 digest 返回其组件 label 的既有 InheritanceModeMismatch。
- CloneMutable、Reset、Distill 的不同兄弟 digest 保持可用。
- child 集合、非零 digest、代际、分区、state、evidence 等原门继续保留。

这类 ordinary configuration regression 验证契约行为；没有设计攻击载荷或外部利用流程。未包含 tensor 推理、训练质量或性能实验；也不把这组测试作为模型已接线的证据。

## 锁文件范围

本改动不涉及依赖，Cargo.lock package delta 与 MODULE.bazel.lock delta 为空。若 ROOT 合并阶段产生任何额外 Cargo 依赖变化，按实际 AGENTS 在仓库根执行 just bazel-lock-update，并记录相应 MODULE.bazel.lock；不能以本包的零依赖判断覆盖新增变动。
