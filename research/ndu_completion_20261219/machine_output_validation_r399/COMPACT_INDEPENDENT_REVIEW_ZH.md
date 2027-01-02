# 双 checkpoint 机器输出验证：独立源码与保存数据审查

## 结论和范围

全文审读 checkpoint、compact bindings、common、common 旧稿/差分，以及原 Meter/models；另读新 replay/inference 的完整 compact 差分。当前三件新模块及接合未发现新增确定成功路径阻断。common 的消息截断和事件前缀问题已在新源码层修正。没有导入候选、反序列化 Tensor、调用模型或优化器。

辅助标准库保存数据接合执行一次：chunk 044354，退出 0，0.560 秒，647 项检查；仅文件字节、SHA、JSON、来源投影和文本差分，没有执行 BUILD_AUTHORITY 或 machine 模块。STATIC_SAVED_JOIN.json 为 6,998 B / ca8f9c637a073e565d0e74679f8990b4a70cf0fbecebb178be2a37e9c349983c。

物理 owner、精确请求及正常 32 个 B8 前向不在本接受范围。replay/inference/exact 原完整语义由 Root 分工审读，不把根的审读记成我全文读过。

## 来源

原 FUNCTIONAL_SOURCE_CHECKPOINT：126,039 B / 5d4c57192a2159ae006eadb4d796d69ab5f3f727b90f8e4f3c86adb76a361ac2。compact 19 件 Git 6eed98b434cf91f6328faf868c0ccef063bff982：213,665 B / 64ef184b990803f3f55db5da563a3a2395e3eab15751a278b3159ff7bd316c7c。全部成员针脚相等。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| machine_checkpoint.py | 13866 | f961e906f4001370c8a88e53e9973ae962ca10d45e11978919f5e0052ab2752e |
| compact machine_mix_bindings.py | 17816 | ff74aae5053b80d4ba4de5704192f2d678f52dba8c00a650005518b396248abc |
| repaired machine_mix_common.py | 10717 | bfdbef6728f8dcf9e69eb3a22a29a2a6141d12cae8609ef75f8b85c4a93f2882 |
| original training_meter.py | 8286 | edaae1871fd692e7b7a21b5937aefefd780271e4bb21a84040ee9f64f1e09557 |
| original training_models.py | 8586 | 815c5c6cbb34422069b2c81c035b26d57b80ba40ae96cebd6a987dac181b85a8 |

四份差分由完整 before/after 重建后逐字相等，before 与原稿相等。checkpoint、exact 及三个当前共享依赖 words/codec/io 未改。旧 saved_reconstruction_binding 在历史包保留；新 runtime 用原实际逻辑身份替代六份旧 PT 的重新反序列化，不再依赖旧 binding。

## 48 个权重

读取器限定现代 Torch ZIP、完整 EOCD、54 记录、48 存储；核名称、重复、局部/中央目录一致、存储格式、尺寸、完整读取/CRC、非重叠区间；pickle 限协议、opcode、三种 GLOBAL，随后 weights_only=True、CPU map、mmap=False。此范围不是任意未知 pickle 的安全证明；必须继续绑定原两个整件 SHA。

原 Predictor.checkpoint 确实用普通字典推导复制 model/head，符合新 plain dict 合同。每模态 model 22 件、head 2 件，共 48；逐件 shape/dtype/device/SHA 与原注册表相等，检查有限 CPU float64。恢复 strict=True、assign=False 后再核全注册表、空 buffer、原四个 inactive 参数及无累计梯度。失败保留已进入的复制效果、首错和部分恢复后观察。

固定 checkpoint 全状态接合不等于新前向通过。新前向还必须与原完整逻辑词身份相等。

## 六输入的完整来源

原 21 项整件全部独立读取并核原 pin；6 个 runtime 文件再次核整件 pin、普通单链接及读前后九字段。runtime 合计 8,156,017 B，距原 8 MiB 门还剩 232,591 B；未提高门。AUTHORITY 为 386,315 B / 603d864312ef2e0c9600b6dfbc0fc50016f3ec5e8f58f710e0b9d6cfb8f55539。

两 checkpoint 与三个原始数据文件逐字未变；九个 JSON 以完整原 UTF8 嵌入，逐字回接原件，不是重新拼造缺失回执。authority 的 test_result、两模态 join、六个原 codec 的 load/complete、所有逻辑 Tensor 身份，逐项与原 V3 1,773,050 B / 4cc9aaba… RESULT 相等；原独立 saved join 269,391 B / 6c0496a5… 也整件相等。这次只读取 PT 的文件字节作 SHA，没有反序列化。

此压缩把“重新加载六份旧预测 PT”替换为“使用已实际完整验证的六份逻辑身份”，没有把未运行结果当实际。新运行仍要真实加载初末两个完整 checkpoint，真实恢复模型、真实重建 source/target/mask/length，再与原 codec/evaluation 身份相等。

绑定严格保持原单次 context_ndu 更新、原 raw/config 数据、test 行序、两 phase 的相同输入、validation 冻结选择，以及原 F/H 参数。测试向量逐项等于 V3 原 exact 结果，冻结权重来自原 GROUP_SELECTION，不做 test 重新选择。图像与语音 raw 归一化有意保留原 float32 归一化再 double 的执行顺序；随后严格比对原逻辑身份，不能用另一个“更精确”归一化悄悄替代。

六个已验证输入身份只解决来源绑定。完整源 authority 必须按此整件 pin 进入最终 owner，不能接受调用方自行填入同形字段。runtime 自身不重新证明 V3 历史，报告也明确不重构原完整 extraction RESULT。

## caller 差分与失败留证

compact replay 删除对未载入旧 PT 的逐 B8 byte slice 比较，改为所有 64 行拼接后，依次核 reconstruction、continuation、per_example_mse 的完整 shape/dtype/device/SHA。fresh 输出和逐批终值在整体比较前已保留；不声称存在未观察的原 B8 独立 hash。失败分支会记录实际 work_after/work_delta，不会以剩余未完成工作等于零掩盖前缀。

inference 正确解包新增 extraction 返回值，改读 prior actual identities；评分 target/mask/length 来自已经匹配原身份的重建数据，old/new 风险与 MSE 来自已经匹配原身份的真实新前向。该语义不偷换为旧结果回放。源检查只能确认这些门的位置，是否通过仍待单次真实运行。

common 现在给每条新错误保存完整消息字符数、以 UTF8 surrogatepass 编码的字节数/SHA、prefix 与 complete 标志；新 secondary/close 路径也用同一记录。每次成功 os.write 后更新真实 prefix SHA；fsync 或后续写失败时保留已有字节和首错；已失败 sink 再次进入 sink 检查时只记录 secondary，不会二次写入或覆盖首错。末尾 finalize/close 错也保留。旧 saved_tensor_io 原字保持，内部既有前缀字段不能冒称完整消息；外层新错误记录与完整实际文件仍须一并留存。

没有执行故障注入。上述是已审源码的闭合，不是实际失败路径测试成绩。

## 本审判读更正

最初仅搜索六个新模块的直接 emit 调用，遗漏原 Meter 的间接回调，不能据此认定 helper 不可达。全文读原 Meter 后确认 prediction.begin/finish 使用 Artifacts，部分写前缀问题可在本菜单路径发生。

但 prediction.begin 位于 Meter 的 try 之前；begin 本身失败并不必然进入 finally finish。“begin 部分写失败一定导致再次 emit”的更强路径说明不成立，本报告明确保留并更正此过程。原 helper 对后续再次调用覆盖首错仍是确定接口缺陷，修后已消除；没有伪造实际重复调用故障结果。

## 资源与接纳

本次保存数据接合使用 CPU 10/15 秒、AS 256 MiB、wall 20 秒、每输入最多 4 MiB；这些限制只属于辅助 IO/JSON 检查，不替代正常 Torch owner 合同。有限输入数量或 Fraction 本身不构成硬资源保证。

正常接纳仍需原请求/解释器/源/input pins、外层 H 终态、完整双 EOF、全部 owner 结果与真实 artifact 留证。早期加载成功、binary 保存或内层 COMPLETE 不能替代整个调用成功。32 个真实 B8 前向、计量、机器舍入误差、生命周期仍待最终请求与实际确认；没有总体质量或真实账单完整性结论。

另按 Root 委托，对原 frontier job rog:1a2d3d24312-5600-2fff 仅调用一次 status，返回 SSH 255 / Connection closed by 10.77.0.1 port 22 / MCP INVALID_ARGUMENT，未获得作业终态。按失败即停要求，没有继续流/文件读取或重投。独立故障包 fd3034a35330503d95126e8bfacf194939fcd5ba，1,575 B / 498459ade311b8820bdec95d5d6fd918372b660b9219bc9e02cfd8a04ad1ab2e；它不是 machine 候选执行，也不是 frontier 科学失败证明。
