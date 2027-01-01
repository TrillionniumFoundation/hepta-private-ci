# 当前结果总表：失败历史、R2 完成与云 readiness

| 独立任务 | 真实状态 | 完成范围与限制 |
| --- | --- | --- |
| Indexed152 V1，run 53157088861 | 已知失败；完整原件已公开 | 接口 8 组/9 API 通过；模型前 HIA 安装 roster 将两个非 Python 资源误拒绝。0 模型/ELF。原失败未改写。 |
| Indexed152 R1，run 53167599817 | 已知失败，完整失败前缀保全 | 86 完整模型响应/49 原生返回/1148 位置；12 teacher 与37已配对保护通过。下一 parent 请求有 pending 无 response，业务状态未知且不重放；0 递归完成。原 FileNotFoundError 没有 filename。 |
| Indexed152 R2，run 53173533283 | completed_passed | 152 完整模型/88 原生/2032 位置；12 teacher、64 同过程全词表保护、4递归 EOS、76恢复及八门全部通过。使用新 namespace，未重跑原任务身份。 |
| 本次正常 Kaggle readiness | 正常命令终态，但三候选401/not-ready | authenticated/ready 均 false，remote_effect_unknown 原样保留；没有资源分配、模型执行或认证重试。不是整个 provider 永久不可用的证明。 |

R2 是固定已暴露 fixture 的组合验收，未证明独立留出、全球知识保持、多运营商执行或加速。历史跨环境 hidden/logits 差异仍全量记录。原 Colab task ownership 拒绝、旧 UNKNOWN 和 Kaggle 401 不因 R2 Actions 成功而消除。

主证据：本目录 ACTUAL_RESULT_V1.json/ACTUAL_RESULT_V1_ZH.md；R1 已发布 commit 4e98474365de3bb0620a97f2476c35b4f244706e；V1 已发布 commit 6a92c19974b91251f925224b4d952b8c15a5d7e9；Kaggle safe projection CURRENT_READINESS_PUBLIC_V1.json。私有下载凭据/账号细节不进入本表。
