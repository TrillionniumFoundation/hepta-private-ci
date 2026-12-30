# Learning ledger：检索索引在规范化前有界

生产修复已提交 PR [#8887](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8887)，提交 `35153fa6530effa7bb2d6c655e834a66fb1007f3`。此处记录已验证候选及交付身份；合并和部署另记。

## 问题与修复

RetrievalAssignment 原入口只先检查 enumerated candidates 数量。legal、selected、delivered 三个索引向量可能在数量拒绝之前进入重映射、排序和分配。修复将四个 count gate 放在同一个最前 guard：enumerated/legal 至多 512，selected/delivered 至多 16。超限立即返回原有 RetrievalCandidateLimitExceeded，事件和 ledger 不变。

所有接受的合法输入保留原规范化顺序、身份重映射、编码字节、digest、幂等回放和重开状态。修改未改变合法输出选择策略，也未修改依赖。

## 实际验证

固定 cbb73c85bbee1fc699976cb714ede78dcd5d0a9b 基线上，正常 `just test --locked --offline -p codex-hepta-learning-ledger --success-output final`：145 通过、1 项原有跳过。四项新回归分别覆盖三种超限索引及精确边界/重排/幂等/重开；首个索引合法与非法两种超限都验证 count 先行。

随后按仓库 AGENTS 的 TEST→FIX→FMT 顺序完成；没有在 FIX/FMT 后再跑测试。最后全文读回两文件，确认与被测候选原字一致；17 项固定输入和 Cargo.lock 未变，diff check 通过。两文件共 +140/−1 行。Git blob、tree、commit、branch 全文读回已接合，推送未使用 force。

完整执行控制和测试原件保存于 QUALIFICATION.json 所指的私有 Library 档；公开文件只含审核所需字段，不含运行控制凭据。
