# Indexed152 Actions V1：完整失败原件与接口资格独立核查

## 实际结论

唯一 push 的运行 `53157088861`、job `164609044033` 已正常结束为 failure，绑定提交 `76ab1c46c9f78384dea45fc57408f3daef85afcf`。没有 rerun、第二次 dispatch、模型重算或 HIA 重放。这里的失败是一次具体加载器拒绝；不能按 workflow 步骤名称把它计成 152 次模型实验。

接口资格实际完成：8 组、9 个 API 入口，4 次正常返回、5 次预期拒绝。原始每次返回值和 wire trace 均保留。独立只读审查 `INTERFACES_SAVED_RECORD_REVIEW_V1.json` 完成 2,821 项检查，失败为零。它的范围是字面接口控制，0 模型、0 ELF、0 VM、0 native helper、0 geometry packing；合成 report 中的 measured_calls 是控制输入，不是真实 native 成本。

模型模式完成 A、B、venv、install、pip_check、installed 六个供应阶段。A 实际取得 44 个完整对象，306,218,450 B，44 次 body GET、48 次 HTTP open、4 次 redirect；每件写入、fsync、promote、完整 SHA 都成功。B 核 44 个对象和 39 个 wheels；原精确软件门和源类门保留。模型模式随后仅向 Runtime 发送一次 `op=open`。该请求明确返回 `INDEX_CLOSURE_ROSTER`，pending 与 done 完整对应，owner 已知终态 exit 1，`terminal_unknown=false`。

加载失败原件明确记录 checkpoint_decode_attempted=0、model_init_attempted=0、model_forward_calls=0、tokenizer_parse_attempted=0、tokenizer_encode_calls=0、geometry_pack={}。联合结果的 model/positions/native/field/parent 六项计数全部为零；teacher、protection、recursive 和 raw_forward_records 均为空。因此本运行没有获得模型、门控或 HIA 联合科学结果。

## 根因与最小修复边界

原 `HEPTA_SOURCE_CLOSURE_V1.json` 是 76,439 B，SHA256 `50c838f40619204279a84537caf6a73395bb6547007681d0bb4b1e7deedda7f7`。它完整绑定 339 件文件，总计 5,242,035 B；其中是 337 件 Python 模块和两个 Hepta 资源：

- `hia_binary64_gemm2x128_reference.hepta`
- `hia_binary64_r50_reference.hepta`

原 `pythia_indexed12_hia.py` 的 `HeptaClosure.__init__` 在读取这个固定 manifest 后要求所有名字匹配 `[A-Za-z0-9_]+\.py`。该谓词与它自身冻结的两个资源条目冲突，因此在 `self.check()`、`hepta.hia_agent_runner` import、geometry packing 和任何模型操作之前确定拒绝。实际错误正文与该代码分支完全对应。

可审修复只应允许 manifest 已有的 337 个平面 Python 文件和上述两个精确命名资源。仍核全部 339 名称、全体字节/SHA、独立 canonical root、regular file、当前 uid、不可被组/其他用户写、已加载模块 origin 和 runner callable 身份；不删资源、不减 roster、不跳目录核验、不替换 helper、profile、算法或 ELF。新版本及请求命名空间须独立，V1 永久保留。该修复尚未执行，不能提前宣称后续模型/HIA 路径通过。

## 完整保全与身份

4 个 GitHub 原 artifact 已各下载一次，总计 932,557 B；全部 GitHub digest、本地 fsync 和读回 SHA 一致：

| Artifact ID | 字节 | SHA256 |
|---|---:|---|
| 18411870631 | 314015 | 11e52ccfea71522efb4e28da091d7a3beec961ff74bdb154b7574709c7ec8e9c |
| 18411785528 | 36783 | 03c28ccba82c5da4db1737b4eb5e186aca9d626b5da6e9cf8d494b3398e9eaa3 |
| 18411342733 | 13969 | 3364b508cda98b6db99e755c4d462477b109facef3cc778020ec00c5a643f198 |
| 18411038924 | 567790 | f4bd48308add5d213c7408e4ecbfad6598cfce56ddbb463b4069d7d09aafea1e |

外层共 30 个原成员，两个嵌套 ZIP 共 22 个原成员；全部安全路径、CRC、SHA 与完整字节已核，未解码张量或数组。接口嵌套 ZIP 为 188,610 B / `a47843a04ad7258bc5b3100f3a26a61acb6899c6ac6793f1795667b223046d06`；模型失败嵌套 ZIP 为 185,649 B / `5c6284f167b319c5ff6ea2a99c49fc379de026e183234438d1b4f547dd0e969a`。它们保存实际已产生的完整前缀，不把不存在的 logits/hidden 冒充已回收。

两份 DELIVERY_SEAL 的 full_scientific_archive=true 只说明已知终态的全部已有原文件封装完成；模型 owner_completed=false、owner_status=failed_retained_prefix 仍原样保留。四次 upload 均有最终成功步骤及实际下载字节支持。12 件 Actions 源、381 件 indexed 源前后身份一致；7 个模型输入 before/after 相同。原模型 payload 未由本审查解码。

原完整 job-log 工具文本已另存为 `JOB_LOG_TOOL_EXACT.txt`，93,336 B / `1f3b687ab5f8c6aaeb65a5c51682c9484a6b414656d9c99f2c4ea28457596471`。先前 `JOB_LOG_FINAL.txt` 在文本物化时多了一个 LF，93,337 B；二者及精确差异身份均保留，不声称两者逐字相同。原 artifact 内的 JSON/日志不受此问题影响。

Root 提供的 admission ZIP、packing、两份 publication 和 Library receipt 均在 `root_launch/` 原字节收录。下载用的短期签名 URL 配置不进入公开产物或本次原件 ZIP；原 GitHub artifact 和所有科学/供应回执均完整保留。

## 实际成本范围

接口 Actions owning phase 的完整 wait4 CPU 为 0.231018 s，RSS 20,712 KiB。内层接口 child 的 0.077995 s CPU 已包含在该 phase 内，不能相加；内层 child wall=0.20399777600000135 s，owner 到最终序列化前 wall=0.30480617000000265 s。

模型模式七个 owning phases 的完整 wait4 CPU 合计 21.856428 s，最大记录 RSS 355,380 KiB。其中最后 model phase CPU=3.987335 s，wall=5.694360406999998 s；其内层 worker CPU=3.715747 s 已包含，不能再加。model Actions owner 自身到最终序列化前 user=1.784764 s、system=2.322101 s、wall=29.966082982000003 s，与 phases 为不同范围。checkout/setup-python/upload 的整体 CPU/RSS 未由这些回执测得；不补写为零。封装器的 own-prefix 成本亦在原 seal 中独立保存。

这些数字只描述本次供给、打开请求及拒绝成本，不代表模型吞吐量、152-forward 成本或去中心化效率。完整原 wait4、阶段限额、wall 和前缀截止点见 `FAILURE_PREFIX_SAVED_RECORD_REVIEW_V1R2.json`。

## 本地保存审查自身的失败记录

接口专用检查器一次完成，2,821 项全部通过。另一个失败前缀检查器 V1 错把 Runtime 请求的 `op=open` 当作 `method=Session.open`，在只读 JSON 检查中 KeyError；原脚本及错误已保留。V1R1 修正字段后，190 项中仅两项因把“4 外层 + 2 内层”的 extraction manifest 当作“4 外层”而失败；原失败报告保留。V1R2 显式区分两层，190 项通过、零失败。以上只读取已有文件和 JSON，不产生任何新模型、HIA、求解、取整或资格调用。

最终审查身份：20,217 B / SHA256 `3176c79dd0a658d06e76159209077f8c93cde614267eb72f548aa01e977e3ac9`。该核查证明保存原件与上述失败边界相容，不改变原 run 的 failure 结论。
