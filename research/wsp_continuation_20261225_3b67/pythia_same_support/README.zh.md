# Pythia-14M：冻结同支持直接编辑与 BP 对照

固定六任务机制实验已完成，6/6 均执行。TP0 两个阈值、TP0+、反向及匹配范数随机控制的目标成功均为 0/6；同支持 BP 为 1/6。对应 held-out prefix 命中为 0/24 和 4/24。24 个 prefix 是六任务内的重复测量，不能视为 24 个独立实验单位。dev 规则在 test 读取之前冻结，最终选择 5 个 original 和 1 个 BP。完整结果、成本和界限见 [REPORT.zh.md](REPORT.zh.md)。

## 固定身份和运行合同

- 上游实现：`aip-hd-research/wsp_for_ke` commit `db1e0a38b067c41389243eae8ba3b708300ddb5d`；[SOURCE_AUDIT.md](SOURCE_AUDIT.md) 是原准备阶段审计，保留当时尚未执行的状态与上游数据缺口。
- 模型：`EleutherAI/pythia-14m`，精确 revision `cf967c0a9a04383db6f7b1108d86b2962634b4ac`。官方 LFS/Git blob 身份已独立核验，六个模型文件与实际 run receipt 一致。
- 原样执行的 [SOURCE.py](SOURCE.py) SHA256 为 `4f81c1869edb1d15695162913f6d7522cf6bd5067eed7be1b6dd6284380d706d`。它是冻结 cloud entry；从独立 cwd 运行 `python SOURCE.py`，没有实验 CLI 参数。它嵌入上游源码和固定协议；审计文档中的早期 job CLI 示例不是本次运行命令。
- 全部非 original 方法编辑同一神经元的 257 个坐标。BP 从原参数开始，固定 Adam 32 步、lr 0.05、负例 KL 权重 1；没有根据此次结果调整源、模型、任务、参数或追加科学运行。相同支持不表示相同范数、FLOPs、样本或优化预算。
- 实测环境：Python 3.11.15、Torch 2.9.1+cpu、NumPy 2.3.5、Transformers 4.57.1、Hub 0.36.0、tokenizers 0.22.1、safetensors 0.5.2；CPU，2 线程。环境与模型预热成本单列，科学体约 33.282 秒。

本实验是独立 counterfactual next-token 机制复现；缺失论文冻结数据所对应的原表格没有被替代或宣称重现。它不是事实准确率、广泛语言能力、完整 Hepta NDU 或生产模型收益的验收。该结果不支持在这组六任务中用所测直接编辑替代 BP，也不构成关于所有 Weight-Space Programming 方法的普遍否定。

## 证据与私有归档

本目录保存冻结源码、未改写的上游 MIT [UPSTREAM_LICENSE](UPSTREAM_LICENSE)、报告、汇总、离线审计、对照 CSV，以及六个原始 JSON：`source_receipt.json`、`model_receipt.json`、`fixture.json`、`protocol.json`、`results.json`、`patch_manifest.json`。这六个 JSON 按原 UTF-8 字节保存，没有重新序列化或重排；[PUBLICATION_FILES.json](PUBLICATION_FILES.json) 绑定发布字节。

完整 `patches.npz`、原 `artifacts.json`、环境安装失败日志、主机进程日志、依赖锁和包校验记录保存在私有交付，未在本目录发布。原 `artifacts.json` 含主机绝对路径，故保留在原私有归档中。

| 私有归档 | SHA256 | 内容 |
| --- | --- | --- |
| `SCIENTIFIC_OUTPUTS.zip` | `8ef8a209d22299bf7190f351b992c212a0884612a421eb578376ffe2b1260491` | 八项完整科学输出及运行 wrapper receipts |
| `EVIDENCE_BUNDLE_v1.zip` | `591e242e9d8a778396da866f173ec8195523161d3eb767104cdf644204cf8eaa` | 67 个文件及归档清单，含冻结源、真实依赖、模型身份和准备/执行证据 |

完整原始 `results.json` SHA256：`2a00eb1251482135351e671ed418447beaa1fdc5047ae294a719d72a14be3b5d`。独立离线审计核对了 36 个补丁的索引、支持、原值、数据类型和有限性；支持之外不变和全模型回滚精确性是冻结运行中的逐参数检查报告，不被包装成另一场独立执行。
