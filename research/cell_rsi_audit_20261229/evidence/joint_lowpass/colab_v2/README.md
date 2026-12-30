# Joint lowpass v2：独立 Colab CPU 回归

**实际结果：通过；15 tests，0 failures，0 errors，0 skips。**

| 项目 | 原始观察 |
|---|---|
| Request ID | `cell-rsi-0cac303a-20261229-joint-v2` |
| Provider / account alias | colab / qiqian |
| Adapter job | `fe5397fb-d0aa-485c-b851-55c178d46a18` |
| 资源 | CPU，原实际 accelerator `NONE` |
| 线程设置 | OPENBLAS/OMP/MKL 均为 1，依赖加载前设置 |
| Linux process threads 前/后观测 | 1 / 1 |
| Python | 3.13.18 |
| NumPy / SciPy | 2.4.6 / 1.16.3 |
| 开始/结束（America/New_York） | 2026-12-29T22:35:28.685588-05:00 / 2026-12-29T22:35:29.121427-05:00 |
| 脚本耗时 | 0.435888 秒 |
| 生命周期 | `COLLECTED`，owned runtime `release.phase=released` |
| run / release submit attempts | 1 / 1 |

本次只使用批准的 [v2 manifest](../colab_payload_manifest.v2.json)，其 SHA 为 `81c16dadb70717cc8034f3ab20203e03eca7eeedf982a2a2f53b8c46ad15709f`。6 文件、35,793 bytes，封包、云端执行前/后以及取回后核对源码身份；没有修改冻结源码或验收门。

这是输入边界修复后的 15 项独立测试，不复用先前 39 项、初版 9 项、上游 5,040 项或历史 965 项结果。初版 v1 没有在云端执行。测试范围是固定 HX、binary readiness、normalized lowpass 的共同加权 L1 准入器及输入边界、独立矩阵/半群/generator 检查和一次上游准入交叉核对；不涵盖 raw theta、HIA native、生产记忆接线、学习质量或 RSI。

[result.json](result.json)、[test_log.txt](test_log.txt)、[stdout.log](stdout.log)、[stderr.log](stderr.log) 是经 provider manifest 验证的原始输出字节。stderr 保留实际 unittest 逐项日志；result 同时保存全部测试状态、版本、环境、源码前后 SHA 和捕获日志。[source_identity.json](source_identity.json) 给出准确源码闭包及 payload 身份，不复制 6 份源码或含 archive 的 runner。

[lifecycle_summary.json](lifecycle_summary.json) 是公开字段白名单摘要，保留 readiness、计划、执行、收集和释放事实，并列原始回执文件的 bytes/SHA。账户身份摘要、内部 endpoint、kernel/session、主机路径和 provision/provider keys 未发布；原始回执继续本地保存，摘要不冒充原始字节。

[publication_manifest.json](publication_manifest.json) 记录原输出字节保持、公开文件哈希和凭据模式检查。采用新 request ID 形成独立运行，不修改任何其他账户已有 runtime。
