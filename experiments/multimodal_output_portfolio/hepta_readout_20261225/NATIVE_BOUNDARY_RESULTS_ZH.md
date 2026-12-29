# HCSNO002 全八边界原生输出资格结果

本轮实现和有限资格均已完成：独立版本的 Rust 输出模型读取真实 HCSN/QVI 的八个当前边界，在指定的 0、16、32、64 tick 处输出十类 categorical token law 和 8×8 灰度图像。343 项原生测试全部通过；两个保留的训练产物映射模型共 32 个请求与冻结 Python 参考逐项比较通过。结论限于本协议、这两个模型及这些合成观察输入；不据此声称新的训练效果、泛化提升或全局最优控制。

## 冻结源与被测实现

源码冻结提交为 `686f95ea5ba6ffb2562bab54e5bec1d13af1c0c2`。完整合同见 [NATIVE_BOUNDARY_OUTPUT_ZH.md](NATIVE_BOUNDARY_OUTPUT_ZH.md)，预定比较范围和容差见 [NATIVE_BOUNDARY_PROTOCOL.json](NATIVE_BOUNDARY_PROTOCOL.json)。[SOURCE_FREEZE_V1.json](results/native_boundary_output/SOURCE_FREEZE_V1.json) 绑定五个 Rust 文件及四个研究源/协议文件；冻结发生在原生门禁之前。

`HCSNO002` 使用独立 magic、版本、类型和全八边界 profile；没有把旧 `HCSNO001` 的上层累计/末值八维接口重新解释。80 字节头包含 mapped checkpoint 与原 direct checkpoint 两个摘要，后接原样保留的 891 个 F64LE 参数字，总长 7208 字节。读入时检查长度、版本、有限参数盒、来源摘要和 observed-only 图像合同。摘要是明确的来源关联字段，不单独构成训练来源真实性证明。

初始化沿用原生 ResetDeposit，再实际执行所选前缀的 `Model::step`。在退出处只做一次融合的 42 维头投影：十类 token law 与 32 个缺失像素。32 个可见像素复制输入，完整图像按 round-to-even 量化到 64 个 u8；采样 token 使用外部给定的均匀随机数，而不是改成分类 argmax。抽象费用为 encoder 1 + ticks + 两项输出，即 `3 + depth`。本 profile 没有 actor 费用，也没有动态控制器。旧 `HCSNC001` 仍只接受旧输出类型；本轮没有开放生产权限，authority 仍为 `DENY_ALL`。

## 模型和观察输入的实际来源

两个被测模型是此前已经训练的 direct 模型，经已保留的确定性映射转入 all-eight-boundary 初态/输出接口。映射保留真实 QVI body，并将 direct 隐层映射到初始边界；本轮没有重新训练这些权重。零深度的实数函数包含关系及参数映射另见 [RESULTS_ZH.md](RESULTS_ZH.md)。正深度继续执行真实 QVI，不宣称与原 direct 模型输出相同。

| seed | mapped NPZ SHA-256 | 原 direct NPZ SHA-256 |
|---|---|---|
| 17 | `bf5636ef2b85ee3509c8dfa8956a94005d4a425cd0a5335a843160466efc01cc` | `f5a4fc938ee783f855c6e7160eb7489a307a6fe5066ab8c3c131a5a02baafd64` |
| 71 | `a02b79681014b75ea7fdbe8a7a52a150a02c994f7e5eb13ab0ce6e1bccef4ce7` | `b2f5db2f804fa6c26d901cefc586b88acfe9eecfae93c7e9946a14c1e38c03f6` |

每个模型使用四个预先固定的合成 observed-only 图像，在四个深度分别执行，共 2×4×4=32 个原生请求。资格不读取训练、validation 或 confirmation 数据行，也不读取目标标签。F64LE 模型及请求直接保存原参数/输入字，避免 JSON 参数传输重新舍入。原生结果仍以 JSON 输出，数学比较使用预定容差。

两个导出回执分别保存在 [seed17/EXPORT_MANIFEST.json](results/native_boundary_output/seed17/EXPORT_MANIFEST.json) 和 [seed71/EXPORT_MANIFEST.json](results/native_boundary_output/seed71/EXPORT_MANIFEST.json)。HCSNO002 模型文件摘要分别为 `38f1e39bc274e1bf7626fb94fc3bba530e48ee4b77cb5343cbd719762207e06b` 与 `93b27306f247a71d07e6e8266a6bb782bdb8d925c90c9265150c109f6350d1e9`。

## 原生门禁与跨语言结果

实际原生工具链为 Rust 1.96.0、nextest 0.9.154、just 1.58.0。执行记录见 [GATES.json](results/native_boundary_output/GATES.json) 和 [NATIVE_PUBLIC_RECEIPT.json](results/native_boundary_output/NATIVE_PUBLIC_RECEIPT.json)。

| 项目 | 实际结果 |
|---|---|
| `just test --locked -p codex-hepta-neuron` | 343 passed，0 failed，0 skipped；新增 4 项测试 |
| 原生测试计时 | nextest 6.737 s；门禁外层 12.9155298 s |
| example build | exit 0；0.3309700 s |
| 32 个原生请求 | 全部 exit 0，stderr 均为空 |
| scoped `just fix` | exit 0；9.0290018 s；源字节无变化 |
| scoped `just fmt` | exit 0；3.7642618 s；仅格式差异 |
| fix/fmt 后再次测试或推理 | 未执行；保留被测和最终格式化两套身份 |

四项新增测试覆盖严格版本/来源/参数字编解码、零深度全八特征、正深度真实物理前缀与读出、输入拒绝及量化采样合同。原生可执行文件 SHA-256 为 `8fa3d20af853912e0c135f9c2a26abb29c84369b1fa989448acb1627c900c91d`；公开原件包记录该身份，未包含编译后的二进制。

冻结独立比较器同时检查参数字、输入字、初态/完整退出状态、event、读出、logits、概率、图像、质量误差、身份和实际执行计数。数值阈值始终为 `abs(error)/(1+abs(reference)) <= 2e-11`。参数/输入字、u8、采样 token、摘要与计数使用精确比较。首次比较即通过，没有因结果放宽容差。

| 模型 | 请求数 | 数值标量数 | 最大绝对误差 | 最大缩放误差 |
|---|---:|---:|---:|---:|
| seed 17 | 16 | 9,104 | 4.440892098500626e-15 | 2.6449024694416273e-15 |
| seed 71 | 16 | 9,104 | 5.329070518200751e-15 | 3.4264541061250627e-15 |
| 合计/最大值 | 32 | 18,208 | 5.329070518200751e-15 | 3.4264541061250627e-15 |

2,048 个输出 u8 和 32 个采样 token 全部精确一致。八个零深度请求还通过原 direct 模型的独立 forward 对照。各请求实际 tick 分别为 0、16、32、64，费用为 3、19、35、67。完整逐请求记录见 [seed17/INDEPENDENT_BOUNDARY_PARITY_V1.json](results/native_boundary_output/seed17/INDEPENDENT_BOUNDARY_PARITY_V1.json) 和 [seed71/INDEPENDENT_BOUNDARY_PARITY_V1.json](results/native_boundary_output/seed71/INDEPENDENT_BOUNDARY_PARITY_V1.json)。

## 最终源、原件与描述勘误

五个被测 Rust 文件与预先冻结 SHA 完全相同。最终五文件与运行方返回的 [FINAL_SOURCE_MANIFEST.json](results/native_boundary_output/FINAL_SOURCE_MANIFEST.json) 逐字节核对一致；[TESTED_TO_FINAL.diff](results/native_boundary_output/TESTED_TO_FINAL.diff) 只有空白、尾逗号、表达式闭包的等价花括号和模块/导出顺序变化。独立 token 审阅未见标识符、运算符、字面量或注释内容变化。运行方记录此前 151 个 crate/依赖锁文件身份不变，旧 control 工作树未修改。本次独立复核验证了五个新增/改动文件的实际返回字节，不把运行方的其余文件保全记录扩大成新的全仓复测。

首次打包的两份 metadata 将 probe checkpoint 误写为未训练合成权重。独立来源审查发现：四项 Rust 单元测试使用构造 fixture，但 32 个 probe 实际使用上表两个保留的训练产物映射模型。该描述错误通过 [SCOPE_ERRATUM_V1.json](results/native_boundary_output/SCOPE_ERRATUM_V1.json) 更正；旧错误回执、旧 ZIP 和旧 Library 版本全部保留。更正包保留所有原源码、模型、请求和原生输出，新增导出/独立比较回执；没有重跑、改模型或改容差。

| 原件版本 | 字节数 | SHA-256 |
|---|---:|---|
| `native_boundary_execution_20261225.zip`，含旧错误描述 | 277,767 | `18dd7dd789b9e7a7be8eea837c9d48b7c8119091e462e63fb7c2bb9d2185a2b9` |
| `native_boundary_execution_20261225_reviewed.zip`，含保留旧件与显式勘误 | 291,058 | `bee107891e19abde3ac8997e910ae52bd997b174cbaedfce7ed69f4349f307ef` |

更正包的 107 个 payload 文件及 manifest，共 108 个 ZIP entries，已逐项核对长度、SHA 和解包字节。32 个输出同时与执行回执、共享原件、独立比较回执核对一致。相对旧包，仅主说明和主回执更新；旧主回执另行保留，原 `PROBE_EXECUTIONS.json` 不改。完整审核见 [INDEPENDENT_FINAL_REVIEW.json](results/native_boundary_output/INDEPENDENT_FINAL_REVIEW.json)。

两个 Library 对象的文件名、ID、版本 0 和大小另经实时 metadata 查询核对；该查询不重新下载文件内容。原始保存回执见 [LIBRARY_ORIGINAL_RECEIPT.json](results/native_boundary_output/LIBRARY_ORIGINAL_RECEIPT.json)，更正包回执见 [LIBRARY_REVIEWED_RECEIPT.json](results/native_boundary_output/LIBRARY_REVIEWED_RECEIPT.json)。更正包 Library ID 为 `libfile_fde3_f-750f4b95fbc0819198b36be52d8c2889_8da960a3c0b48191a74898256d846263`。

## 已闭合范围和仍保留的界限

这里闭合了全八当前边界 profile 的严格序列化、合法初态、实际静态前缀、paired 输出和训练产物到原生 forward 的有限资格。它提供后续研究可调用的原生实现，同时保留旧 profile 的明确语义边界。

本轮没有检查该新输出 profile 的原生反向传播，没有将旧 moment controller 绑定到新类型，也没有做新数据上的效用排序或推断。零深度实数函数包含关系不自动推出浮点全域精确相等，32 个请求的一致也不是所有参数/舍入边界的证明。自然语言、音频、视频、多模态大模型训练以及一般 NDU/Merton 控制问题的证据仍须由各自实现与实验给出；本报告不将这些目标记为已完成。
