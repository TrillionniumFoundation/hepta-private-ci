# Revision 03：最终库存门的限定补审

本补审保留原 r2 独审及 F1，不覆盖原报告或清单。
实际只读对象为 revision_03 的八个 Python、两个配置与 REVISION_03.patch。
没有 import、AST、HIA/Native、模型、数组解码、Git 或原源修改。

## 修订结论

已全文读取 run_model_copy.py：8441 B，SHA256 4df1f0cc077c41b68295c5d3c846253f8582efe6ae2d0ec725f056c67abc663b。
已全文读取 REVISION_03.patch：3207 B，SHA256 1ef3540128a8193ad183c6b1c2eb214192ddda191e8afdc150c8b6397ec05892。
父 OUTPUT_MANIFEST.json 和 RESULT.json 写入之后，同一完整扫描累计 final_count 与 final_bytes。
代码继续使用原 count <= 2048 和 bytes <= 64 MiB，不增加上限；每次扫描循环检查 deadline。
成功 stdout 输出 final_count，stdout flush 后再次检查 deadline；失败不能得到实际成功终态。
因此本次确定的 F1 缺口已经在所读 r3 源码中闭合。此前 r2 的缺陷记录仍有效。

## 完整差异范围

checkpoint_snapshot、model_snapshot_owner、isolated_lease_backend、fresh_evidence 四个 Python，以及 MODEL_INPUTS、RETAINED_CONTEXT 两个配置，与已审 r2 逐字相同。
其余三个入口的实际全文与 r2 施加下列预定字面量替换后的文本完全相等：

- fresh_admission：request prefix 和 slot 的 v2 改 v3；
- snapshot_inputs：revision_02 根改 revision_03；
- snapshot_worker：新根及 stage/commit/restore 的 v3 key。

上述三件实际 SHA256 依次为 ad49bc6b739ecfb8317416bcb202ac6442d9900d26136792b178906fc17b0c55、2195ac6d9d18d8c6d25c175bb20a296724ccb94878fe01a4f3d067520ff6ac2e、11395ac763bf2e5175fbd40ed42e7e095a668968876607846ce6e3ce660f32c8。
run_model_copy 只有新根与所列最终库存/输出代码修订，原 owner、context、Native、模型、五门隔离范围和资源上限不变。

本限定补审未发现新增确定问题；它不替代 Root 对最终 SOURCE_BINDINGS/manifest/publication 的完整核对，也不证明任何实际事务成功。
原 r2 独审的 API、owner、输出证据与预算边界说明继续适用于未改部分。
