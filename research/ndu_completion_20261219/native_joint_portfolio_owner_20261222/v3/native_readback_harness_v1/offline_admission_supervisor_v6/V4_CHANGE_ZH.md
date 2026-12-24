# v4：从已核验的同内容独占副本读取缓存

v3 原 prepare H 1a2a57d6708-d253-16f63 exit1，原 RESULT SHA1084e0e486d6cf569706d4c667af3f91b55dc9eba19c9206ed0a26ebdfbcd3a5 保留。
原共享路径首项 Inflector-0.11.4.crate 已缺失，故该阶段在复制任何 cache 文件前失败；不能据此推断其他共享文件是否仍存在或消失原因。
v3 的 core/state metadata 未授权或执行，/dev/null 只读 stdin 修改也尚未由该阶段实际子进程验证。

## 相同字节的独占来源

新来源固定为 /home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v2/execution_v1/cargo_home。
它是实际 v2 prepare 已完成的目标副本。新只读 H1a2a580bf8b-d253-16fa7 在共享 OWNER 锁内逐项核对原清单的2511普通文件：bytes/SHA/mode全部相同，总411184266B。
原文件条目完全未变；未新增/替换 crate、Git版本、前缀或包集合。缓存只读检查耗时0.881968s wall/0.352138s CPU，峰值45816KiB，0 Cargo/模型/LP。
新输入清单 JSON524574B SHAda74634519f7f98e33d89ea8e4d4bde8f24a89c6936497145f9757b8e3de295c；xz117944B SHAf0df7bc2794c100640b4f43764f6c804bdceea36164a6048d917fc0fc9b391f9。
新清单只重绑 source_root、附旧清单 SHA和实际副本验证来源；所有 files 条目仍按原清单一致。
实际审阅源码为 CACHE_READBACK_SOURCE.py；原 RESULT 字节为 OWNED_CACHE_READBACK_RESULT.json；公共 H 投影在 INPUT_PIN_RECEIPT.json，原始 nonce 回包仅私存。

## 原生原件旁证和边界

上述同一只读工作另核18项 Native关键文件bytes/SHA/mode/mtime及原Cargo.lock，全部与v3失败前实际记录一致。
这份独立事后依据见 SOURCE_BINDINGS.json；未回填 v3 RESULT 缺失的 native_after，也没有重跑 Git或任何 Rust tests。

## 最小修订

新根 /home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v4；各唯一key后缀v4。四个运行模块全部与v3原字节相同，固定metadata argv/锁准入/隔离/预算均不变。
只变 CONFIG/来源pin/历史绑定/新root与key/对应说明；原v1/v2/v3源与失败产物全部保留。
新的 prepare/core/state 阶段尚未执行；根发布本次来源与源后才可逐阶段授权。实际编译、Native互操作和后端接线仍未由本包证明。
