# 48 文件组合 Rust 资格：完整实际与最终源码

## 结论与范围
独立 checkout 基于 a09f6a410113eea200c5d4651d1c61d8dc7e0fea，开发 Rust 父为 21b6343be7136ac76556500a9f2a964f0c8793a3，已发表父为 ae965579f5998c2a8ca4fdea5cfbffa393da6b1b。原 48 文件输入保持不改；正式正常顺序为 test → fix → fmt。test 一次通过 348/348（Bellman 67、NDU lib 233、MP1 binary 48），0 skip、0 retry。fix 成功。首次 fmt 因锁定 Ruff 的可执行文件缺失失败；正常环境修复后，同一 just fmt 的显式 v2 请求成功，双流均为 0 字节。此后只读 capture 和运输成功。没有 fmt 后重新测试。

正式测试包含 synthetic F32、Riccati/转换数值 kernel、完整菜单和 ledger 的真实 Rust 调用；“0 额外科学”只指没有在这组测试之外追加模型、训练或科学入口。它不声称自然 encoder/decoder checkpoint、真实联合律或物理成本校准已经完成。没有运行 neuron crate 的完整新测试组，也不把未变的父 neuron 源称为本次独立新资格。

## 真实失败与环境恢复
首次 fmt H1 的原错误是 uv 创建 scripts/.venv 后无法 spawn ruff；共享缓存中该版本的原归档也缺 native binary。原因未推定，未改共享缓存。第一次私有 uv sync 恢复在固定 420 秒内部期限内未完成，原 H1、双流与 -9 子进程收尾均保留。

第二次恢复按 scripts/uv.lock 中同一 Ruff 0.15.13 URL 获取 44 个有界 HTTP Range 块，完整 wheel 11,434,486 字节 / cc411dfebe5eebe55ce041c6ae080eb7668955e866daa2fbb16692a784f1c4ca。核全 SHA、ZIP CRC 和 RECORD 后用正常 uv pip install --no-index --no-deps --reinstall --link-mode copy 安装至此任务私有 venv。native binary 27,849,024 字节 / e7fe044c1215edf671c497dc77312d329237f827e50ecfcb7266a662a110dc97，版本返回 ruff 0.15.13。48 源和 pyproject/uv.lock/format.py 在安装前后字节与九字段 metadata 完全相同。没有改 pyproject/lock 声明、忽略 Python formatter 或用其他版本代替。

## 完整保留与核验
本 completion bundle 与固定 prefix blob cd807c2c2bd42569f3a8f077c1f7aa6f60627d95 共同保留 10 个原 H 的请求、终态与全双流。PREPARE、TEST、FIX 三个最初 start response 在平台 V8 替换时丢失；它们保持 null，另保留运行时原 request/launch/started/owner intent。运行时 hex fingerprint 不伪称丢失的原 H 字段。

capture 原 UTF-8 2,761,368 字节 / 074882ef6fc8ae374c72a70de5efaad7896c11d87e7ddd6064e779584260c9c4，通过 transport-only gzip 546,566 字节 / c28871eaeb7a3bf0fe275a475afed1378d57fd1148c63426778450e30092280e 完整传递。9 个有界 binary_read 响应原文全部附入，单 member、CRC、ISIZE、尾界、完整 gzip 与解压 SHA 均核同。capture 含全部 48 最终源（共 921,891 字节）、原 base 源、预执行 pin、两遍文件 metadata、Git 原观察和三段完整 patch。

保留原件 verifier v2 613 项通过，运输 verifier 64 项通过。verifier v1 在第 94 项停止，唯一原因是用 JSON 对象插入顺序比较相同 env；修正为递归排序对象键、数组保持顺序后通过。原失败/source 与修正/source 均附入，没有改原 H 或源码字节。

三段 patch 全部逐字正反重建：
- a09 → frozen overlay：70 hunks，+10390/−61；
- frozen overlay → fix/fmt final：54 hunks，+1252/−529；
- a09 → final：70 hunks，+11113/−61。

全部新生产模块最终少于 500 行；ledger/state/tests 分别 326/433/462 行，counted/tests 为 303/379 行。继承且未变的 multimodal_f32_input_tests.rs 为 552 行，明确保留，不冒称本次新增拆分。fmt 改动 9 文件，完整差分为准；本核验不以去空白比较冒充语言语义证明。

## 依赖口径
相对开发父 21b/ae965，本轮没有 Cargo 或锁依赖变化；相对 Git a09 的两个 Cargo 差异来自已 qualified 的 F32 父。原 AGENTS 的 Bazel lock 刷新仅在依赖变化时适用，本次不适用。旧独立 Riccati Bazel 等待/失败不改写为通过。本次只使用真正要求的 scoped test → fix → fmt。

## 复用 retained verifier
取本包与上述 prefix 的原 UTF-8，先分别核 whole pin。用 ARCHIVE_HELPERS.js 得 H；解码本包 capture_transport.gzip.base64，经 H.gunzip(...,4*1048576) 得 capture 原字。用 prefix.operations 的 6 项与本包 completion_operations 的前三项构成 9 项 E.operations，另第 4 项只给运输 verifier。E.overlay.original_utf8 直接取 prefix.operations[0].request.stdin；E.recovered_runtime_files 来自 prefix；E.capture_config 解析 CAPTURE_INPUT.json 原字。VERIFY_RETAINED.js 与 PATCH_HELPER.js 都是纯函数定义，调用仅审保留字节，不执行原 Rust/模型/Reader/fit/flow。运输独立输入为本包 capture_transport。所有代码原文与 SHA 均在 payloads。

Root 仍负责独立审验与普通 refs 发布；本交付未修改 ref，也未向当前 checkout 加入后续 DAG、Preference Contract A 或其他候选。

## Root 接合与发布

Root 对 prefix 完成97项独立检查，核完整 gzip/CRC/解压 SHA，审阅并复用保留验证器613项和运输验证器64项，全部通过。它们是原件审查，不是新增Rust测试。最终48文件共921891字节；与 ae965579 逐文件对照，21变更、27字节完全相同，新增依赖为0。

代码已在 f607f1d8464fac190aa1aae909edffc96a949dfd 通过13个均少于500改动行的提交一次CAS推送至 research/ndu-f32-encoder-joint-main-a09-282018-v1，每个文件全文回读一致。PUBLICATION.json 保留准确提交链、Git真实差分和所有最终文件pin。原protected-main合并和新head远端CI不计作本次通过。

按 DELIVERY.json 的顺序拼接两个 COMPLETION UTF-8 分片，核whole pin后解析；PREFIX.json为原始完整prefix。completion中包括解压器、补丁核对器、原工具响应、完整capture gzip和12个文本成员。源码、原a09父和全部差分位于解压后的capture.files，不能把原a09 HEAD误当作已应用overlay后的代码版本。
