# Q1 完整树媒体接收与后续重评分接口
1. 原始接收是独立只读数据工序。先收正常科学终态与完整 parent stdout/stderr/parent_receipt.json/ARTIFACT_MANIFEST.json；相对路径、文件数和每件 bytes/SHA 逐一核对，不执行任何归档源码。
2. 成功上限120路径：calculation下115件，外层3个child日志/phase原件及2个parent原件。媒体32包共2432份，其中每模态608份；旧920产物仍按其真实保全范围单独解释。
3. 完整原件按原96MiB总界、4MiB单件核，媒体bundle自身上限2490368 B；不得用16MiB总展开/响应假设。完整接收可分页；任何遗漏或身份变化保持partial，不把平台成功替代原件验收。
4. 本候选没有创建归档脚本或冻结ZIP压缩上限；后续包/压缩/下载的时间、内存、压缩文件上界及receiver展开上界须按实际完整数据另审。科学I/O已计入原600s。
5. 每个 tree_XX.json schema应为 neural-media-complete-tree-payload-v1，source_record_schema仍绑定原tree函数；记录payloads_fully_saved=true及payload_storage.schema=concatenated-codec-bytes.v1。
6. payload_storage.bundle的name/bytes/SHA必须与同目录 tree_XX.payloads.bin 和完整manifest全等；offsets必须恰76个整数，count=76、deduplicated=false。
7. 对i从0到75，offset[i]必须等于此前全部payload.bytes之和；每个bytes为0..32768的真整数，不接受bool。逐段body[offset:offset+bytes]的完整SHA应等于原payload.sha256，最后cursor恰包长，无间隙、重叠、尾字。
8. 四模态每树各19项；payloads中的mode/bytes/SHA/head摘要/feedback/quality和73leaf的四payload_ids/完整count法则均保留。接收器可做结构与原字检查，但不能把检查flags当成重新解码/评分已经完成。
9. 独立媒体解码需显式另行授权并固定源码 neural_media_codecs.py Git1e6ede5207f0a41ab642e5d551460e025e1b5f97 / SHA628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36；不得隐式换系统decoder、重新emit或重新运行神经head。
10. 重评分输入是上述原字片段、原mode、对应实际video_id和target_sha256绑定的原目标字节。必须先按bank完整manifest核每个target原件，再调用 codec.decode(mode, raw)；原始媒体不从hash或quality逆推。
11. 有界后续对照可调用同源 codec.output_complete、feedback、quality；比较原decoded_valid、decode_status、structural_complete、16个F64 feedback原字和精确quality有理数。float舍入语义/运行版本必须另行固定，未执行时不能称已重算同值。
12. 每leaf按四个payload_ids取对应quality，原joint_quality=mean/2+min/2，原fee按depth；完整叶reward=quality-fee，失败叶固定-1，再以原Q32舍入规则核reward_q32_raw。完整counts包括零概率、STOP及failure，不能筛去使结果变好。
13. 若再核严格CE，需要同源 e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40、η=1与原8192 count输入；这是额外有界科学数值计算，不属于本次pure-data接收或parent检查。
14. 全部原字使当前32树媒体可在明确固定decoder/targets环境下独立重评分；未保存的原始head/logits、repair探针、完整gradient/surrogate状态仍不能只凭摘要独立重算。
15. 若canonical树未完成或中途异常，只保实际已落盘bundle/record与错误。不能把预期32/2432写成已发生，也不补缺失媒体、未知计时或费用。
