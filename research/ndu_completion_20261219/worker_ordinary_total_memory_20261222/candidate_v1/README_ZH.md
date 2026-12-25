# 普通 worker 运行的多模型内存总量修复候选

状态：SOURCE ONLY。0 H、0 Cargo／Rust、0 AST／import、0 模型、0 host/ref 写入。只创建不可变 Git blobs 并全文读回。

## 确定缺口

在固定 e167b8595493fa045abe03a34f76531b1cc6248b 以及末次正常 ref f10794e6d76662f112811970ae2aa9d79e185d4a，`InferenceWorker::run` 只检查 selected 模型的 max(loaded resident, driver observation) 是否超过整个 worker grant。其他已加载模型的 resident 没有进入此运行期门。原 `load_model` 已核加载时累计量，不能保证 selected 模型运行期报告增加后仍合帽。

此值的 selected-model 语义不是新定义：同文件 `run_neuron_features_borrowed` 先计 other_residents_bytes，再计 selected peak／transient；原 `single_observations_keep_the_loaded_model_residency` 和 `single_feature_budget_accounts_for_other_loaded_models_before_and_after_dispatch` 明确覆盖该语义。新修复不把返回字段改成整进程 RSS，也不改返回结构。

手核反例：两个合法 loaded handle 各 1024 B、grant 4096 B；选中模型的真实返回为 3073 B 时，旧普通门比较 3073 ≤ 4096 后接受，已登记的总量则至少为 4097 B。两个模型不需要同时执行即可触发，因为另一模型仍常驻。这是 `GenerationWorkerSessionV1::execute` 实际调用的普通 `worker.run` 路径，不是只存在于特征夹具的分支。

## 最小实现

只在普通 run 取 mutable selected model 前累计其它 resident，使用与现有特征路径相同的 checked_add。后端返回后以 checked_add(selected observed peak) 对总 grant；溢出或超额均进入原 ModelCapacity＋poison 分支。selected 的返回 observation、token 门、terminal/unknown 门、active request 收尾和取消分支保持。

生产两 hunk，14 增／1 删；同文件已有的 neuron-feature 门完全不改。测试一 hunk，105 增；合计 120 实际改行。没有改 Cargo、BUILD、HIA、FinalNative、授权、科学 profile 或历史结果。

这是返回后准入／隔离修复，不宣称在 driver 调用中预防 OS 峰值超额，也不能认证 driver 报告的真实性。运行时硬上限仍由原执行资源 owner 建立。已有 resident 大小保持原语义，没有把某次 transient peak 持久改写为新的常驻值。

## 三项必要回归

- `ordinary_run_total_memory_boundary_includes_other_loaded_models`：四个固定报告值 512／3072／3073／u64::MAX，分别核 resident 下限、恰好总帽、超一字节、checked overflow；超额后不能再次 dispatch 或 unload；返回的 selected 数值不改。
- `ordinary_failed_run_total_memory_overrun_fences_the_worker`：后端已 terminal 但 failed，仍不能绕过总内存门；首个容量错误与后续 fence 保留。
- `ordinary_cancelled_run_keeps_no_dispatch_and_selected_residency`：取消保持零 driver 调用、零 tokens、原 selected resident 与非 poisoned 状态。

复用原真实 `codex-hepta-infer-worker-host` crate 和它原有 Driver test fixture，不制造替身 crate。TEST_PLAN.json 给出三个 exact Rust 测试名和未执行命令。当前 v5 的八 owner 测试、worker-host 先前冻结构建均不替代本新补丁的编译或测试。

## 字节与发布

SOURCE_BINDINGS.json 给两原件正常 ref、blob、完整 SHA 和首末全文相等；两原件在 e167 与 f10794e6d76662f112811970ae2aa9d79e185d4a 相同。PRODUCTION.patch／REGRESSION.patch 已用纯文本正反向严格重构，没有调用解析器或 Rust。

两份 `source/*.rs` 是完整交付文件，不仅差分。Root 可将两个生产目标合为一个 120 行改动组；元数据另组即可。实际发布前仍须核当前两个旧 blob，防并行改动被覆盖。此包没有把新 normal tree 编译或三项测试预填为通过。
