# QP V2/V3 原件档案补齐

`qp_results_v2_v3/QP_V2_V3_COMPLETE.private.tar.xz` 已补齐到本研究目录。该文件为 2,546,836 B，SHA256 为 `17af112b612cc4f844330a4ba87a827ecc462bc84b264912821531cfc2c171f8`，Git blob 为 `2f6094e9b5204654f5003fd07dfbf255fefddb31`。

档案内 `ARCHIVE_MANIFEST.json` 列出 1,138 个原文件，总原始字节 12,315,092。它包含已实际执行的 V2/V3 源码、协议、审核、所有结果和 V3 每轮参数、全部 177 世界的完整两法则策略评价/PMF、根约束消融、常数与对偶排除、控制资格失败和成功，以及固定输入与复现材料闭包。未保存的 V2 最终失败 δ 仍明确缺失，不虚构恢复。大型 H49 / 图缓存可从保留世界、源代码和父模型重建；档案 manifest 写明这些省略及其身份。

194 个 gzip 文件采用可逆解压后合并压缩，其他文件原样封装。`restore_qp_archive_v1.py` 默认逐文件验证；指定 `--restore-to` 可恢复全部原字节。任何压缩器差异都必须通过原文件 SHA，不能以内容近似取代身份。ROG 已验证全部原件，独立本地 Python 3.12.16 / zlib 1.4 又逐文件通过全部校验，耗时 2.1573 CPU 秒 / 2.1778 wall 秒；没有新增模型前向、训练或世界。

```bash
python restore_qp_archive_v1.py qp_results_v2_v3/QP_V2_V3_COMPLETE.private.tar.xz
python restore_qp_archive_v1.py qp_results_v2_v3/QP_V2_V3_COMPLETE.private.tar.xz --restore-to ./qp_originals
```

本补件不修改 V3 已选定的 `target_012`、历史结果或用于确认的数据边界。临时 functions runtime 重置及工作区满盘均只影响控制回执或重复传输缓存；完整原件保留在 ROG，并已使用固定文件版本分块取回、整体哈希核对。原打包进程的生命周期仍记为未知，不能把完整档案验证冒充该进程的 authoritative 终态。V2 与 V3 科学 epoch 的独立进程成功回执不受此限制。
