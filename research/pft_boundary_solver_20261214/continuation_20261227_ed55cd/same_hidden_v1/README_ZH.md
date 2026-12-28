# 同一 hidden 的 PFT 原输出头与校正消费

本补丁在已发布研究父提交 `35d3c729b985037bdf7ddd71f49537a34dac9758` 上新增 247 行产品模块，并为 Neuron、Agentd 补齐模块与类型导出。它解决原组合接口仍接收独立 `base_logits` 数组的问题：新的 `PftVocabularySameHiddenV1::forward_hidden` 只接收一个 `&[f32]`，在同次调用内部计算原输出头、特征和参数分片校正。

## 已完成的行为

1. 从独立准入的 head pin 核对 checkpoint、词表及完整 tensor 摘要；原输出头固定为无 bias、raw F32 LE、50304×128。
2. 对指定 head 文件检查常规文件、精确长度、完整字节摘要、有限数值并实际解码。
3. 从同一只读 hidden 切片计算 `base = W h` 和原 `φ(h)`，再走已有真实参数分片加载器和 `base + B φ` 消费路径。
4. 在返回前核对 base producer 和 feature producer 实际输入摘要相同。结果仍为 `DENY_ALL`。

新路由没有独立的 caller-supplied base-logit 参数，输出头和 φ 也不能通过公开构造器替换。head pin 的 checkpoint 关系由已有 owner 独立准入；实际本次资格另外验证了固定 safetensors → `embed_out.weight` → F16 到 F32 转换的完整身份。旧兼容接口继续存在，尚未迁移 canonical Agentd actor 的 caller。

## 本次数值范围

**使用原有 96 行训练/保护 hidden 缓存，没有新增样本、拟合、backbone forward 或验证集访问。** 原固定模型文件 SHA256 为 `116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1`；磁盘 head 是 F16，raw SHA 为 `7c313f5f56093226a46430a2573b12de61fd553fbd9203f9eb9ce0caab83802f`；转换得到 25,755,648 B F32 raw head，SHA 为 `c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6`。

新 head 数值 profile 使用 F32 参数和 hidden，逐项转成 F64，按坐标顺序进行分离乘加。原缓存来源为 PyTorch F32。两种算术结果不要求逐位相同；资格分别比较独立 F64 公式和旧 F32 缓存，并在运行前冻结对应容差。

| 96 行、4,829,184 个 logits 的结果 | 实测 |
|---|---:|
| 原 head 对独立 NumPy F64 公式的最大差 | 0 |
| corrected logits 对独立 F64 原式的最大差 | 8.881784197001252e−16 |
| φ 对独立原式的最大差 | 2.220446049250313e−16 |
| 新 F64 base 对旧 F32 base 的最大差 | 1.6209744160278206e−5 |
| 新 F64 base 对旧 F32 base 的平均绝对差 | 5.664042683293308e−7 |
| 旧 F32 差异除以 γ128·Σ\|w h\|+1e−10 的最大比例 | 0.05312271686783261 |
| 96 行 base / corrected argmax 改变数 | 0 / 0 |

其中 γ128=128·2^−24/(1−128·2^−24)。逐元素误差均落在预设浮点内积界内。这是该固定 CPU 缓存的经验核验，不替代未知 accelerator 数值 profile 的证明，也不等于新的语义质量或泛化结果。

新增 **14 项拒绝检查**全部通过，覆盖不同 checkpoint、词表、head，文件位置/目录、head 过短/过长/非有限、hidden 维度/非有限、零 head pin。沿用的 16 项 shard/correction 检查及 19 项 feature producer 检查也通过。**11 项总体核对**包括这些检查的汇总，不再累计成额外独立样本。

## 构建、执行和成本

真实构建切片含 `hepta-types`、`hepta-learning-artifacts`、`hepta-infer-core`、`hepta-neuron`，以及按原路径编译的三个 Agentd adapter；没有 mock loader。301 个原源码文件的恢复身份全部核对。实际编译只需要其中 Rust/Cargo 文件；258 个实际构建输入逐项冻结，非编译 golden fixtures 未进入构建包。原产品模块除 Neuron lib 的新导出外均逐字未改。

Rust 1.100.0 的首次构建为 21.862900 秒，格式化和再次构建为 8.092847 秒。科学执行使用格式化后 binary SHA `55a782afd94cbba8f83e012ff939d5cd52be34932885ca9a70bdd30a5ba090e6`，源冻结 SHA `68f5f94587792b617059c7fc1e7ee6ac114779d2c1b28d5f00b72a4277a6e143`。执行前再次核对全部源、输入、比较器和 binary 身份。

唯一一次 native 科学执行：子进程启动至退出 1.783291 秒，CPU 1.778579 秒，最大单进程 RSS 139304 KiB；内部 load 0.038191 秒，forward 加输出写入 1.608742 秒。随后唯一独立比较进程为 2.536900 秒，CPU 2.501625 秒，子进程累计记录的最大 RSS 527060 KiB。两者均 exit 0，stderr 为空。外部执行包装窗口 4.379671 秒包含源/输入核对和两次科学进程，不包含编译、输入准备或工具派发延迟。

请求的运行资源为 CPUQuota 200%、MemoryMax 1 GiB。当前包装没有在运行中回读 cgroup 控制文件，因此把它们记录为派发限制；峰值内存来自实际 `getrusage`。没有由这些时间声称训练加速或完整端到端成本优势。

## 接入边界

`PRODUCT.patch` 包含两个新产品模块和两个 lib 的最小导出。`product/` 内的四个文件是可用于 Git tree 的完整文件。Agentd 新模块的实际函数已在切片中编译和调用；完整 Agentd crate/actor 没有在本轮构建或启动。

仍需现有产品 owner 完成：在线 tokenizer/backbone 产生真实 hidden；同次请求、上下文位置、模型 generation 与 CURRENT lease 的绑定；每次消费的撤销/过期检查；独立候选选择；下一 generation 加载和恢复。新 adapter 不新增 registry、权限或第二套训练所有者。

新增 head 需要约 25.76 MB 常驻 F32 参数，加载时另有临时原始字节缓冲；单行 6,438,912 个乘加。本补丁重算原输出头，可能比复用已有在线输出昂贵，必须纳入将来的模型消费和净效用计量。若在线 backend 能原生返回同次 hidden 与 logits 的不可伪造组合类型，可以在其真实 owner 内提供另一种已资格数值 profile。

## 重放

从固定父提交加 `PRODUCT.patch` 取得产品源，使用 `qualification/` 中的实际 qualifier、两个既有拒绝模块、新拒绝模块和固定 Cargo 清单构建。`SOURCE_FREEZE.json` 给出所有实际编译输入的字节身份，`INPUT_FREEZE.json` 给出原观测和参数分片的身份。`compare_same_hidden.py` 是事前冻结的独立比较器。

原始大数组保留在本次执行宿主，公开报告记录其尺寸和 SHA256；未把 77 MB 输出复制成 Git 仓库负担。没有这些精确原数组时，只能复核代码和收据，不能声称完成数值重放。
