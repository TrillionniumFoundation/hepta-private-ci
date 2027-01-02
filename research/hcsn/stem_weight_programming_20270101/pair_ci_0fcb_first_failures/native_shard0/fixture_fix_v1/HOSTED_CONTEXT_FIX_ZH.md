# Hosted 入口上下文修订

根代理审阅 177 行初版后指出：job.env 不支持 runner 上下文，两个路径不能在该层使用 runner.temp。
初版冻结对象 `487c7487681ad9338968e7bd3773b7f475c35d1d` 保留；它尚未触发，不能描述为本门已经发生 CI 失败。

本修订只移除两个 job.env 路径项，并在最前 Bash step 从 RUNNER_TEMP、GITHUB_RUN_ID、GITHUB_RUN_ATTEMPT 写入 GITHUB_ENV。
后续独占 mkdir、完整夹具 SHA、精确 test filter、retries=0、原执行器及实际 1 passed 要求保持。
PR、before、attempt 和实际检出 head 条件保持。不会因此启动、重试或修改任何已存在 run。

最新入口为 183 行，Prettier 3.5.3 零格式差分；YAML、5 段 bash -n、2 段内嵌 Python AST 通过。
这些检查不等于 GitHub 服务端工作流验证或 Rust 测试；本修订的编译／测试／模型调用仍为 0。
STATIC_PRECHECK.json 和 HOSTED_SOURCE_LOCK.json 对应新版本；STATIC_PRECHECK_DRAFT.json 仅保留最初 177 行草稿的语法检查。
