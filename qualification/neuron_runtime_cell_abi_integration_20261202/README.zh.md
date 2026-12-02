# Neuron V2 runtime 与 Cell/静态 feature ABI 的真实 Git 集成

**集成树的完整原生包门已通过：282 项通过，0 项跳过。** 首轮出现的真实超时及随后按原门复验的全部记录一并保留；三次真实 Git merge 保留了 runtime、Cell/ABI、环境更正和 Windows 测试修复各自的历史。

本目录保存同一源码树的实际构建和原生测试证据。它没有将分别通过的父分支测试数量相加，也不把库级集成当作普通 daemon 已启用 Cell 在线学习、Neuron V2 导出或 PoUW 奖励。

## 1. 精确输入与保留的历史

| 输入 | 不可变 commit | 作用 |
|---|---|---|
| Neuron V2 原修复，PR #7952 | `4beb35851a31254f42672a6323c1db1200d33d82` | 完整 runtime tuple 绑定、私有 raw helper、pending/独立 witness/当前 checkpoint 导出守卫 |
| Cell feature ABI 修复，PR #7956 | `e7ce4f83a805a00eb6b9c5aad9490c96a0a199ab` | 在 Cell 系列上绑定 tokenizer、preprocessor、normalization、quantization 等完整共享 feature 坐标约定 |
| Cell ABI 的父分支，PR #7926 | `e74adcb76798ae45e5a03ce026c97648ba42367d` | Cell、head、edge、partition 与耐久 owner 系列 |
| 词表及环境证据更正，PR #7953 | `426dff20ef7f408ce52479b1ec0ddfbc117fb027` | 合法技术词 reencode 和保留原记录的工具链元数据更正；无 Rust 生产修改 |
| Neuron Windows 测试生命周期修复，PR #7952 | `66fc246b774c2caf1c120c1f5757eb42b1274b32` | 在原 owner 句柄上读取或释放 owner 后读取；不改变生产锁 |

实际共同祖先为 `d28e19fb275915ec6336ca8c0e2a4d87ad871975`。浅克隆经过正常补足历史，Git 自身验证了共同祖先与父子关系，没有把缺失历史判成无共同祖先。

三次真正合并都保留父历史：

- `600809cc4f3823edfc8438056a979157e1b44bf5` 的两个父节点精确为原 runtime `4beb3585` 和 ABI `e7ce4f83`。
- `d9a599353b3194609a2bb21d052762f6a21b0d25` 再合入 `426dff20`；这一阶段确认没有 Rust 修改。
- 本次被测试的 `8e7b11e85bde177a9194f7c1ec477aa0a2d60ea0` 再合入 `66fc246b`。

Git 自动合并成功，没有文本冲突。实际共同改动的生产文件为 `lib.rs` 与 `sparse.rs`，逐行静态复核确认 Cell exports、完整 shared feature ABI、原 scope/objective 检查仍在，V2 模块、导出守卫和 replay-only projection count 也完整保留。全部 103 个包内文件的来源对照记录核验了每个文件对应的父分支版本或两边合并结果；同树原生测试另行执行。

## 2. 原生测试和保留的首轮失败

命令在本集成树的 `codex-rs` 目录运行，使用独立 target：

```sh
just test -p codex-hepta-neuron --offline --test-threads 4
```

工具链由真实运行目录查询：Rust 1.96.0，rustc commit `ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96`；cargo 1.96.0、just 1.51.0、cargo-nextest 0.9.137。实际 target 的 `.rustc_info.json` 也单独保存。此前某个父分支在仓库根记录宿主默认 Rust 1.95 的元数据错误已在 `426dff20` 追加更正，未改写原始记录。

首轮 [native/test_receipt.json](native/test_receipt.json) 和 [完整 stderr](native/test.stderr.log) 保留 **282 项运行、281 项通过、1 项超时、0 项跳过**。唯一失败为 `journal::tests::every_partial_frame_boundary_recovers_only_the_predecessor`；默认 local profile 的 60 秒门和 1 次自动重试均被原样执行，两次都超时。包源码和已列入核验的 166 个构建输入运行前后 SHA-256 完全一致。

这个测试逐个截断点写入真实日志、重新恢复并验证已提交前驱，同时要求实际文件持久化。失败附近的 [storage_load_after_timeout.json](storage_load_after_timeout.json) 保存了高 I/O pressure 的实测，`/tmp` 与仓库所在 `/dev/sda2` ext4 共用磁盘。当时存在其他协作任务的 V8 缓存复制与 Git materialize/后台打包；这一观察只能说明存在争用，不能单凭它断言超时的唯一原因。

| 运行 | 实际选择/通过/跳过 | nextest 时间 | 整个命令时间 | 输入摘要 |
|---|---|---:|---:|---|
| 首轮完整包 | 282 / 281；1 timeout / 0 | 171.259 s | 273.986 s，含首次构建 | 原列入的 166 项不变 |
| 原门精确单 case 复验 | 1 / 1 / 281 明确过滤 | 6.522 s；测试本身 6.517 s | 9.129 s | 增补 profile 后的 167 项不变 |
| 原门完整包复验 | 282 / 282 / 0 | 14.880 s；原超时 case 10.895 s | 16.158 s | 同一 167 项不变 |

[单 case 回执](native-targeted-retry/test_receipt.json)、[完整包回执](native-full-retry/test_receipt.json) 和各自完整日志均已保存。窗口协调时，大块复制已经结束，另一个协作者只可逆暂停了它自己的 Git materialize/GC 作业；依赖下载仍在进行，未声称独占空机。单 case 开始时 io full avg10=5.88，结束时4.30；完整复验开始时 .54，结束时6.70。压力样本及 profile 的字节摘要保存在每轮 evidence 子目录，前置样本另见 [storage_load_before_retry.json](storage_load_before_retry.json)。这一结果支持同一源码在较低观察到的 I/O 压力下通过原门，不构成独立操纵单个因子的因果实验。

复验不改变 Rust 源码、60 秒门、自动重试规则、临时目录或断言。单 case 过滤只用于辨别具体失败，随后完整包门才判断组合树是否通过。首轮使用的 [run_native.py](run_native.py) 保留；[run_native_followup.py](run_native_followup.py) 额外记录精确 nextest profile 字节摘要、原 profile 与 HEAD 一致、继承的相关非秘密环境变量和前后压力样本。

完整门通过后执行 `just fix -p codex-hepta-neuron --offline`、`just fmt --base 4beb35851a31254f42672a6323c1db1200d33d82` 和 `git diff --check`，全部 exit 0。最终 167 个源/构建/profile 输入摘要仍与已测试版本完全一致，没有新增 Rust diff。[finish/receipt.json](finish/receipt.json) 保存命令、日志摘要和结果；按仓库工作流，完成 fix/fmt 后没有再次运行测试。

这只是当前主机上的原生 Rust 组合门。Windows Bazel 结果与完整 workspace gate 各有自己的证据，不能从这里推导通过。

## 3. 当前生产接线的实质边界

[Cell 到 Neuron V2 的逐项语义分析](CELL_TO_RUNTIME_GAP.zh.md) 确认：Cell 耐久 owner 已经有独立见证，但其共享日志帧 anchor 与 Neuron 的单实例 sparse checkpoint anchor 证明不同对象；二者不能直接互换。Cell V1 identity、scope、body 和资源回执也不能重贴 V2 标签。

[owner_api_coverage_manifest.json](owner_api_coverage_manifest.json) 保存集成 HEAD 的 3,957 个文件、56,970,489 bytes 的精确范围及摘要，命名范围 tracked 文件遗漏为零；[owner_api_coverage_matches.txt](owner_api_coverage_matches.txt) 保存全部匹配。它是针对 15 个明确命名 API/type 的词法引用覆盖，不是完整调用图或全仓库语义审计。

已有 `AgentdNeuronOwner` 和 `run_neuron_tick_v1` 两个真实宿主包装，均接收已经构造的 runtime 并转发 tick。在其定义文件之外，本检索发现的是各自 `lib.rs` 的公开导出，尚未发现普通 daemon startup 创建和调用这一链的证据。Cell owner 的主要 API 仍位于 Neuron 库内部，未建立 owner 到当前 bound V2 export 的映射。

可安全推进的下一步是 Cell 自己的 owner-bound 当前见证只读导出；真正的 Neuron V2 导出还需宿主持久化身份映射、新一代 binding/journal/witness 生命周期及目标 runtime 自己的真实提交。该设计目前仍是待实现边界，不是已闭合的生产接线。此集成不授予 FinalUse、外部动作、模型发布或奖励权限，也没有更改已有 24 小时科学实验。
