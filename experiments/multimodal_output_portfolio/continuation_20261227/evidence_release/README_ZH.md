# 完整实验原件与恢复

完整发布：[ndu-output-portfolio-evidence-20261227-84ab](https://github.com/TrillionniumFoundation/hepta-private-ci/releases/tag/ndu-output-portfolio-evidence-20261227-84ab)。当前清单19件、178,403,287字节，包含9份完整配对评价ZIP、3份R4训练ZIP、3份原R2候选JSON、F32转移逐行NPZ、HIA完整measurement/cost JSON和R5原始ZIP。每件均核对真实asset ID、字节数、SHA256、服务端digest，并完成整文件下载回读。

仓库继续使用原512,000字节blob门槛。四个本轮新增超限结果从当前分支工作树改为相邻的 `.asset.json` 指引；历史提交原件和冻结实验引用保持可取。这里使用正常完整release资产，不修改门槛、不把大原件拆成多个Git文件，也不重写历史。

## 恢复命令

从仓库根目录执行：

```bash
python experiments/multimodal_output_portfolio/continuation_20261227/evidence_release/fetch_evidence_assets.py \
  --manifest experiments/multimodal_output_portfolio/continuation_20261227/evidence_release/COMPLETE_EVIDENCE_RELEASE.json \
  --destination .
```

只恢复一个原件时，追加 `--asset r2_seed2207_CANDIDATES.json` 等清单中的精确名称。工具逐块下载，校验完整长度和SHA256后才原子创建目的文件；已存在且匹配的文件直接复核，已存在但不匹配的文件保留并报错。ZIP保持原始完整字节，不自动执行或解压。

固定结果工作目录中的旧脚本若需要 `CANDIDATES.json` 或 `SHADOW_TRANSFER_ROWS.npz`，先执行上述恢复命令。它会按清单写回原逻辑路径；相邻 `.asset.json` 不是科学数据的替代内容。

R5的全部156解、2096条真实路径、134144个像素、完整输出数组与逐行流保存在R5原ZIP中。`SOLUTIONS.json`原件535,480字节，未直接新增为Git blob。解压后使用原始 `result/FILE_MANIFEST.json` 核对其完整成员。

## 验证与边界

`MATERIALIZER_QUALIFICATION.json`记录17组合成边界核验，包括截断、超长、同长错误内容、已有文件冲突、目录穿越、符号链接和并发目的文件出现。所有失败均保留已有文件；临时下载文件只在验证成功后采用。

`PUBLIC_MATERIALIZER_SMOKE_PUBLIC.json`记录实际无HTTP凭据的公开下载：在全新工作目录恢复967,970字节的seed2207原JSON，返回码0，完整SHA256相符。实际smoke用单资产清单 `SMOKE_MANIFEST.json`；最终19项清单还包含其余资产和来源元数据，整个JSON并不相同。`SMOKE_FINAL_ASSET_BINDING_COMPARISON.json`核对两者在该资产的name/id/bytes/SHA/URL/restore_path六字段完全一致。

`COMPLETE_EVIDENCE_RELEASE.json`与发布后GitHub metadata原件给出所有URL、asset ID及摘要。已公开的研究原件不依赖Colab临时磁盘或运行中的会话。普通SHA核对用于内容身份和传输完整性；它不扩大实验的统计范围或理论结论。
