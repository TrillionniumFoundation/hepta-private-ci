# 325 联合构建输入与 Bazel 对照

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > bazel325witness.zip
echo "fa333dddfe8be70170cbebde4f27cff542d38915a4a626e19ae7bc0c3e833f76  bazel325witness.zip" | sha256sum -c -
~~~

# #299 至候选 #325 的源码差异

[已验证] 在 ROG 上通过只读 Git 索引和两份实物文件核对。#299 树为 `2a16934a1858beaec3a866a0193c14d663d655be`，候选 #325 树为 `da27ee16361565c3c9fbd8b2e779e98729642679`。候选的 Git 索引在前后两次读取时均为 `fd40b954b1881169982e587924ddf412f260f318343f150056cdfb4d90f5e37b`。使用 `git --no-optional-locks`、关闭懒加载及远程协议，未在候选工作目录中写入。双锁及工作进程宿主的 BUILD、Cargo.toml、lib.rs 和仓库根 defs.bzl 均相同。

[已验证] 两份索引分别有 23,812 和 23,979 项。逐层重算两棵 Git 树的目录，从根逐层展开所有变化目录，得到新增 167 项、修改 5 项。其中 research 有 131 项、experiments 有 33 项、scripts 有 6 项、codex-rs 有 2 项。与此前 #299 四目标 Bazel 依赖查询声明的 3,993 个私仓路径相交，恰为以下两个 Rust 测试文件。

| 文件 | #299 字节 | #325 字节 | 改变 |
| --- | ---: | ---: | --- |
| cell_sequence_bridge_behavior_tests.rs | 19,327 | 20,352 | 复用 committed_readout 和动态预期分配量，新增最大宽度用例 |
| cell_sequence_bridge_tests.rs | 9,670 | 9,787 | 用输出宽度除以 100 向上取整计算 top_k |

[已验证] 两个版本的四份文件原始字节均保存在压缩证明中，可复算 SHA-256、Git blob、行差异和包含它们的 Git 目录。新增的宽度 256 用例标有 `#[ignore]`。测试夹具按照 `(4 × 2 + 2 × width + 2 + 2 × 4) × 8` 计算预期字节数。

| 宽度 | 预期 top_k | 测试断言的字节数 | 标准测试默认忽略 |
| ---: | ---: | ---: | --- |
| 5 | 1 | 224 | 否 |
| 256 | 3 | 4,240 | 是 |

[未解决 / 纯概念] 表中为测试源代码预期，不能作为运行时实测、成本上界或收益记录。没有在 #325 调用 Bazel 或 Cargo，也没有断言两个版本的普通制品必然相同。若要判断 256 用例，应另查包含该测试名及其实际执行结果的同版回执。

## 离线复核

```sh
sha256sum --quiet -c SHA256SUMS
python3 -IBO validate.py
```

使用 Python 3.11 或更高版本标准库。验证器在两种 Python 优化模式中重算变更路径与夹具预期。Git 根和查询来自原运行机的采集记录，本包不能独立认证运行机身份。仅供私仓留证。
