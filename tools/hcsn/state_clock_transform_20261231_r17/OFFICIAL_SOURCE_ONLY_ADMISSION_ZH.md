# R17纯源码正式Colab准入事实

这是当前已安装HeptaRuntime源的只读接口核对，未对R17做plan、预留或execute。根的首轮源尚未运行。

完整读取resource_profiles.py（14926B，SHA256 c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa），另以有界rg读取同一v24-cpu600-current-contract-282018-v2发布目录的base/adoption源相关准入段。不是拿旧成功运行推测当前接口，也不是完整审计该运行器。

## 匹配入口

纯明文源、无外部普通输入，应使用public-ml-600s-work1g-art32m-v1，不声明private-input-manifest或任何private protocol标志。该public合同支持显式Colab及1..600范围内整数timeout，所以可用120秒；600是profile上限，不能误记作任务必须运行600秒。

```text
hepta-compute plan --provider colab --account <fresh-ready> --accelerator cpu --timeout 120 --request-id <new-unique-id> --source <absolute-plain-source> --colab-resource-profile public-ml-600s-work1g-art32m-v1 --artifact <each-own-artifact>
```

源码必须为UTF-8且不超过262144B。用户artifact最多32个，stdout/stderr为保留名。无private输入的此路径不会追加两个private attestation，因此按真实用户清单收集，不造输入换profile。

## 资源和归档边界

| 项目 | 当前正式public合同 |
|---|---|
| timeout | 整数1..600秒 |
| 命名artifact总字节 | 32MiB |
| 输出字节上限 | 8MiB |
| 工作区单文件 | 1GiB |
| AS/CPU/科学时钟 | 此profile未提供根提议的256MiB/75,80秒/60秒保证，须由冻结任务源码设置、读回和计时 |

根已确认计划为科学原件总≤30MiB，12ZIP合计≤31MiB，所有小收据加入后严格<32MiB；12×3MiB只是每卷门，不能把36MiB当可通过的总预算。实际stdout与post-ZIP记录也应完整保留，并与archive原件分开。

单进程AS256MiB和120秒总监督只说明该自有进程的实际约束，不是整个Colab runtime、控制kernel或路由进程的总内存。选择CPU、计时起点、signal/退出、源前后校验、产物包含关系需由后续冻结源和真实收据证明。

本静读不保证容量。正式执行前仍须fresh评价/计划并协调账号；qiqian当前金融原请求、sunfo R14 UNKNOWN、tomas旧UNKNOWN不可因库存读数0就接管。只有权威释放后才交接。任何新提交UNKNOWN只恢复原身份。
