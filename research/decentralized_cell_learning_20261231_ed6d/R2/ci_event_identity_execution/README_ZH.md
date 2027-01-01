# PR 8906：不可变事件身份与最终基线新鲜度

## 发布结果

既有分支 fix/hepta-ci-artifact-scope-20261231-ed6d 已以 expected_sha=d2ab3bfd541bb2c07c84a686a71428ed0ec1c7dc、force=false 正常推进。最终提交 be599e560f470963cfc46d4157b75a823cd1e082，树 4178aa64004cf8e671a752b0f8def770e240de87；两个有序父节点为原 PR head d2ab3bfd… 和最后读取的 main d532d363df85d02505830fe5dc215fbbf6f97ca9。远端 ref、commit tree/parents 和相对该 main 的十文件差异逐项回读一致。原有七文件改动保留，main 其余路径从完整固定根树保留，没有旧树覆盖。

## 修复语义

base-merge 读取本次 pull_request 的 github.sha 对应不可变 commit；要求 commit SHA、恰好两个有序父节点 [event BASE_SHA,event SOURCE_SHA]、重新计算的 merge-tree 一致。synthetic tree 与实际 checkout tree 也必须与事件树相同。缺对象拒绝，不以移动 refs/pull/*/merge 作替代。最终 Architecture required 汇合处独立读取当前 base ref，要求名称、类型、SHA 与事件 BASE_SHA 一致且两个矩阵 lane 成功。scope=false 或同树复用不能绕过；旧事件 rerun 不能借新 base 获得资格。权限仍为 contents: read。

最终读取仅证明读取时刻的新鲜度，不能保证随后 base 不变。保护设置 strict 未成功读取，不能推定开启。这不是 runtime、部署、收益或生产资格证明。

## 实际验证

最终源在 Mac Python 3.14.3 上执行 15 个新增方法与 28 个既有 candidate/exec/transport 回归，43/43 通过，无 skip，23.612453167 秒。输入前后哈希相同，未运行真实原生编译。最终补丁 git diff --check 通过。

仓库 scripts/uv.lock 的 Ruff 0.15.13 wheel（10,460,761 B，SHA256 1c26d2f66163deeb6e08d8b39fbbe983ce3c71cea06a6d7591cfd1421793c629）经逐段 Content-Range、总长、完整 SHA 校验后提取；binary SHA256 58f61268baf396661ebd0867d411d067f878b250dd69f99666e5de7fe8a4176e。--version 实际返回 ruff 0.15.13。首次 format --check 指出两文件需格式化；实际格式化及最终检查通过。依 AGENTS.md 删除两个新文件的 __future__.annotations import；除这项显式导入调整外，前后 AST 一致。未改既有文件或断言。

## 保留的失败与资料缺口

- 原 run 52981120701 的 source-head job 164043213688 通过，base-merge job 164043214261 因事件 base 与当时移动 merge ref 不同而拒绝。原 GITHUB_SHA 未保存，不能据新实现补认旧事件通过。两份实际日志都在 historical_ci/。
- 首轮 Linux 15/15 与 28/28 的实际通过、成本和日志 SHA 已记录；执行器重启清除了 /tmp 原日志，明确标为原日志已失，未重造，也未用最终运行覆盖。冻结候选原件完整。
- 本地 uv offline 因缺锁定 Ruff 缓存退出 1；Mac uv 版本请求在 120 秒超时；直接 wheel 读取在 durable 180 秒截止处 exit124；首次 curl 45 秒收到 975805 字节，exit28。均未执行格式器。随后对同一锁定 wheel 的八个有界 Range 请求完成校验。
- 最终源首次 Mac 运行 42/43：既有 test_shell_preserves_test_targets_and_strict_lint_arguments 比较 /var 与 /private/var 临时路径字符串失败。原失败日志和源哈希保留。未修改测试或生产逻辑，使用任务独有 canonical TMPDIR 后，同一源 43/43 通过。

## 新 CI 身份与后续边界

新 pull_request run：Architecture 53012069978，blocking-ci 53012069992，v8-canary 53012070040。发布回读时均 queued；本地通过不等于这些远端运行通过。PR API 新 head=be599e560…、base=d532d363…、merge 候选 a18ac665e7c967f98a5425a2232b8dbdcc64b2b6。后续基线漂移与远端原生运行资格仍须各自通过真实门。

## 包内容

包含冻结审阅候选、原七文件三方原件、最终源码及14个测试依赖、最终/失败运行实际日志、formatter 身份/Range 回执/命令日志、完整树组合输入与程序、正常 CAS 请求及回读、历史失败原件和已失日志索引。未重复包含 Ruff wheel、提取的大二进制、原始 Range 数据和临时测试 Git 对象；它们仍保存在 Mac 原目录，身份见清单。Git 发布只含审阅源码，不含此私有证据包。

