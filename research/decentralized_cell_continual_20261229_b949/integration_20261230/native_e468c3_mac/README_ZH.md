# e468c34 原 Bazel 门禁完成；原生派发未确认

固定源 `e468c34cfab97c3649c9cfb0082ae7f02823c311`，tree `6e92be8b22190bc53f540d191890473dbb1c4156`。Mac已核实25项变化文件及原MODULE需要的61项Bazel支持文件，完整原Cargo工作区、清单、脚本、docs/modules/MODULES.json保留。SOURCE_BEFORE_BAZEL.json记录精确身份。

Cargo.lock仅在worker dependencies中增加既有codex-hepta-memory，仍1525 packages，没有新第三方包。实际419848字节，SHA256 `815483fa4686c77f131472625eea23abfa17b7405c67dc8d2d7aa1c4d3e684dd`。

## 真实执行

原just bazel-lock-update首次exit2：既有V8和rules_perl缓存缺文件。定向fetch --force在V8 build setting读取时失败；隔离目录后，残留recorded_inputs仍指向旧目录，两次原更新返回37。全部失败日志保留。

仅将已确认损坏的两个缓存版本及其recorded_inputs可逆隔离，保存原路径、目录身份、索引字节/SHA；没有补空BUILD、删除整个Bazel/Cargo缓存、禁用验证或改变MODULE/.bazelrc。只重启本工作区自行启动的Bazel服务，未动Rust进程。最终原命令均成功：

- just bazel-lock-update：exit0，18.198秒。
- just bazel-lock-check：exit0，2.461秒。
- job `1a2c8d935cc-49c7-27af7` 终态succeeded，完整持久输出、无截断。
- MODULE.bazel.lock前后完全相同：1750757字节，SHA256 `0e69d65397445cb33f2b811d46d221099452059e76433598586d646f7d8e6f29`，blob `f936f3864e540dd8e6b80fe80274bfd77b31a08a`。没有实际生成差异，源码仍固定e468，不伪造锁修改。
- 原platforms/rules_cc解析warning保留，未关闭检查；check报告无BuildBuddy key并使用本地配置。

## 原生队列不能记为执行或通过

准备的唯一队列覆盖whole Agentd lib（含9 bootstrap）、whole Neuron（8 polish与原Q24反例）、whole artifacts（原256节点case和7 memo回归）、同源CLI构建、新native_turn_replay和既有worker capture。此前target/debug/codex不存在；队列仅在同源cargo build --locked -p codex-cli --bin codex成功并记录二进制SHA后执行Replay，不使用安装版替代。

process_start首次MCP timeout；完整同参数、同幂等身份的核对也timeout，未取得job id。SOURCE_AFTER_BAZEL.json只读探测同样timeout。因此本检查点不能证明队列启动或任何native测试通过。native_queue.py和NATIVE_QUEUE_REQUEST.json保存准确输入；NATIVE_DISPATCH_STATUS.json保存原始错误。不得另开可能重叠的Rust队列，后续须核对原身份并读取实际日志。不得回填先前b05失败。

本证据提交仅增加研究记录，未改受测Rust、Cargo或Bazel来源。
