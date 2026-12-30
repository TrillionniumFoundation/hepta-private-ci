# 固定85f请求与认知读链 — checkpoint012

父7fdbf56395e45d7fbc6dfa26460e7b6dbce05f87；main85f378d4738b655294ff3b31647a2817ba87232c不变。

新增12件全文（含一件实际tests.rs源，未运行），累计236新读+385原字继承=621唯一路径；29670文件中29049未全文语义读；hepta/src917中506未读。另8件context-compiler已取原字但尚未读，不计覆盖。

本批区分结构校验与可信来源：authoritative兼容层不替代durable owner，consumer registry中read/store仍shadow，intelligence/retrieval/compact仍pending。native gateway只有只读status，compiled-use只有有界typed proposal+拒绝执行的默认sandbox，均不是媒体推理入口。

具体资源顺序问题：read_v2在请求验证前clone/sort allowed_kinds；verify_compiled_use_proposal_v1在64-action及单Text/frame cap前clone整个公共actions。建议先借用校验、保持原合法digest/order/错误语义；未写补丁、未执行回归。原研究/生产资格和历史失败不改。

完整原源、逐路径notes、累计ledger与未读集、原GET和封包源码均在本包。0H/模型/编译/测试/普通ref。
