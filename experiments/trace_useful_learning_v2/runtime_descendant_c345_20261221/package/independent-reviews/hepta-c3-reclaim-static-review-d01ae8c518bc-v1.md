# C3 回收接口与 C4 无参数变化链：独立静态复核

## 结论与范围

本复核未发现阻止组合正常门槛的静态问题。仅阅读下列固定字节，没有修改组合源码，没有编译或运行这些测试。本结论不表示新增 8 项实际 owner 测试已经通过。

`RidgeReadoutFittedCandidateV1::into_fixed_anchor_state(self)` 消费原 candidate，并由 Prepared 的私有同名方法取出真实 `previous.original`，保留原始 rows、batches 和固定 g1 moments；没有由公开 snapshot 重建能力。Prepared 已关闭时，`inner.take()` 返回错误。回收过程不续期新 scope grant，也不发布、安装或推进模型 generation。

C4 `SharedRidgeReadoutBuildOutcomeV3::NoParameterChange` 返回原 fitted，因此真实调用方可以取回输入状态。新测试按实际公开链执行 fit → C4 NoParameterChange → 回收 → 第 4 个唯一 Decision → 原域 extend → 新显式 grant/prepare → 再 fit。测试同时约束原 slot history 和 registry 未推进；这比只检查私有内存仍存在更完整。

现有 `extend_fixed_anchor_ridge_state_v1` 并不因 incoming batches 为空而直接拒绝：它合并原 batches，再调用实际 `collect_fixed_anchor_state`。因此新增撤销测试用 `&[]` 仍会读取原 owner，不能绕过撤销。原域 row_index、原 published parent、完整成员与矩比较继续生效。回收后仅能读 historical snapshot；继续学习仍须实际 current owner 检查。

新增 NoChange fixture 保留原 λ=1、零 g1 prior，仅用 `Ready::new_with_content` 设置原始两行 y=1。理想 ridge 解 x 系数 ±1/3，y 与 bias 为 1/5；新 read 行 x=-1.5、y=1.5 的连续解 residual 为零，实际是否产生相同 Q24 参数必须由已写的真实正常测试断言确认。这里未把连续解计算当作 Rust 实测通过。

`Ready::new(parent_expires_at)` 仍转交原 `fixture::content()`；C4 原 fixture 不必改变。C4 发布参数为 `&mut candidate`，NoParameterChange 的 by-value 回收与其接口没有冲突。现有 C4 hooks 在读到的 descendant_sources 中保留。

## 精确所读源码

均位于 main 主机；前四项根目录为 `/private/tmp/hepta-ridge-descendant-combination-d01ae8c518bc/c3-slot-v1/after/`。

| 路径 | SHA-256 |
|---|---|
| codex-rs/hepta-agentd/src/shared_ridge_readout_fit.rs | a836081877e5d04a7b0c0e3ef50192049fd7736714b77b448a76599f2f87f038 |
| codex-rs/hepta-agentd/src/shared_ridge_descendant_sources.rs | 18b4f1aabfaf5154d3f0eb8aeb92729ac222131169b2bc9b9b8df36f0a369a84 |
| codex-rs/hepta-agentd/tests/support/shared_ridge_readout_fit.rs | 432bf5a9f169a162f5280e752de89bf2e86ab32e10a124686466cb95331cd2dd |
| codex-rs/hepta-agentd/tests/support/shared_ridge_parent_fixture.rs | 55855bf9546e5bfd17441623c8c4d91996622f9a02e23b1684e1c4e171b85041 |
| /private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc/source/codex-rs/hepta-agentd/src/shared_ridge_fixed_anchor_state.rs | 5fe4cda7f0ff1fdc7bdf25a460aadd95c5f7f2d296247c0c42e286ee3cf16392 |

本次清单 `c3-slot-v1/APPLIED.json` 的 SHA-256 为 `ead7f1bc365da487299ba0b5bdd73ffe3fc7efe6a30a4b68ad9d668eaf8e300a`，其 patch 身份为 `4405d7d609bdad515f4054316f942f67b73913cc39547d5d9f14a4fc399ba1ab`。APPLIED 的 `compiled=false` / `functional_tests_run=false` 与本复核口径一致。
