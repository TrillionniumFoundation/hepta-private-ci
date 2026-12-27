# 四模态开发输入：固定 ordinal 2/3 元数据绑定

本包完成两行既有输入的来源与准备计划。它不构成新的科学运行，也不代表 ROG 上已存在新 staging 文件。本次只读取固定、已保存的 JSON 元数据和三个原接口源码；没有打开观察载荷、embedding、NPZ、私有 descriptor 正文或任何 target。

## 固定映射

| 新实验局部行 | 历史 ordinal | episode | group | 原公开 split | F32 全局索引 |
|---|---:|---|---|---|---|
| 0 | 2 | P18_08 | participant:P18 | validation | 8, 9, 10, 11 |
| 1 | 3 | P31_06 | participant:P31 | train | 12, 13, 14, 15 |

`validation` 是原数据发布方的 split，不是本次未曝光 holdout。全部 16 个 Range contexts 已参加 GenV3 生成和评分。这里使用已曝光开发数据，保留 ordinal 0/1 的负结果，不删除负样本、不重新排列源清单，也不将 P17/P37 的未来保留等同于“历史标签文件从未打开”。完整暴露史仍有明确未知范围。

## 文件入口

- `metadata/INPUT_SOURCE_BINDING.proposed.json`：完整两行原始元数据、公开源路径、拟定目的路径、视频 normal/归档身份、encoder 成功恢复与原失败前缀、base23 和 kernel2 绑定。
- `metadata/PUBLIC_TRANSFER_PLAN.proposed.json`：严格 16 个公开文件，8 observed + 8 F32，合计 **144,846 B**。目的根是明确提案，当前没有写入或探测。只在后续明确执行授权下，经正常工具 create-only 传输、源/目的整文件字节核验并保留操作原件；不能替换失败文件或重新挑行。
- `metadata/PRIVATE_SOURCE_BINDING.metadata.json`：两个已提交 descriptor 和八个 target 的**元数据**来源。它不包含 descriptor 正文和 target 值；不授权传输或读取。私有目的路径留空，避免把未实施 staging 冒充实际文件。
- `metadata/EXPOSURE_BINDING.json`：开发范围、参与者保留、旧 annotation CSV 暴露及未知范围。
- `metadata/RETENTION_INTERFACE.json`：与两位作者分工一致的 admission 字段和顺序；尚未冻结的 retention 精确字段名没有被猜造。
- `metadata/SOURCE_PINS.json` 与 `metadata/originals/`：11 个原件全文及精确字节身份。
- `source/build_input_metadata.py`：仅用标准库重建上述绑定和 78 项检查的程序。只可打开其中固定的元数据/源码白名单，不提供 payload/target/model/network 入口。

## 完整来源链

两行视频分别由原正常作业 `1a2b3c784e6-d253-330b9` 与 `1a2b3d00736-d253-3322f` 完成。原 producer 提交为 `2b317f35dcaf48b5c85749ab0bda37f0338d1ac7`，MF 为 `c36ab08aa3a11c1f9751ec9f7b220ea3060e5c8ff040fd5bc2cf88257c4b9d22`；各完整归档和根已接受事实来自已保存元数据，本次没有重做远端验证。

公开 observation 与 embedding 由成功恢复 encoder `1a2b4e3cb43-d253-36c8a` 统一出具，源码提交 `201f25288362cef2a6ec49e26c77b6c68ea84289`、MF `b4891e5ab4fb5e17437c80b4da0097908f69a894b4511614999b72b08fcbd3f1`。特别地，本次八份 F32 的原始完整返回来自先前失败 encoder `1a2b43f0eed-d253-34812` 的 `encoder_f32_return_008` 至 `015`，随后被独立成功恢复验收。不能把原失败作业改写为成功，也不能把这些字计成八次新模型调用。

base 是已接受的 **23 块、829,287 个 F64 词**，identity `f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66`，`OWNER_shared_all_paths.npz` 为 6,640,040 B / `820e2228152e19ac8a56165f60d712255cc2f1a2472b0babcfe3553201aed5bd`。不是旧 d891 的 17 块导出。kernel 的原 63 成员 NPZ 为 6,668,430 B / `baa9d39123bdfe3616d48a790cefd90408bba1343005a648997f5ec976c68fff`；实际加载只准解码 `kernel_weight`、`kernel_bias`，其余 61 成员不作本实验输入。

## 身份与准入边界

本包固定 `cohort_identity` 为：

`a07b3ea3581e26e0503e442ccf60e1eee4585a9727e1949e12402107c006894a`

它是固定两行元数据身份：带域前缀的 canonical JSON SHA256，完整 basis 同时保存在 proposed binding。它**不是** `ObservedPacket.identity`。原 `natural400_media._seal` 包含实际 raw、decoded values 与 missing 索引，因此不能只靠文件 SHA 推造 packet identity。后续原 `admit_packet` 加载并验收 8 个观察原件后，按局部顺序填写 `tuple(packet.identity ...)`；原 F32 pair 只按既有 loader 将保存 unit 半部提升为 F64，不归一化、不重编码。

新 admission 必须分别携带：`cohort_identity`、`observation_identities`（tuple2）、`base_identity`、`actuator_identity`、`actuator_source_manifest_sha256`；full phase 再有 `kernel_identity`、`critic_identity`。actuator/critic 实际 identity 和新 source MF 尚未产生；原 binding 的空值与 proposal schema 不能当已通过的 admission。

新局部行与历史 ordinal 必须分开索引。不能把旧 `tb2_inputs` 的 `for i in ORDINALS` 加 `EPISODES[i]` 原样改成 `(2,3)`；新 tuple 只有两个元素。使用 `for local, ordinal in enumerate((2,3))`，manifest 取 ordinal，局部数组及 EPISODES 取 local。

## 第一次 target 释放与 Direct

本包只约束输入身份，不重写 `ndu_theory` 的训练/总 runner 或 `runtime_hia` 的 typed/recording/artifacts 模块。第一次科学 `load_once` 必须等完整 initial cohort 的 **48 bundles / 192 payload** 经真实 typed 封口、所有 payload 原字读回和 ACK 后发生。descriptor 路径/commitment 元数据可提前检查；正文和值不能越过该门。

两候选复用同一不可变 target cache，要明确记录一次首次加载和之后复用，不能称为未见 holdout。各候选的生成结果仍须在其 hard score 前完整封存；独立 Direct 的 **32 bundles / 128 payload**、参数容量和优化预算由新冻结训练合同单独约束。当前元数据不会把 Direct 的训练结果或最优性当作已发生。

跨 host 的 target staging 若随后需要，属于另行明示的 operator 读取；必须保留真实 descriptor/payload 读取次数、原输入身份与操作账本，不能把科学门的 `load_once` 计数说成整个项目首次读取。当前本包没有私有 staging 请求。

## 实际准备状态

本地标准库 metadata projection 已执行一次，**78 checks PASS**，11 份原件身份匹配。新增投影程序及三个原参考源码另做 AST/compile 检查；原参考源码未 import，数值模型/encoder/native/codec/训练调用均为 0，normal START 为 0，Git 写为 0。

共享盘曾报告可用 0 B；根清理已发布且保有同字 canonical 的重复 staging 后恢复空间。本包随后创建于指定工作目录；先前 `/dev/shm/repo_audit_modal4_development_inputs_v1` 只有空目录，未产生另一份候选。不存在被丢弃的新数据或运行前缀。

下一步是 root 复核此固定映射后安排 16 个小公开原件的正常传输与目的字节核验，并由总 runner 的真实 admission 绑定运行期 owner/actuator/critic/packet 身份。原观察、embedding 与全部旧 source 均保持原字。
