# 固定 owner 数值观察工程门

本门唯一源码为2bc2d45fb1d138c76a51160e2e8d8b911242f66b，tree47eaea665f2917afa2353f642ddc8a6366f343d9；format base9f5538c6c9cde5299f5b08eb1cde040168e143a7，实际相距一个提交。8件Rust改动均在Bellman crate，+375/-0。32件源pin已经在此固定commit逐件核对；研究源与工程触发事件分离，不能覆盖旧59-pass的身份。

在真实原workspace只执行一次：
1. just test --locked -p codex-hepta-bellman-operator --success-output immediate
2. just fix -p codex-hepta-bellman-operator
3. just fmt --base 9f5538c6c9cde5299f5b08eb1cde040168e143a7

新测试使用既有真实签名owner fixture；完整JUnit须有64项非失败、非错误、非跳过case，十个指定关键测试各唯一出现。原nextest retry=1配置不改，实际是否重试须从原JUnit/日志另核，不能把未改配置说成从无重试。
--success-output immediate只显示实际成功测试stdout/stderr，不另运行collector。官方选项语义见https://nexte.st/docs/configuration/reference/。本门不使用nextest replay/rerun。

原just_test两路日志中必须完整保留6条HEPTA_OWNER_NUMERIC_V1行；三个实际η位字×两个action各唯一。保存完整原JSONL、原日志位置、原line SHA与输入字节SHA，提取时不重新序列化JSON。此步只核运输/集合，不声称严格区间计算或重新认证ledger签名。
冻结源中的两个numeric测试和三个controlled-fit测试均实际参与同一次crate门；原59测试不删除。收件阶段另行运行只读严格接收器，读取原件，重算身份并对本次Rust点求区间，不能重跑模型/RNG/原科学。

固定Ubuntu24.04/Python3.12.16/Rust1.96.0/just1.51.0/nextest0.9.143；原Cargo/config/nextest配置以及真正codex-rs/.cargo/scripts/root工作区完整保留。没有临时最小workspace。
job45分钟、helper36分钟；命令总窗口2040秒，test1200/fix600/fmt120、清理2、最终原件捕获90沿用前一成功owner工程门。build/test并发1；不声称新的physical memory或aggregate CPU硬限，free disk8GiB只是当时观测。
失败、超时、清理未知及完整原patch照录；一个拥有的进程组未确认消失则不发下一命令。仅attempt1、既定branch的原push可以准入；没有科学重试或定时续研。

源test前后32pin与工作树必须完全相同。fix/fmt只允许Bellman crate Rust变动，所有修改前后原件/完整diff保留；ROOT独立审查后应用。postprocessed_content_tested一直false，不能把测试前通过记到后处理字节上。
工程结果上传包括所有源、脚本、配置、各阶段、JUnit、两路日志、六行及位置；build工作目录不上传，严格区间结果尚不在该工程运行中产生。
