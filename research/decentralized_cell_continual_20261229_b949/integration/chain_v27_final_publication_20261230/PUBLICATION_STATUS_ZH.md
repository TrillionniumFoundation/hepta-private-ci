# Chain Native Head V2 / V27 实际发布状态

## 结果

已由 ProfHepta 经 HeptaRuntime Mac 本地 Git 发布分支：

https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/feature/chain-native-partition-v2-20261230-b949

远端 HEAD 为 264ee88493062598a507d50c68f8c590554a4cf8，tree 为 f5acb0d8dc4f8fe98b2e7f86eb4868d8ebbf6e04。实际 git ls-remote 回读与本地完全一致。原 pre-commit 和 pre-push 均真实执行并输出 PASS；没有 force、skip hooks、GitHub connector 发布、权限变更或 main 写入。

唯一发布分支指向完整 metadata child。source checkpoint 作为它的直接父提交保留，没有单独发布 source-only 引用。

## 精确提交与元数据身份

| 对象 | 身份 |
|---|---|
| 固定 V26 基底 | 8ec1f0edb1258f0a66386e58aba0ddc1a3df585c |
| 基底 tree | 3ffd163a4a083887192e5bd7cc45b739eb4bce95 |
| 30 路径 source checkpoint | 689ff256444616133a7ddfdfd39000e26a764a20 |
| source tree | 01b5e7d43154b69547a73c96f52ba802bc43db01 |
| 直接两文件 metadata child / 远端 HEAD | 264ee88493062598a507d50c68f8c590554a4cf8 |
| metadata child tree | f5acb0d8dc4f8fe98b2e7f86eb4868d8ebbf6e04 |
| V27 manifest SHA256 | f377ff995f106a902fd89f81e9e472395cc6e159650a3cfd71bd97a215416329 |
| V27 review SHA256 | bb858c83d8975a3f7496d059e7bf38aebafd6c04f726d6b2593b1300a4fe68b5 |
| 30 路径 delta SHA256 | 620c0f0026a8a20a497402d73578c3e495748508556e0a71b3525ed445f1d027 |

manifest 是 config/pon/pq-current-source-successor-v27.json，210115 字节，Git blob 3252e5e7ea56aa57a33be386612581bd193fb5e6。
review 是 docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V27.json，2215451 字节，Git blob fb32f6311f05c39b019be3533eb2f732a9cc91ed。

原 V1–V26 身份、旧 50 份 V2–V26 原始 metadata、原受保护 hook/AGENTS/PROJECT_BOUNDARY 均保留。新 V27 只接受已审核的固定 30 路径 source delta 和精确两文件 child，保留所有 HOLD/false 资格字段。

## 实际验证与未执行范围

| 验证 | 实际结果 |
|---|---|
| Native Head V2 分区控制 | 18 通过，3 项真实 Linux native 跳过 |
| frozen-v3 元数据控制 | 41/41 通过 |
| frozen-v3 publication 控制 | 31/32 通过；原测试期望顺序错误完整保留 |
| frozen-v4 定向复核 | 仅 3 项实际执行且通过，没有宣称 v4 全套重新执行 |
| 最终五参数 structure-only | exit 0，PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO |
| 原 pre-commit | --staged PASS |
| 原 pre-push | --push PASS |
| 正常 Git push | exit 0，远端精确回读成功 |

source checkpoint 生成于前述控制之后，因此新五条测试收据的 tested_source_commit 均保持 null；没有把先前执行伪装成对新 commit 的实际执行。结构检查确认 30 个 source delta 路径、1740 项 committed native inventory 和完整 metadata 绑定，但不执行 native、不代表完整原私有 overlay 资格。身份摘要本身不是 reviewer authentication。

三个缺失同源 Linux binary/build manifest 的 native 用例仍未执行。生产激活、完整真实训练历史、未知 lineage、最终奖励/经济价值以及整体模型能力均没有在本次发布中被宣称关闭。

## 历史对象恢复和原始失败

原始正常 commit 曾因 partial clone 缺失原公开投影固定 blob 被 pre-commit 拒绝。原件恢复保留两次 Mac HTTP 超时、已有对象和 per-object journal。经明确授权，GitHub connector 仅用于只读取得 161 个剩余唯一 blob 的完整原字节；本地逐 Git oid 校验后，经 ProfHepta/HeptaRuntime 写回 Mac Git 对象库。恢复核验完整 208 项固定公开投影交集、34 个原 batch 和 5000 项原 roster。没有从摘要补造正文，没有替换旧证据。

push 第一次准备在 gh api user 30 秒超时，尚未进入 Git push。第二次已通过原 pre-push，但辅助环境的 GIT_NO_LAZY_FETCH=1 令 send-pack 无法补取一个历史对象；远端仍不存在分支。第三次准备再次在身份 API 超时，尚未进入 Git push。第四次保留相同 ProfHepta 身份和原 hook，并只在实际 push 恢复 Git 默认 promisor 对象获取，正常发布成功。所有失败仍在 actual-source-preparation-evidence，未重分类为成功。

## 完整回执位置

本目录 FINAL_READBACK_MANIFEST.json 封存 15 项精确回读，包含对象导入、正常 commit、五参数 structure-only、正常 push 和远端原文。该 manifest 是 3204 字节，SHA256 fb18280ceb96407b56134528e46d0945780c38052828c0be2c239978ae3cd89a；本说明后写入，因此不在该冻结 manifest 的 15 项之中。

最终成功任务为 1a2ca2576f7-13a23-9e4，真实终态 exit 0，完整 stdout/stderr 已持久化。metadata-push/NORMAL_PUSH_RESULT.json 是 2118 字节，SHA256 7f490aa004fee40eed907873e4c948feb2cf5499287019ed3ed5121d27303ce4。远端原文 metadata-push/REMOTE_AFTER.txt 是 100 字节，SHA256 d9daf9891e343b15742b715ba644b59d287244f71af94c1e110b454aa10c2306。

Mac 原件根目录：
/Users/qianqi/hepta-chain-native-v2-original-history-b949/review-packages/

实际发布 checkout：
/Users/qianqi/hepta-chain-native-partition-v2-20261230-b949

本地完整源/失败/恢复/独审原件根目录：
/tmp/chain-source-successor-v27-draft-b949/
