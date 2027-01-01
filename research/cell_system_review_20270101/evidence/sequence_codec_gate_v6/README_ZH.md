# 四 crate 组合 gate v6

固定组合以原 Git HEAD `079a89e8b0dc18b7b3ac67614453c6badc859322` 为对象基底，叠加已发布 `888694faf9757320134dd456e501762b01d1dd91` 的完整非研究增量和本轮 17 个产品候选，再补根 Cargo 配置与 MODULES。有效源清单固定 133 个覆盖路径，不将 Git HEAD 字符串误当成实际编译源码。

同源真实 `codex` CLI 已构建成功，518,131,144 字节，SHA256 `c0f090e46e1fd93cfdc49b27836868aaaefa4fde9b488f6e3936130a9fa3f448`。tokenizer 资格输入由原 fixture factory 和生产脚本生成、检查，并固定 SHA256 `6efd0054a29456cf1c52be772a86d8978076d3d10b0886b138c9ba599ddf5b0f`。

实际执行四包 `just test --locked`：worker-host、agentd、intelligence、neuron；4 test threads。初始 fmt exit 0，测试命令 exit 100，805.249 秒。原 JUnit 保存 1,618 个案例，其中 12 失败；其余 1,606 通过。v5 的九项 CLI 前置失败已消除，剩余十二项集中在 canonical generation、原生产输出与恢复测试，具体原名称见 [RESULT.json](RESULT.json)。

原 stderr 为 947,270 字节，SHA256 `3e905ae63e09d5bf345ce79eda72a951ea2c0aef38bf49f22bc62d4dab62aa1b`；JUnit 为 437,865 字节，SHA256 `295730ece5e6ee0a717ca4bafa7848d0c378b07bbc4a0914feff1dcbc214002d`。完整原件保留在 desktop gate_v6 和交付证据包，未截取失败后改称通过。源文件在测试前后相同；此轮没有执行要求测试成功后才进行的 scoped fix 或最终 fmt。

作业 `1a2d1e1de9d-5600-1206` 的独立运行时查询确认 failed、exit 100、非超时，日志完整。后续修复使用新 gate 身份，旧失败与源码身份继续保留。B3 参数适配器尚未加入此轮，因此其新增测试也不属于这里的 1,618 项。

后续一项原用例及其原重试的阶段诊断已定位：两秒控制计时器在 2.00224／2.00120 秒触发；provider 在独立 blocking 线程继续构造资格夹具，完整 Prompt helper 返回时累计已用 2.04951／2.36307 秒。六次 count 全部成功，51、64、51、64、277、277 字节的全部样本均保留；其中 Rust 前后完整物理校验合计约 0.825／0.850 秒，worker 请求约 0.469／0.478 秒。根任务复算了每阶段总和并独立查询原 job exit 100；没有新增测试运行。

这次证据定位的是 `cfg(test)` GenerationProvider 将固定 Prompt 因子／realization 建设和真实 tokenizer 注册放在当前请求窗口内，并未证明生产 provider 有同一夹具行为。临时两个诊断文件已按原字节、模式和路径集合完整恢复。后续候选把固定历史准备移到既有前置资格阶段，当前 Objective 的编译、当前精确 count、完整物理检查、两秒约束及所有原断言仍须保留。详见 [阶段复核](PHASE_DIAGNOSTIC_ROOT_REVIEW.json) 与[原恢复回执](PHASE_DIAGNOSTIC_RESTORATION.json)。
