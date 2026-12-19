# c911 原测试后的独立后处理门：ROOT 启动依据

此前 source c911cf56783ae461e2ec4093f47adedd97829958 的实际 whole worker-host 测试产生 150 项成功；原 fix 在 600 秒退出 143、fmt 未启动，原门失败事实保留。

ROOT 全文读取本次 422 行 helper、114 行 workflow、合同、资源预算和同行审阅；对 21 个 helper 替换、7 个 workflow 替换、16 个 RUN 字段逐字正反重建。已审 operative sources 与 f35c3bc0fdb8e5d99dd40b437cc99fcf84f465df 一致。本次 normal push 新门只运行固定 c911 源的 scoped fix（新上限1800秒）及 fmt（120秒），不重新运行150测试，不生成新JUnit。

历史七原件、固定源/树、原150叶和完整快照先验证。组合验证只有在本次完成且最终工作树及全部源原字仍等于旧已测 c911 时成立；若产生实际修改，则保留补丁，不能拿旧测试覆盖新字节。实际结果待正常 Actions 回执。

此门不验证研究分支后来新增的条件递归算子、菜单修复或其它 crate；这些由各自当前固定源验证。
