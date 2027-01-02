# 可选 Copy5 prefix gate

先读 ACTUAL_READOUT_ZH.md；预声明见 PROTOCOL_ZH.md，真实 owner 迁移边界见 LIVE_INTEGRATION_DELTA_ZH.md。fba0ce7f 资格真实22/22通过，0模型/native/owner/逆求解。

ACTUAL_PUBLIC_EVIDENCE.zip：10成员、48,693 B，SHA256 16b385b54308aaae1687a5fc799211f9409b5b7544336b9ba07bd0d80fa763d9。逐件身份见 PUBLIC_EVIDENCE_MANIFEST.json；8件原执行与2件后来只读复核明确区分。先解包到 actual/，再只读复核：

```bash
python3 -m zipfile -e ACTUAL_PUBLIC_EVIDENCE.zip actual
python3 -I -B readback_actual.py --run actual --output NEW_READBACK.json
```

该读回不导入候选或重新构造law/graph。SOURCE_FREEZE绑定10新文件；原165源按 ORIGINAL_SOURCE_FREEZE 从 BASIS.json 的固定归档恢复。原29,753 B committed输入含配对行，须通过用户授权的完整Library包获取，不能换数据或重造scope。新资格的完整CLI及60/65/70秒合同见协议。

完整 source/input/actual 和 root 原读回脚本已存 Library。原私有输入、scope、REQUEST中的真实locator不进入公开包。原copy_video4已在旧native中被选中；本轮证明可以减少待求值计划数，不展示新动作、质量提升或未来内容生成。
