# nextest 0.9.143 JUnit 路径勘误

结论：当前候选 helper 的两处 JUnit 读取路径必须修正。此前把 CARGO_TARGET_DIR 当作 nextest store 的根目录，这是错误的；本附录纠正该判断，并保留旧审原件。

## 固定证据

本审从 nextest 官方仓库分别按已发布 tag `cargo-nextest-0.9.143` 和固定 commit `60fa45f638ffc3f35e74afa65737f45fcd32db2a` 完整获取下列三个源文件；两种引用取得的各 Git blob 完全相同。仅静读相关配置、构造和路径拼接分支，没有运行 nextest。

| 官方源文件 | 实际 Git blob |
|---|---|
| [default-config.toml](https://github.com/nextest-rs/nextest/blob/60fa45f638ffc3f35e74afa65737f45fcd32db2a/nextest-runner/default-config.toml) | c95b05aec8508f1e4e2093578662219471c82b3e |
| [config/core/imp.rs](https://github.com/nextest-rs/nextest/blob/60fa45f638ffc3f35e74afa65737f45fcd32db2a/nextest-runner/src/config/core/imp.rs) | 8bf56f72122ddab41698108c1a2c0f3acc7b4066 |
| [config/elements/junit.rs](https://github.com/nextest-rs/nextest/blob/60fa45f638ffc3f35e74afa65737f45fcd32db2a/nextest-runner/src/config/elements/junit.rs) | a394d050b9a3c659e44b851bbc35eca08b36ccc3 |

另完整重读本项目固定配置 `codex-rs/.config/nextest.toml`，Git `b4d157a15341bce7a32d6a1eb7003787d3ede138`：没有 store.dir 覆盖，local profile 的 junit.path 为 junit.xml，inherits=default，原 retries=1 保留。

## 由固定源码得到的精确路径

default-config 的 store.dir 是 target/nextest。make_profile 从 workspace_root 拼接该配置目录，再附加 profile 名；junit() 将该 store_dir 传给 JunitConfig::new，后者再附加 junit.path。
这里没有将 CARGO_TARGET_DIR 代入 store 路径。该环境变量控制 Cargo 构建产物目录，不能用来推断这份 JUnit 报告的目录。

本门的 Cargo workspace 位于实际 source checkout 下的 codex-rs，profile 为 local，因此应读取：

```python
source / "codex-rs/target/nextest/local/junit.xml"
```

候选 helper `2d11eefa5215e2b7e4efc89b5609fff872b82ca3` 的 retain_junit() 和 finally 回收分支均错误读取 out/work/target/nextest/local/junit.xml。最小修复是同时改这两处读取位置；保持 CARGO_TARGET_DIR、完整 source checkout、测试命令、nextest 配置、预算和验收条件不变。新 source/RUN 的独立重绑仍须按 ROOT 的 loaded harness 修复结果办理。

## 实际失败与审查边界

repo_audit_v2 报告其完整列举旧 E873 run 50272875469 的 ZIP 97 members，未见 JUnit/XML；此清单是协作者的实际原件观察，本审没有再次获取该 ZIP。
ROOT 和协作者已从旧原日志确认测试真实执行且 exit=100。未收回 XML 不撤销这些原日志，也不证明测试没有执行；同样不能从日志重建 XML 冒作原件。
source 的 Git clean 状态不包含被忽略的 target 产物，因此 Git clean 不能代替 JUnit 的明确读取与归档。
旧 run 的 XML 是否仍可通过原 provider 保留物取回，不在本次静态审计的证明范围内。本修复也不能追溯生成旧 run 的原 XML。

独立候选审查 `cdc4638dfa0adc45f7f2b74662e4f018c20563fa` 的“未见静态阻断”结论仅记录当时阅读范围；本附录标明新证据发现的具体阻断，修复并完成最后 source/RUN 绑定前不据该旧结论触发门。
本次 H=0、测试/编译/fmt=0、配置修改=0、模型或科学执行=0、Git tree/ref=0。仅普通公开源码读取及审查文件保全。
