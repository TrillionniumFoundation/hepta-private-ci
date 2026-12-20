# V2 保存 actor 记录：独立静态审阅

审阅分工：`theory_extension`。审阅方式为源码读取、索引和公式手工推导；未 import 检查器，未重放 allocator，未执行 144 节点审计、模型 forward、训练或 scorer。此次读取了五件待冻文件，以及恢复 ZIP 中 `tree.py`、`codec.py`、`legacy_model.py`、`worker_helpers.py` 的相关源码。读取压缩包内源码不等于运行新的记录审计。

## 结论

修补后没有发现阻碍按现协议冻结并执行的剩余问题。结论是静态执行准入；实际 16 树/144 节点是否全部通过，仍以冻结后的完整输出为准。没有把 V1 人工枚举结果当成本轮真实节点数据，也没有重新评价 checkpoint 的生成质量。

源码冻结绑定采用已声明的外部步骤：ROOT 在运行前逐件核对执行字节与冻结 Git 对象。程序诚实记录 `frozen_commit_locally_verified=false`，仅声明 SHA 本身不构成来源证据。若换宿主，仍须保留该独立字节核同记录。

## 身份、来源与真实记录边界

`archive_inputs.py` 先约束包大小、XZ/ZIP 摘要和 Git blob，再检查完整原 manifest 的成员集合及逐项字节。它保留失败前缀的 `complete=false`，要求恢复包内原失败 manifest 原字相等，没有把原失败作业改成成功。ZIP 成员只读进内存；路径、重复成员、成员大小和总目录数量均有检查。

模型身份链要求原 proposed 与恢复 retained 的完整 F32 checkpoint 字节相同，绑定 677ddee8… 摘要；decision、functional_models、canonical functional identity 与源码摘要相互核对，且路由明确为持久初态文本版本。这里验证保存证据的内部来源关系，不重新执行 checkpoint 来证明每个概率词；导出中 `model_forward_replayed=false` 保留了这一边界。

初稿已验证完整包外层 schema 和 decoder route。按本次建议，最终版增加 `source_record_schema=neural-media-actual-tree-text-initial-memory-v1`、`payloads_fully_saved=true` 及 `payload_storage.schema=concatenated-codec-bytes.v1`。实际 `worker_helpers.py` 正是先保存原 record schema 再包成 complete-tree envelope，因此不会把通用外层名称当作持久文本来源的充分证据。

## 独立分配器与索引核对

原 `integer_policy` 把五个有限正 F32 概率词转精确 Fraction，对合法菜单归一化，然后对剩余 11 份做最大余数分配、索引破平局。本检查器的独立参考枚举奖励子集、最大化余数和并按子集字典序破平局，与原排序选择同义；它没有调用原分配器来生成自身预期 count。比较对象包含完整 count 与规范有理概率表，且保存 count 明确拒绝 bool 等非 int 类型。

F32 比率 `<21` 是对原词直接检查，不由理想 tanh/softmax 误差假设推出。原 policy 源码的 16+2+4 输入和两项 budget 特征与节点导出的 actor 输入一致；相同完整 actor 输入必须同输出的检查合理。它只是必要一致性条件，未宣称解决共享 115 参数的全局可实现性。

原 `build_tree_text_memory` 的顺序为：4 个初始 payload；对动作 0..3、创新 −/+ 顺序，每个分支保存 1 个首次 payload 和 8 个末次 payload。因此分支 b 的首次 ID 为 `4+9b`，末次为 `4+9b+1+2a+t`；9 个节点顺序为根加 8 个分支。检查器的叶路径、payload IDs 与节点映射符合此顺序。

首次 emission 使用根 h，随后 advance 得 h1 再调用后继 policy；末次 emission 使用 h1。检查器因此把初始及每块首个 payload 对齐根状态，块内其余 payload 对齐 `nodes[1+b]`。文本 head 始终使用初始 c，其他 head 使用相应公开 h；根 c=h0 的原字检查也存在。

根 STOP、首次后 STOP、二次 refinement 的实际概率依次是 `k4/16`、`ka*ell4/512`、`ka*ellb/1024`，故以 1024 为分母的 count 为 `64k4`、`2ka*ell4`、`ka*ellb`。73 叶逐项核对、总质量核对及正 count 均与这个直接概率推导一致。

持久文本的三类为初始 σ=0、σ=−1、σ=+1；首次文本两分支的实际 payload ID 为 4 和 13，因此 `(0,4,13)` 参考正确。二次非文本保留此前文本，二次文本以其自身创新重置到相应 ± 类。检查器同时比对实际媒体摘要、head 摘要和保存质量，未只凭人工 support 标签合并。

## 支持、费用与质量核对

重建每个 payload 发生的保留质量时不按相同媒体摘要去重；这与每个发生的路径概率定义一致。按 V1 的 count≤10，初始/首次/末次发生的必要整数下界为 184/12/1；三个合并文本支持为 184/33/33。检查器的独立叶累计与闭式 A0/A± 相互核对。

`codec.joint_quality` 的真实定义是四质量之和除 8 加最小质量除 2；fee 在深度 0、1、2 为 10/64、15/64、19/64。检查器复算保存有理质量下的 joint、FAIL=-1、净 reward，并用 Fraction 的最近偶数舍入核对 Q32，与原 `codec.q32` 一致。

继续概率至少 3/8，两次继续概率至少 9/64，故期望 fee≥199/1024。保存质量在 [0,1] 给未量化 Ereward≤825/1024，η=1 的未量化 CE 再由 Jensen 得同一上界。程序标记 CE 未重算，没有把该数称为一般 NDU 的统一上界，也没有把未量化上界直接充作 Q32 严格门。

初稿协议“不执行源码”与 AST 重放纯 allocator 的描述冲突，已修正为不执行原 worker/model 模块及媒体代码，明确仅执行已固定的纯分配器函数。输出目录独占新建、失败输出保留前缀且 `status=FAIL`，符合不覆盖旧结果的要求。

## 本审阅绑定

| 文件 | SHA256 |
|---|---|
| archive_inputs.py | e3d3c131908d24e0cd6543d79fbdc4222b7d7951a151604b040216b02eaa645e |
| audit_records.py | c6fcae0f4fd79ced68d9bd5df1ea5bea329ec900c84b0afbdc7806e9a43df071 |
| CONTRACT.json | 4d02035e259a190e3e9e74bf2ecccc1c1f0c0141320b36f2ce913a07d54e4d7c |
| PROTOCOL_ZH.md | 30af56d5506ec921683985805637abdbbfd8cd1c215f0244ba2e4e775ec8af74 |
| SOURCE_REVIEW_ZH.md | 1a2d96d54357ce6b044cb48e53474f56f1ff23efddc0f997b07fde01d37e91aa |

本审阅未逐一重新核对 `SOURCE_REVIEW_ZH.md` 引用的所有历史训练结果；其现有训练工作不得因此算作本轮新增执行。固定训练/开发记录也不是新的独立最终测试。后继真实 actor 参数搜索与模型验收需另冻协议，本次准入不授权改变现有质量门。
