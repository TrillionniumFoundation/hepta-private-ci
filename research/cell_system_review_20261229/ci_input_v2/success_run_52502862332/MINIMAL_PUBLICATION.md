# CI run 52502862332：最小发布集合

仅需发布四个文件：原 `hcsn-numerical-results.zip`、原 `JOB.log`、`INDEX.json` 和本说明。无需展开 SUMMARY，也无需发布各节的独立 gzip 或原始 JSON 副本。先前提供的完整交接及压缩对象仍可取，但不属于这个最小集合。

- 固定 head：`d1d04825be0e59d52fe8798b8df69d61c6bfab30`；job `162428927639`；artifact `18135484145`。
- 原 ZIP：380796 bytes；Git blob `03677ce26dc26f0175a0ff2c14e08ed5e0a9962a`；SHA256 `0f0ec07b93c3a2f394482d8274f9d62c7110ff1d19e10aa0ea9ede8b8d18ff1d`。全部 24 个 member 的原字节和八节结果都在 ZIP 内。
- 原 JOB.log：30277 bytes；Git blob `6db17488f580fc08632fa2d15421af7ffe933108`；SHA256 `47e6fe27ff0fd92a8de2f19ae75664c9b11a361359d487b836df2bcc2d935a5a`。
- INDEX.json：Git blob `11ea300568bf7f56e6035ca62711bdd4fa8bf392`；SHA256 `a2dc8887a144edb83c6532588345e84da5c131f8bccf189c07850732b53b0d28`；7711 bytes。包含四文件发布方式、八节到 ZIP member 的映射，以及全部 24 个 member 的 SHA256/大小。

已有 CI 结果为八节通过、输入回归 8/8、39/39 必需输入身份一致；wrapper 用时 13.084536373999995 秒。所有数值取自既有 CI，本次只读取和包装，没有模型或资格重跑。资格限定该固定源；原域外 profile 和 readout 质量拒绝保持不变。

ZIP 中 SUMMARY.json 的准确大小为 1658663 bytes，SHA256 `eeba871d450304983936775653243d412af7d950d92d49e963b1ec5a8139268b`。本地 `raw/SUMMARY.json` 是 ENOSPC 后的空/不完整文件，明确排除。需要检查时在内存读 ZIP member，或流式解压，不依赖本地 raw 目录。

没有源码、commit 或 ref 更新；根任务负责最终发布。
