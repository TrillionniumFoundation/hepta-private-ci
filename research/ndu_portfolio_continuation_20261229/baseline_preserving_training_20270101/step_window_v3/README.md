# v3 small-step-window experiment

已实际完成四臂各两次更新：8 次接受、12 个候选、8 次实际候选 validation。最终两模态 validation/test 指标都较初态改善，NDU 仍略低于同结构 mean，最终基线门为 false。逐臂 U、MSE 和成本见 [ACTUAL_READOUT_ZH.md](ACTUAL_READOUT_ZH.md)。

## 协议与结果

- [PROTOCOL_ZH.md](PROTOCOL_ZH.md)：独立 v3，两步/九候选步长窗及原门和资源上限。
- [derive_candidate.py](derive_candidate.py)、[CHANGES.diff](CHANGES.diff)、[SOURCE_FREEZE.json](SOURCE_FREEZE.json)：从 v2 最小派生，新 freeze 为 `1c21825d36cdb94c9f5705b5f00901d298a83433157fe91a962feeefe3807e4b`。
- [INDEPENDENT_STATIC_REVIEW_ZH.md](INDEPENDENT_STATIC_REVIEW_ZH.md)、[READONLY_VERIFICATION.json](READONLY_VERIFICATION.json)：独立静审及只读派生检查。
- [ACTUAL_READBACK.json](ACTUAL_READBACK.json)、[ACTUAL_EVENT_CHECK.json](ACTUAL_EVENT_CHECK.json)、[ACTUAL_COMPARISONS.json](ACTUAL_COMPARISONS.json)：实际标量、事件和参考链核对。
- [RUNTIME_EXECUTION_ZH.md](RUNTIME_EXECUTION_ZH.md)、[RUNTIME_RECEIPT_PROVENANCE.json](RUNTIME_RECEIPT_PROVENANCE.json)：实际执行摘要与私有原回执身份。

## 取得完整公开原件

[ACTUAL_PUBLIC_EVIDENCE.zip](ACTUAL_PUBLIC_EVIDENCE.zip) 为 516,799 字节，SHA256 `d6f448af2faac19d31f63bc2ac3c67d9e8c636502497cb33f052a63a3c724bf6`。先对照 [PUBLIC_EVIDENCE_MANIFEST.json](PUBLIC_EVIDENCE_MANIFEST.json)，再在本目录解包：

```sh
python -m zipfile -e ACTUAL_PUBLIC_EVIDENCE.zip actual
python ../inspect_actual.py --result actual/RESULT.json --output /tmp/hepta_v3_readback.json
```

ZIP 的 31 个成员是 30 个逐字科学原件和一个显式环境投影；私有设备路径、媒体与 PT 不在包中。上述命令只读已保存结果，不运行训练。原 RESULT SHA256 为 `8e834e6e296a20e58d1dc974d08e54062a23229f9e5eee55e41390d700f692af`。本地 actual/ 被 .gitignore 排除。
