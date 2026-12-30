# R355 学习账本容量前置：实际修复与推送

修复已推至 fix/ndu-credit-batch-precap-025fa-282018-r355-v1，commit a003b5d9d483f16a73868de7b7f2870880f92c67；PR #8862 打开、非draft，尚未合并。

append_credit_batch 在排序和克隆之前检查原有256条分配上限。合法请求继续使用原规范化、digest、签名和重试合同。两项新回归验证257条的先行拒绝及账本/witness不变，和256条完整边界的规范化、持久顺序、幂等重试。

在独立025fa5bb456847487f68eaa66f745c7c33a9aa93 checkout上执行：just test（143通过、1跳过）、just fix、just fmt，三步均完整终态。跳过的原有 signed_product_history_curve_append_lookup_reopen_and_exact_retry 需要显式 --ignored。两项新增测试都通过。

最终两件生产文件与测试注册逐字等于已测试版本；新测试仅有格式化换行和调用尾逗号变动。按仓库执行顺序没有再跑post-fix/fmt测试。最终四件文件已从commit全文回读，129行变更（128增、1删）。

ACTUAL_EVIDENCE.json保留完整命令、终态、测试stdout/stderr、最终源码/差分、原skip注解与摘要。原SOURCE_BUNDLE保留作者SOURCE_ONLY历史，不把它事后改成已执行。
