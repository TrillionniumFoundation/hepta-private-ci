# 三 crate 域上的 nextest 配置等价限制

## 失败原因与变更范围

首次原 `just test -p codex-hepta-neuron --offline --locked` 在配置解析阶段
exit 96：原 monorepo 配置的八条 override 引用了不在隔离 workspace 中的
package。执行了零项测试、零次 cell 求值。原始失败保留于
`BUILD_RECEIPT.json`，未改写成通过。

原配置全文 SHA-256：
`21c130811b0127df646540429006b71dc802903e688e9a804efdd9f8e6d2ea85`。
派生配置 `nextest_three_crate.toml` SHA-256：
`6035f7c9db0d3418f3eaa34377c6dd7793d24d5b302e6b9902c94c44ab0c9372`。

`derive_nextest_config.py` 只接受此已读原文件 hash，并从实际三个 crate 的
Cargo.toml 读取 package 名，要求其集合恰为：

- `codex-hepta-neuron`
- `codex-hepta-infer-core`
- `codex-hepta-types`

## 等价性证明

令 (T_D) 为上述 package 中任意测试的集合。移除的每个过滤式均为

\[
P_q(t)\land R_1(t)\land\cdots\land R_k(t),
\]

其中第一项是 `package(q)`，q 是不含任何 glob 元字符的字面名称，且
不等于三个 package 中的任一个。根据 nextest 的官方
[filterset 语义](https://nexte.st/docs/filtersets/reference/)，package 默认
使用完整名称 glob；无通配符时就是字面匹配。因此对全部

\[
t\in T_D,\qquad P_q(t)=\mathrm{false}.
\]

这些 override 对当前域的任意测试恒不匹配。删除它们不改变任何测试命中的
override 有序序列，也不改变默认配置的继承或覆盖结果。即使右侧包含嵌套
OR，顶层的 absent-package AND 项仍然是必要条件。脚本仅接受可审计的
这种形态：遇到顶层 OR、差集或未知结构即保留，不凭名字猜测可删除性。

| 原 profile 与从零计的索引 | 恒假的必要 package 项 |
| --- | --- |
| default 2 | codex-app-server-protocol |
| default 3 | codex-app-server |
| default 4 | codex-core |
| default 5 | codex-windows-sandbox |
| default 8 | codex-hepta-learning-ledger |
| default 9 | codex-hepta-learning-ledger |
| default 10 | codex-hepta-operations |
| local 0 | codex-app-server |

原 default 索引 0、1、6、7 的四条 override 全部保留，包含两条 Windows
平台规则；不因为当前是 Linux 就删掉它们。所有七个 `test-groups`、每个
`max-threads`、default 30 秒/两次慢超时门、一次 retry、local 对 default
的继承及两个 JUnit 路径均不变。未新增任何 test filter 或跳过条件。

脚本还把派生 TOML 重新解析为结构，验证其恰等于原结构仅移除上述八条。
空 `overrides` 数组和缺省空数组统一后，所有其它字段深度相等；保留的规则
相对顺序也相等。逐条原始规则和证明载于
`NEXTEST_CONFIG_EQUIVALENCE.json`。

此证明限于三个实际 crate 的测试域，不声称已运行 app-server/core 等被省略
workspace 成员的测试，也不允许以后不重新核对 package 域就复用该配置。

## 仍使用原仓库测试入口

保留原 nextest 配置文件、justfile、`scripts/run-nextest.py` 和真实 nextest
可执行文件。在 ROG 已有隔离树 `base_snapshot/codex-rs` 下运行：

```sh
just test -p codex-hepta-neuron --offline --locked --config-file /home/qian-qi/pft-native24-port-fdb818f4-v1/nextest_three_crate.toml
```

原 wrapper 本来就为显式 `--config-file` 选择 nextest 的完整 metadata 路径。
这次 metadata 是已规范化并核验的实际三个 crate、27 个包，原实际 lock hash
为 `34f9e79814d6385e2fe2fc80e42e3466f581b948d5c22e9c6d4fd97f424b4d55`。
没有改成 `cargo test`，没有伪造 package、测试执行器或空测试。

本次配置派生新增科学调用为零。后续成功或失败必须由真实测试进程 receipt
记录，并单独绑定该派生 config 的 hash；既有源码 freeze 不被静默改写。
