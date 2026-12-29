# natural768 peer 的 hash-byte 叙述勘误

本勘误对应独立 peer blob 0f476d18905c2714ba83268b06d58c7993cec99f（3488906 B，SHA256 df7c1d761d1c677e1a8fefe0aeb4b8d5d72683fb828920251397f434a517fad8）。原 peer 和所有原检查不覆盖、不删改。

## 正确数字

成功路径的 model_hash_bytes 静态总数应为 **10007652544 B**，不是 PEER_REPORT_ZH.md 中的 10001029312 B。仍低于 16 GiB=17179869184 B，source-only 接纳、所有固定 F/B/MAC 计数不变。

错误来自中文叙述所用的早期 JavaScript 手算：将 enum 的 _modality_errors[B8,21,4] 按隐藏三模态错误算成 4032 B。监测实际保留四模态，所以应为 8×21×4×8=5376 B，每次 retained-tensor pin 少记 1344 B。

训练 enum 有768次，每次6次 retained pins；评估 enum 有64次，每次5次。总次数4928，差额为
1344×4928=6623232 B，
10001029312+6623232=10007652544 B。

## 已封独立检查原件本来正确

原 peer 内 AUDIT_V3.actual.json（369152 B，SHA256 918cc9cab76767a635e99969c53d8cf757940dc3978dbc7c6f668afe7e89857e）的 independent_arithmetic.successful_tensor_hash_total 已经是10007652544；其独立 Python 源使用 B*21*4*8，未漏第四模态。各项是：

| 项目 | 字节 |
|---|---:|
| enum training | 6381199360 |
| Direct training | 2461704192 |
| enum evaluation | 389423616 |
| Direct evaluation | 230589184 |
| updates | 516491264 |
| initialization | 16140352 |
| checkpoints | 12104576 |
| 总计 | 10007652544 |

所以这是报告汇总与早期消息的算术抄入错误，不是执行源、最终检查结果或预算帽缺陷。Root 随后报告的实际 model_hash_bytes=10007652544 与原独立检查中的正确静态总数一致；本 peer 尚未独立取回该新实际 RUN_RESULT，本勘误不把 Root 的执行记成自己的执行。

本勘误只读取会话中已保存的原检查 JSON 并作整数算术；0新审计脚本重跑、0候选import、0模型、0科学参考、0H。
