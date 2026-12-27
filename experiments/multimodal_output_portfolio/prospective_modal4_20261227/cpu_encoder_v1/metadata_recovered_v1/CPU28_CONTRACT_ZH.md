# CPU-28 独立后备：源码与实际元数据交接

冻结源码 MF 为 `9279fbd4994e70a142cbbf3f79d42a672355d1223e0d7f396717ec707cae4825`，30 成员、22 Python。实际源码准备 normal `1a2b7ab4f1d-d253-3dea6` 退出 0、完整 314/0 字节日志，完成 create-only 物化、全字节回读及 22 AST，0 候选导入。34 成员静态 ZIP 已完整 SHA/CRC/EOF 核验。

唯一零模型环境 normal `1a2b7ae7508-d253-3df0a` 退出 0，完整 124/0 字节日志，PROCESS 无错误或 finalization_errors；实际 8.479529035 秒、RSS 24,908 KiB。完整核了 15 资产（1,525,810,627 B）、39 包、解释器本体及 11 份 Transformers 全文。模型加载、forward、目标/媒体读取、下载、CUDA 初始化全部为 0。范围不包含所有传递动态库的全字身份。

原 10 份源及旧运行时锁保持；新增 `models/gemma4/image_processing_gemma4.py` 10,845 B / `5d280d5448b1c219183a27e95b6aa7178b350275772d07881c91c65f13fa815e`。将来模型实际加载后还会核 image processor 真实类。固定 model revision 为 `f9972ac22e696a105c482202646979e33e4b5a1e`，模型文件 1,488,915,288 B / `197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79`。

## 尚未执行的科学定义

沿用原成功 CPU processor/model/mean-pool/归一化表达式，F32、CPU、eager、无训练/autocast。12 依赖原字不变；`Encoder.one` 只改 64→28 顺序上限和文字，构造及 close AST 不变。固定七行按 Text/Image/Audio/Video 顺序共 28 fresh forwards、28 processor、28 pooling；84 calls、203 captures、86 events、289 frames，真实塔计数 14/7/28。每输出为 raw768+unit768 F32 little-endian 6144 B。完整 typed 及原 pooling 字节读回后才允许消费。

上限为 work1200/childwait1320/normal1470 秒，1 CPU、8 GiB、nice15；CPU soft/hard1200/1230，原字 journal2 GiB、单档3 GiB、初始空盘8 GiB。只允许原唯一 key，无自动重试。历史 CPU 成功支持选择此后备，不保证新28在这些上限内成功。

returned/recorded/durable 分开，逐输入 pair flush。关闭 writer/hook 并清除模型引用后完整读回，不承诺 OS 立即回收页面。PROCESS 明确只到归档前；最终 receipt 必须另外合取归档成功及空 finalization_errors，不能提前 passed 遮盖收尾失败。

## 实际锁和 N7

实际 CPU 锁 454845 B / `93db30c583ed5b22ea5394308315c2fa9f77d6997e4c65b4ac6992c8bcd6d538` 已在 desktop 独立根 create-only 保存并完整读回。schema 为 `ndu.modal4.cpu-encoder-lock.v1`，固定 B checkpoint `a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9`。preparation_plan_identity 永久 null；计划单向绑定锁 SHA 后才选窗口。环境锁成功不是28次编码成功。

`N7_CPU_PORT.json` 给出完整30源闭包。新 `admit_encoder.admit_encoder(binding,output_root)` 只读实际 normal、两完整 ZIP、前后源/输入、203 typed 和所有28 F32；返回新 CPU schema，不使用 T4/cloud job。原 `GPU_INPUT_MANIFEST.json` 名称仅继承公开观察 ABI。跨主机保留 lock 原字及九份环境/normal 原件，只在验证副本替换 path，单独记录 relocation；证明必须完全一致。N7 仍需独立 producer/plan/observed SHA 与自身目标释放门。

工作区恢复后源码仍逐字相同；旧本地 outside-manifest 文档丢失，本 `metadata_recovered_v1` 是新说明版本，非伪称恢复原字。本地只读 assemble V1 因猜错 ZIP 内 packet 路径失败，失败保留；V2 采用实际 `preparation_v1/SOURCE_PACKET.original.json` 完整核验通过。没有重跑正常作业或科学。旧云 UNKNOWN、所有已发源码/失败均保持。
