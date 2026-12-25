# V12 音频报告 fixture 的 json! 结构拆分

## 结论和精确修改面

本候选只修改 codex-rs/hepta-infer-worker-host/src/audio_text_completion_tests.rs 的 fixture()。原根对象的 44 个字段按原出现顺序分成 16、13、15 个字段的三个 json! 调用，再消费三个 Value::Object，依次 extend 到一个 serde_json::Map，最终返回 Value::Object。原对象的所有 key、值表达式、嵌套对象、数组及数组顺序均原字保留。没有修改 crate recursion_limit、Owner、Cargo、default features、锁文件或资源帽。

父源 blob 0718bb6e32b05fe987b38be0891354271ff7f261，18,372 B，SHA256 fd26e6539faaa7ff23116e4a585a62021750a373ab500e0623a9b6683c486644。候选完整源及精确 patch 在本包清单中；差分为 4 hunks、+10/−2，共 12 改行。

## 已完成的静态核对

三个 macro body 按顺序加回原换行后，与父 macro 的整个 body 逐字相同。独立的逆文字替换恢复完整父文件，unified patch 的两个方向也分别恢复完整新/父源。fixture 之外全部原字；尤其从 write_report 开始的全部测试和辅助逻辑不变。本文件 12 个原测试、19 个 assert!、15 个 assert_eq!、1 个 assert_ne! 保持原字。原音频总 23 项包括其他模块；本次不改其名字、断言或入口清单，不把本文件 12 个测试叫作全部 23 项。

44 个根 key 全部唯一，字段表列出三个连续分组。三个对象在数组中按原顺序构造，每个原值表达式仍求值一次。嵌套数组未经过排序或重新构建；Map::extend 消费原 Value，不重新计算值。对于默认按 key 排序的 serde_json::Map，合并后的排序与原单对象相同；若启用 preserve_order，三个连续分组按原顺序插入也保持同一根字段顺序。三个 json! 均为对象字面量，let-else 的非对象分支不可由这些固定表达式达到。本论证不是编译执行结果。

## 实际失败的边界

Root 报告本轮 v12 H 为 1a2ae4441ed-d253-28524，exit 1，完整双 EOF 393/0。首组六个 explicit_profile_ 测试真实通过，第二 compile_real_worker_host 返回 101；完整 851 B stderr 与固定 stdout 诊断定位到本文件原第 51–90 行的 json_internal! 递归上限。本审只完整读取并核实父源码，尚未自行读取 Root 正在核收的整份 RESULT/Cargo 流，因此不把该报告升级为本审独立实际核收。

新源码把一个宽对象拆为三个独立宏展开，以减少同一宏实例的递归深度。尚未运行 rustc/Cargo 或任何测试，不能预报下一轮编译通过。原 v12 失败、已过六项及未运行其余项各自保留。

## 后继原 40 项的最小计划

建议另建独立后继验证根，仍执行原 10 命令、原 40 案例、相同 Owner/Cargo/default features/lock 和数值帽。v12 的六项成功只作为历史事实保存；新轮只有实际再次完成 40 项才能报告该轮 40/40。若 Root 另选仅执行余项，报告必须明确分组和来源，不能把历史六项加到新轮分母中冒称单次完整通过。

复用原活动 v6 checkout/cache/target，不建立另一份冷 checkout。根据 Root 已知执行顺序，v12 已进入 warm 并写入 observed_path_tests.rs 的原 +34 B 宏修复；后继必须先按真实末态核该文件，不能重复应用，也不能再使用早期 0 命令失败的前提。MODULES.json 既存仅读，r2/r3 隔离不重做。唯一新增写入的生产树内容应是本 fixture 原 pin→候选 pin，文件数不变，字节数增 274；完整树的绝对计数/摘要待 Root 实际末态核验后才填写。

Root 提供 v12 完整 RESULT/manifest/命令原件后，再绑定新 parent/保留域、当前 profile 两端、warm 树/全部 cache/既有 compiled artifacts 的身份。新根计入完整磁盘计量；已有 v12 输出和证据只读保留。现包没有新请求、没有预填父成功或当前原生树身份，没有启动 H、写宿主或更新 Git ref。
