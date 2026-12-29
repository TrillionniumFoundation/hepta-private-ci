# 将历史 v2 真实冷读结果导出给既有 Rust 消费者

[已验证] 在原机使用固定 `6f9c1d5adba582098378573a56cee66a112c15ec` 的原始 `produce.export_case`，导出 `saved_0p1b_v2`。没有调用 `produce.produce`、重新运行模型或生成新权重。原 `fresh_tiny` 案例及它的 frame、两个 projection 原样保留，供二例入口和名称相关控制继续使用。其 provenance 描述此前的 tiny 执行，本次没有再次执行 tiny。

## 证据与传递

原会话由已有测试授权固定于本地。调用方把原始标记摘要、绑定、游标 3 与四个事件分开交给读取进程，读取进程使用重组基座和五件独立副本，实际恢复到代际 8、游标 7。该次管道返回过程留有 215,934 字节整件 NPZ 的摘要及十个数组摘要，没有另存这份管道内容。本次使用与该返回全部对应的原始 v2 resume/SUFFIX.npz，先核对整件及十个数组，再导出新 frame。没有把先前的 v1 数据重标成 v2。

`export.py` 另行核对原始 v2 的 16 项来源。原 v1 仅 14 项，新增项是 READBACK_V2.json 和 session_v2.py。本例与 v1 的上下文只差 source，输入位型、hidden、上下状态、两套完整 ACT 矩阵及数值参考保留已有含义。两个视图均使用代际 8 的同一后缀。它们不是两个独立任务。

- 原始 CASES 为 `3224d37b9ef94dabdcc7b0d9ca8827947038382ad471ba00f31208db53a17f71`。
- **独立保存的新 CASES 预期值**为 `537b5d7b3b1d36dec5f2971cb387f66f1a9ad1ca53f44ae5ba94695f4f45a6ca`。启动原生消费者前需用调用方保存的这个值核对，不从对端输入临时生成预期。
- 仅限已授权测试环境的 `native_v2_input.zip` 为 66,306 字节，SHA-256 为 `635c5fa3b0b48cc7ad2db8ba8ee1b0814ee2640caf08f51cd0a51ec48d3b81bc`。七件 JSON 都在包根，展开共 150,841 字节。包内含必要的数值和绑定字段，禁止公开上传。它与 ACTUAL.npz 都不包含在本脱敏目录中。
- `export.json` 是导出时的原始摘要回执，`process.json` 是脱敏启动记录。标准错误流 110 字节，保留摘要。没有新授权、外部采纳或任务质量证据。

## 核对方式

在本目录只用 Python 标准库即可复核已有摘要。第二条可选地绑定历史调用方回执；第三条需要使用授权环境的实际输入包和新的原生结果。

```sh
python3 -IBO verify.py
python3 -IBO verify.py --session "$RECEIPT_71"
python3 -IBO verify.py --bundle "$INPUT_ZIP" --native-stdout "$RUST_STDOUT_JSON"
```

包模式逐文件核对后，从已有隐藏量和 ACT 位型用整数重新核算两例 16 行共 64 个 Q24 参考值，不运行模型。只提供 --bundle 可独立验证输入。提供 --native-stdout 后还会检查实际返回与参考、双头输出和权限边界。原生进程、二进制、命令参数和退出码必须另附运行器证据。导出收据中的 native_invocations 仅统计导出过程，不代表后续 Rust 执行状态。

原机目录按已核实历史 `QUALIFICATION_JOB.json` 的 `Path(job["cwd"]).parent` 加 `hepta-hcsn-ce49-native-6f9c1d5a-75/` 定位。此处执行 `python3 -IBO verify.py --on-site` 已通过。它额外核对原始归档、调用方收据、原始预期、十个后缀数组、实际补丁和 V2 绑定。没有这些原件时不能只靠脱敏回执独立证明输入来源。

## 原生运行入口

在同一源码版本 `tools/hcsn/editing_continuation_20261228/native_bridge/rust` 目录执行。传入已检查并解包的新目录绝对路径。需原仓 Rust 依赖、可用离线锁和单独的实验授权。

```sh
just test "$INPUT_DIR" 537b5d7b3b1d36dec5f2971cb387f66f1a9ad1ca53f44ae5ba94695f4f45a6ca
```

原生资格把输入交给真实 SharedEncoder、完整 ACT 投影和两个测试 CellHead。两个头是数值回声与取反，借用返回仍为 DENY_ALL。不能当作生产路由、对真实用户任务的学习收益或任何额外许可。

## 从已有原件重新导出

原机独立导出目录保留 `export.py` 与 `fixed/`。后者是从上述冻结版本读取的 7 个文件，路径、Git blob、字节数、SHA-256 列在导出程序 PINNED 中。该程序使用原样上游模块，在 Python 导入路径中同时加入原始 20 文件部署目录和已核实的第 71 轮测试目录。执行条件为同目录下的原始 CPU Python 环境、历史归档和 71 轮原件、完整重组待验基座指纹。历史调用为 `-IB export.py`。此命令只适用于未产生任何本轮输出的独立新副本。现有目录已验收，不得覆盖。确认现有结果时只用只读核对命令。

## 独立 Rust 消费者回放

[已验证] 联合提交 `9240a9bfd90a2b520fdf6e9a8b569d3a5ff82492` 对应树 `a0edb2a962e1ca9506d283ae407970624f29d17d`。原生桥接源码与私仓 `6f9c1d5a` 的工具子树相同。使用 Rust 和 Cargo 1.96.0、just 1.58.0。首个项目依赖缓存缺四份归档，离线 metadata 在 itoa 1.0.19 处退出 101。保留失败记录，改用原机已有的 Cargo 缓存，逐一核对全部 21 份注册表归档与锁文件摘要。没有改锁、替换依赖或联网补取。桥接 Cargo.lock 的 SHA-256 为 `59d73497ba185fa4a38ce970fbbeb5812d5827ab8382008eab90122a80cd51ec`，原生产物为 `36d0fd10fbe962b20d465a036a27fa6d216e99edce1fd13d9416b855ea97c511`。

| 输入 | 退出状态 | 内置检查 | 行数 | stdout 字节 | SHA-256 |
|---|---:|---:|---:|---:|---|
| 原始 v1 | 0 | 45/45 | 16 | 26,073 | `082544957ad3707e6afe7b6a4581553c7a722be0cf70706bbffcfabb6a793ae7` |
| 导出 v2 | 0 | 45/45 | 16 | 26,684 | `0521b016159b7c7151034b6ba98781c9b4b06f5f280bbd680bc9832a9c9048f4` |
| v2 新进程复读 | 0 | 45/45 | 16 | 26,684 | `0521b016159b7c7151034b6ba98781c9b4b06f5f280bbd680bc9832a9c9048f4` |

逐行复算覆盖 16 行、每行 4 个 Q24 值。八行 tiny 的输出对象完全一致。八行 0.1B 的三个身份字段随来源改变，数值、两头结果、缓存条目数、调用次数和共享分配保持一致。两组最大绝对残差分别为 1.1920928955078125e-7 和 4.172325134277344e-7。每次重放只使用同一份历史材料。所有借用均无权限。

## 收据复核

本目录提供归一化行记录 `rows.json`、独立原件核对输出 `native_check.json`、原件侧汇总 `original.json` 及无权重离线结果 `result.json`。输入包、原生 stdout、数组和权重继续保存在受控设备。前两条 Python 命令只做脱敏投影与前次会话记录的核对。最后一条需要原始输入及含 v1.out、v2.out、v2repeat.out 的执行目录，才会重算原始行和数值。

```sh
set -eu
sha256sum -c SHA256SUMS
python3 -IB compare.py | cmp - result.json
python3 -IBO compare.py | cmp - result.json
python3 -IBO compare.py --runs "$RUN_DIR" --bundle "$INPUT_ZIP" | cmp - original.json
```

[未解决 / 纯概念] 该入口只验证离线导出至原生接收。仍需真实请求跨重启采用、独立消费、撤销与后续任务证据。回放检查不能替代新任务、独立运营域、质量提升、生产资格或所有权授权。
