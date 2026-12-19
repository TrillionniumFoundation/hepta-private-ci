# 2026-12-19 审计证据索引

本目录基于主线 `45f4d808197b04a6a68ba4b2ac3d6f0c80944573` 和 HCSN
研究基线 `d6bb277d16ff65ca9af6e193a53b8b6387b49552`。本轮新增研究和实际
实验在独立研究分支发布，不将主线、历史实验和新执行混为同一完成状态。

## 全仓定位和产品接线

- [REPOSITORY_AUDIT_ZH.md](REPOSITORY_AUDIT_ZH.md)：全部 12,595 个主线 blob 的
  内容身份核对、HCSN 定向语义审阅和产品调用链。内容扫描不等于对 348 万行逐行审计。
- [main_inventory_20261219.compact.json.gz](main_inventory_20261219.compact.json.gz)：
  完整文件身份清单，469,481 bytes，SHA256
  `a7e119f8f8bf27c4cd9a716e2a6c6f7880743756096377c1ff6f3c034c7bc228`。
- [native_recheck_20261219.json](native_recheck_20261219.json)、
  [cloud_recheck_20261219.json](cloud_recheck_20261219.json)、
  [factorized_recheck_20261219.json](factorized_recheck_20261219.json)：
  本轮对已保存 HIA/T4 原始证据的重新检查；没有重做这些历史训练或硬件实验。
- [har_recovered/README_ZH.md](har_recovered/README_ZH.md)：原 HAR 作业只读回收
  状态，以及已保存资格归档和旧 V1 失败归档的独立解包检查。

## 标签驱动直接更新的首轮失败

- [INVERSE_TARGET_V1_FAILURE_ZH.md](INVERSE_TARGET_V1_FAILURE_ZH.md)：冻结 V1 的
  JSON 序列化缺陷、保留的部分结果和修复边界。
- [inverse_target_execution.json](inverse_target_execution.json)：原执行记录。
- [inverse_target_run_v1.tar.gz](inverse_target_run_v1.tar.gz)：V1 的全部 32 个原始
  文件，未修补原始 JSON/NPZ。归档 3,487,036 bytes，SHA256
  `15910ad85e7c138a9ff332d99950e44c445873b20d6e5a2d591c93cb77b12e0d`。
  其原始成员总长 9,989,320 bytes，路径均以 `run_v1/` 开头。

使用 Python `gzip` / `json` 可直接读取清单。验证归档 SHA256 后，应在全新目录
解包 V1，保留其中的失败状态和不完整文件；不得覆盖后续版本。归档保留的是
失败现场，不应以一个成功的后续版本替换它。后续 V2 的源和协议先在
`ff7e1d11a7bf8e9d0ab29d4f1115f286ee74fecb` 发布，再开始新的执行。

本轮数学和学习算法的进一步结果各有独立源、协议、完整失败记录及结果说明。
任何局部面板通过均按其声明的数值域解读，不能替代全模态任务质量和训练成本比较。
