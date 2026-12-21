# F44 code-mode-host：固定 9b849 的受支持 V8 预编译路线

## 结论

原锁定 v8=150.4.0、x86_64-unknown-linux-gnu 和 v8_enable_sandbox 可以保持。仓库明确支持从 openai/codex 的 rusty-v8-v150.4.0 发布取成对 archive/binding 并校验两项 SHA256，再以原 RUSTY_V8_ARCHIVE / RUSTY_V8_SRC_BINDING_PATH 交 Cargo。ROOT 报告的默认 upstream 下载404不要求修改版本、目标、feature或权限。

本审阅只证明固定源码规定的支持路线。公开 web 工具未能读取该 release 或 manifest；它没有返回可用于判定资产不存在的HTTP状态。本文没有接收 Linux 发布资产、没有可宣称已验过的两个产物摘要，也没有执行 helper 或构建。真实可下载性、完整字节和摘要验收由 ROOT 正常运行保留。

## 原文与数值身份

- third_party/v8/README.md，Git21adf3899d8dd5c5d6d65e7bf40ff977f929f0c9，1–23、48–116：本地Cargo默认upstream；CI/package用项目发布的archive与binding。不可跨crate版本混用。不用RUSTY_V8_MIRROR，因为上游tag布局是v<version>，项目是rusty-v8-v<version>。
- codex-rs/Cargo.toml，Git7dce4790c11fdbfdf8ab858e47c93ab71f06c9f8，第571行固定=150.4.0。Cargo.lock Gitf6e76802cbc4c30923a7324a28086d9860588155，17296–17311固定同一crate及crate包checksum42a978ff11f15b24e5c05a7123cf2b68f41e763546699781a924ef4e2cf43a49。该值是crate源码包摘要，不是Linux静态archive或binding摘要。
- code-mode-host/Cargo.toml Git685397aadfa0a681dcad1b2f84f3b9ae8964186a 第24行依赖code-mode-runtime；runtime/Cargo.toml Gite3708b657ebd5e05a289acffea1dccb2061db4fd 第24行显式v8_enable_sandbox。不能换非sandbox同版本文件去消除404。
- 仓根 .cargo/config.toml Git997a73ad9294548674ff7c9dd8f2b0fb8e38c00f 与 codex-rs/.cargo/config.toml Git8a6f2c11ee7afbb11f7033ef3390fb1c57b4cd44 全文没有Linux V8发布覆盖；单纯cargo build仍走默认路径符合这些原件。
- third_party/v8/rusty_v8_150_4_0.sha256 Git628ae7a9ac94eee0e0dd66c927964a0ad06544d7 全2行只列Windows MSVC archive，不可作为Linux配对摘要。

## 正常入口、import闭包和副作用

原 scripts/hepta_ci_v8.py Git ec37399ea946a839e6161f3076eff3c291b52091 全58行先核 CODEX_REPO_ROOT 下锁文件存在，configure_v8 才导入 codex_package.targets 和 codex_package.v8。完整 import 本地闭包是：

| 路径 | Git blob | 内容/职责 |
| --- | --- | --- |
| scripts/codex_package/__init__.py | bf8a68ab7816022154af77f91000b647898e5729 |61字节，仅package docstring |
| scripts/codex_package/targets.py | 9c1fa10145849751152a3aed7d03f56c8daafe33 |4775字节，CODEX_REPO_ROOT与固定TargetSpec；GNU host受支持 |
| scripts/codex_package/v8.py | 66ecb6351e870a44c9a2d1694ad3eb0dc32365a2 |5665字节，版本解析、原发布URL、下载和严格两文件SHA校验 |

helper实际运行rustc -vV（60秒timeout）选host，不调用package default_target。后者Linux默认musl，因此不得通过该默认值替代ROOT的GNU目标。resolver从同一Cargo.lock要求唯一v8版本；默认cache为tempfile.gettempdir()/codex-package。ROOT选新的任务专属TMPDIR可隔离缓存，保留用户HOME。helper会进行网络下载/本地cache写入并在完全校验返回值后append两项GITHUB_ENV；它不是纯只读元数据动作。ROOT已明确负责这一正常依赖准备。

注意原resolver的早退语义：V8_FROM_SOURCE为true/1/yes，或两个override已同时存在时返回空map；后者不会重新核原值。仅一项override则报错。ROOT应沿原合同核自己已知环境，不把空返回当作新下载/校验通过，不自行混用未知旧pair。

## 精确资产与校验

release base为 https://github.com/openai/codex/releases/download/rusty-v8-v150.4.0 。必须取得：

1. librusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.a.gz
2. src_binding_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.rs
3. rusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.sha256

package resolver 51–87、106–161 行下载manifest，要求恰两个entry、恰上述两个名字、64位小写hex，再逐完整文件SHA验证，失败删除坏cache并报错。setup action Git449ab653fd10c07a8a2453b6efe095205157a8ee 15–54 行同样取这三个资产，处理旧Windows manifest的CRLF并校验后写环境。现有发布workflow最后允许amend覆盖release文件，因此只记录tag和URL不等同冻结产物；ROOT须保存自己实际读取manifest与两产物的具体摘要/字节和原失败记录。

发布源 .github/workflows/rusty-v8-release.yml Git4e79880fb5a4bb348216bb43d3b36c10e52d42eb 全487行：矩阵包括原GNU sandbox pair；以Bazel原目标与rusty-v8-upstream-libcxx配置构建，stage后Cargo smoke、upload、release。stage脚本 .github/scripts/rusty_v8_bazel.py Git6150aff5af12120afad7767cf992157444523523 全411行，215–257按相同pair产生gzip和binding的两个SHA。读取这些代码并未启动Bazel、发布流程或新的source build。

## 已有真实 CI 调用点

三处均重新按固定9b849 blob读取，而非把默认branch搜索摘要当固定证明：

| 原workflow | Git | 实际调用上下文 |
| --- | --- | --- |
| .github/workflows/blocking-ci.yml | a37c11e515baeaf8f10ca149d7244e471c8a23ea |183–187，CODEX_REPO_ROOT=github.workspace、PYTHONPATH=scripts，然后python3 scripts/hepta_ci_v8.py；之后进入原affected owner/reverse consumer测试 |
| .github/workflows/hepta-gap-agentd-process.yml | 18a6d4e1108482653ff7560d9e64d91649e41236 |121–126，同环境与helper；随后原just library/lifecycle门 |
| .github/workflows/hepta-consolidated-source.yml | c7d7e7acbec213f2380ca2457737bf2e8aae9087 |108–113以及382–388，同helper在原workspace/affected-package测试前运行 |

这些CI相邻环境安装/权限设置不随本建议移植。ROOT只复用已有依赖helper和配对校验，原目标、feature、Rust工具链、资源限制、测试阈值、retry及原just入口保持。构建成功仍要由实际compiler-artifact与完整测试日志确认，不能用resolver成功代替code-mode-host可运行，也不能把它解释为原全部172项失败已被归因。

## 交付范围

18个原件549638字节正常完整取回；其中13个全文读，5个仅明确上下文范围，21条实际范围记录。纯metadata117项核验源/切片身份，额外全仓coverage信用0。所有内容Git-only，未本地物化。B48原50文件计划与已读9文件12段已封暂停状态，后续从b48r013继续。F44原Linux完整依赖包 DEL cf23bddaca088f3c731247a577deed262195dc74 保持原字；本件是其V8准备路径补充，不替换原失败或提前填写成功。
