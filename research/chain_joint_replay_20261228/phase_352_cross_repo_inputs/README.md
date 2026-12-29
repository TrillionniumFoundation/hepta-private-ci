# 六个 Chain 修订与 Hepta 锁定输入的逐层比对

[已验证] 以私仓 5506ccfa10e85f29f8c3a99cb69a6f62df0566db 的树 f69b28c8 为准。Bazel 的 lockFileVersion 为 28。Cargo.lock 有 1,533 条 package 记录，Linux 目标离线解析得到 1,403 个包。codex-hepta-fleet 直接依赖 trnm-protocol 和 trnm-release-bundle，后者还引入 trnm-crypto-primitives。两种锁中都记录了相同的三个来源，rev 与解析版本一致，均为 878b8f9b。MODULE.bazel 的额外输入和补丁提供了协议编译时读取的 config/pon/work-profile-v1.json。

[已验证] 对三个 crate 的完整目录加入上述配置、工作空间 Cargo.toml 和 Cargo.lock，共 153 文件、3,728,394 字节。ROG 的 Cargo 实体副本和另一台机器 23df6c2f 的副本分别对照 Git 路径、模式和对象，得到逐字节一致的 physical.json，SHA-256 为 b6090033a3cdb2861b67776f9a7e3ed8362a67827b687ab611026cfa813aaab8。旧归档 HEAD 无法解析，保留失败记录。仅另行复核该归档 153 个实体文件，不用它证明旧提交身份。

[已验证] 用文件记录重建三个目录对象，并从六个固定提交的根目录沿 28 个唯一 Git 树对象查证。878b8f9b、00c9be7e、23df6c2f、4596a61b、b1caebb1 这五个修订的上述输入全部相同。660e56dd 主线只有 trnm-crypto-primitives 的目录对象不同。这里只确认对象身份。

[未解决 / 纯概念] 目录等价不保证工具链、特性集合、补丁、测试外部输入、最终程序或运行结果等价。不同候选的构建通过记录仍单列。此检查不能替代双锁同版原生构建或普通请求真实采用。

## 复核

~~~sh
sha256sum -c SHA256SUMS
python3 -IB verify.py | cmp - verified.json
python3 -IBO verify.py | cmp - verified.json
~~~

verify.py 复建树和包含关系，根目录对象由 GitHub 提交记录固定。要单独核查实际文件，可在两份固定 Git 工作区使用 collect.py，分别传入工作区路径、完整提交号和一个不存在的输出文件名。重新生成的结果应与 physical.json 完全一致。工作目录及路径参数由复核者指定。