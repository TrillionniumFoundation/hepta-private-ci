# 固定有限总体的实际结果与完整归档

源代码、候选、分布、样本量和停止规则在提交 `f23efb9140a6bb7c87e3612232af8a63ee04fe69` 固定后，才开始这一次抽样和模型执行。主进程正常退出，无重试、补样、命中后停止或候选重拟合。

5092次有放回抽样覆盖5055个不同位置，保留37次重复。固定33中心支撑的命中数为0；全部5092行复用父 logits，对50304个词表项逐位相等。独立整数几何审核完整检查168036个 hidden–中心组合，全部严格在v2扩大支撑之外，0项未决；15389项审核全部通过。

在预先声明的独立均匀抽样、固定运行函数及v2算术/模型前提下，固定有限语料分布的支持概率95%单侧上界为显示值0.0005881483149504386，精确设计保证不超过1/1700。结合固定候选的G=17，期望正NLL改变量和绝对NLL改变量上界均不超过0.01。这是指定有限总体的风险结果；候选支持范围稀少也会限制同一分布上的平均收益。新语料、变化后的中心/半径、在线更新及全模型训练仍需各自的证据。

## 成本与实际执行

5092次backbone和head调用、651776个处理token；0次梯度、候选拟合或参数写入。科学执行窗口墙时37.249009138秒、CPU69.027946184秒，字段应用占0.424083686秒墙时；监督进程历时38.254秒。77个参数张量、输入文件以及训练/梯度元数据前后保持一致。独立审核核心另耗2.644746183秒墙时、2.598662431秒CPU，0次模型、语料或采样调用。计时边界分别见原结果，不能将其合并解释为网络传输或完整研究耗时。

## 复核文件

`run_v1/RESULTS.json`、`PROCESS.json`和完整stdout/stderr可直接阅读。`EVIDENCE.zip`保存完整 `OBSERVATIONS.npz`、`ROWS.jsonl`、`SAMPLES.json`、原RESULTS以及冻结源码；压缩仅用于传输，数据没有截断。完整独立审核以 `../audit/population_iid_review_v1/run_v1/REVIEW.json.gz` 保存，解压字节与审核原件相同。哈希和大小见 `PUBLIC_EVIDENCE.json`，独立源码和短评见对应audit目录。

在本目录可用Python标准库解包：

```python
from pathlib import Path
import gzip
import zipfile

base = Path.cwd()
with zipfile.ZipFile(base / "EVIDENCE.zip") as archive:
    archive.extractall(base)
audit = base.parent / "audit/population_iid_review_v1/run_v1"
(audit / "REVIEW.json").write_bytes(
    gzip.decompress((audit / "REVIEW.json.gz").read_bytes())
)
```

原始RNG独立性及运行时观测的取得过程不能由保存结果本身证明；预注册源码、执行身份和独立几何审核提供各自范围的依据。既有标量/固定head失败与HIA负性能结果均保留在原目录。
