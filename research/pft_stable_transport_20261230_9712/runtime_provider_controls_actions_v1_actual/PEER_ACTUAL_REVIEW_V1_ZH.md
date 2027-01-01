# Provider 八组合成控制：已保存实际记录独立复核 V1

## 结论与范围

对 Actions run **53134825064**、job **164539214384** 的完整保存记录进行独立只读核验，**1023/1023** 元数据、原字节及独立字面预期检查通过，无必须修改原结果的发现。固定八组全部通过，四次 synthetic body 调用和一次 InterfaceDouble 调用与冻结控件一致。完整 raw、回执、源身份及成本链成立。

本次得到的是有限合成用例下的 Runtime Provider 接口、完整输出保全、合成 76 项状态恢复和真实 Session/ArtifactStore 接线证据。真实 checkpoint/loader、真实 gate、模型质量、生产 adoption、跨环境数值一致性仍未在本次控制中执行。没有导入产品源码，没有重跑控制、模型、安装或原供给。未打开 PRIVATE_DOWNLOAD_CONFIG.json。

原 source-only 文件中的零执行声明仍是准备阶段历史，不就地改写。本目录原件不动，新增独立 peer 文件交 Root 发布。

## 读取与原件身份

固定 commit：d816fd1a8a48a0c858070b8f39deaec61b776b80。仓库 TrillionniumFoundation/hepta-private-ci 为公开仓库，不能因名称声称私有。保存的 Actions 元数据给出 run/job completed-success；失败下载前缀上传步骤 skipped，因无失败前缀，不是跳过控制组。

| 原件 | bytes | SHA256 |
|---|---:|---|
| Raw ZIP | 1,665,585 | 0e76074d4c93926ab6f5da8f479a1e8a55700ff91dbc5e5b9b7ff7407886e0f8 |
| Delivery ZIP | 79,842 | b31a0cd9d5eb3521882e8629e7e118231e49bb4cf7bd0cb130ad583154eef34b |
| RUN_RECEIPT.json | 37,005 | 17ea14c49e7cfcdae9a466645ba10b60f62775b8e7ae986f91eb6c6d98c3ca55 |
| QUALIFICATION_EXEC_INTENT.json | 2,491 | a35d2dc84151162a9db8846b4fb08b616775c1f54b9ba8d629f581fcd5391e7e |
| OWNER_RESULT_V1.json | 24,832 | 1867c92d615b7fd3e110c46955d105396599fd1e92ccab9a3241e5958285269c |
| CONTROLS.json | 121,241 | 61c6aea5b4fdd7777da7bc9a7bed71acc054df983a7c68e98f41059b9148287b |
| DELIVERY_SEAL.json | 14,472 | 5ed849fb79c1252873bcac7cae790d96231e7ba2d0757ba2e4290d95e0038be8 |

完整读取两 ZIP 全部 **33+4** 成员，独立核本体 SHA、每件 CRC、解压内容与本地原件全部字节；读取各回执、全部八组结果、A/B/installed 原始 stdout、acquisition/source-extract manifest。控件全文 19,051 B，SHA 1f88bbe27d35596f73b10430d706e319304609af894963be602a0a60128e8da0。对原 Provider 35 件只读副本逐件核身份；没有执行其中函数。

### 33 成员与唯一链接

seal 的 32 普通文件加一个 synthetic_link，精确对应 raw ZIP 的 33 路径。普通文件合计 1,659,232 B。唯一 qualification/controls/link.bin 在原控制目录指向 bound.bin；上传中解引用为相同 21 B 的 TEST_ONLY_BOUND_BYTES。原 owner inventory 保留 symlink 类型及目标文本，seal 明确不宣称上传表示保留原链接。因此 raw ZIP payload 比普通文件总量多 21 B，属于已声明的运输表示，不是未登记科学文件。

三件 delivery 重复原件与 raw 中 RUN_RECEIPT、EXEC_INTENT、OWNER_RESULT 逐字一致。qualification/stdout.raw 与 CONTROLS.json 也逐字一致，均 121,241 B；stderr.raw 为零，EOF/complete=true，truncated=false、write_error=null。1,585 B qualification-owner.stdout 是带完整报告 pin 的摘要投影，并非另一份完整 owner 编码；其 child、dispatch、status、streams、errors、source_prepost_complete 全部相同。

seal 的 retention_complete_before_actual_upload=false 是正确的事前口径。后续成功上传元数据和完整两 ZIP 才闭合收取状态，不能把事前字段改为虚构的未来完成。

## 源与供给身份

- **43 源**：供给 before、after 和资格后 final seal 的全部 bytes/SHA 与 prepared freeze 一致。
- **35 原 Provider 文件**：owner 前后 bytes/SHA 及保存的 inode/device/mtime/ctime 一致；独立核与原 Git 只读副本全部对应。
- **18 worker Python**：子控件 source_snapshot 前后 SHA 一致，匹配 43 源对应子集；另读 21,824 B 固定 profile，控件本身 SHA 也未变化。

原 Provider tree 为 7f89ba18868823880b93212753cb3ba079bcba95；完整供给 prepared tree 为 af51d40253fe05afa612b7fc9a5cb7998bc03ca8。owner 31,803 B/SHA 9bd137ef19ebd18162834d486d092b6d39529e8e8d9d2158c10e39ecf7fab769。解释器前后 17,752 B/SHA 5d782b88e6d48cc376d3e4b890539876ccaf7235acb1a265b7880ba471432cba。

实际版本 CPython3.13.18、x86_64/little-endian、NumPy2.4.6、Torch2.14.1+cpu、Transformers5.24.1、safetensors0.8.0、tokenizers0.23.3，torch threads=1；不是本地 Python3.12 降级运行。

固定 **39 wheels+1官方 Python 源 tar**，没有模型资产。A 为 40 GET/40 HTTP open/0 redirect，返回 275,954,956 B；所有对象写入、SHA、fsync、promote 完成。acquisition、B前后和安装后40项都匹配原锁。B无额外下载，保留5275项解包 manifest、110,404,898 B 及零links。此次 Python 来自 setup-python 已固定 action/manifest 的二进制；不能说原 tar 在本任务编译出了运行解释器。

B的8个root-METADATA、12个requirements、12个tags控件均通过，属于供给边界，不混入八组Provider数量。39个wheel根层METADATA唯一、版本与metadata SHA和installed一致；pip根层为 pip-26.2.2.dist-info/METADATA。三份GPT-NeoX class源检查通过，但真实checkpoint alias/loader未调用。

本次独立核的是已保存身份链；原wheel/tar完整body、安装venv没有重新下载。installed明确没有穷尽哈希全部RECORD目标文件。setup-python发布二进制官方release digest也未另行取得。元数据成功不能被写成整个依赖树的重新构建证明。

## same-PID 与一次资格

六供给子过程顺序为 A、B、venv、install、pip_check、installed，各有唯一正常wait4、exit0、owned_tree_empty=true、完整费用、UNKNOWN=false、无cleanup errors。

其后 EXEC_INTENT 固定PID **2450**，附owner、解释器、Provider freeze、supply receipt身份。attempted=false/returned=false是写盘时的pre-exec intent，不是资格未执行终态。后续OWNER_RESULT的owner_runtime.pid也是2450，表明同PID image实际进入；它只创建PID **2482**，fork_attempted=1、fork_returned=1、one_child_created=true。

资格child REAPED/exit0、未晚观察、未kill，完整管道EOF。没有UNKNOWN或资格重试。这个成功路径不能替代no-handle、超时、SIGKILL或进程崩溃的实际控制。

## 八组结果交叉核

| 组 | 保存证据 |
|---|---|
| RequestBudget | attempted4，admitted/invoked/returned/validated各1；四类positions各2。generation、bool token、position cap、request cap固定拒绝码一致。 |
| durable merge | binding/generation及计数最大值一致；不同binding、非法计数序、bool计数拒绝。poison保留有原控件断言，不称真实崩溃恢复。 |
| fixed read/symlink | 两次返回42 B，一次validated；错误SHA与symlink分别拒绝。 |
| raw ArtifactStore | 50304个1.0的完整little-endian F32，201216 B；实际payload、descriptor、hash、dtype/shape/generation一致，非法扩展名拒绝。 |
| one body/full head | 两输出[1,2,50304]、[1,1,50304]，route分别1/0；独立字面字节hash核最后logits、before/selected/restored全部76项。 |
| 故障与恢复 | after_body为head0/0、route null；corrupt_aux为head1/0、route1。aux.0仅selected阶段改变，finish恢复；四条轨迹均all_76_restored且无cleanup错误。 |
| strict copy | 仅唯一embed_out→lm_head rename，空roster/错误key拒绝；real_checkpoint_admission=false。 |
| Session接线 | 真实Session/ArtifactStore加InterfaceDouble一次；context enter/exit各1，probe和generation receipt均在持有期间写入；fixed_pythia_loader_exercised=false。 |

四次body对应两次成功和两次故障；TestRouter只作三次合成route，实际gate查询仍0。合成76项由embedding、完整lm_head和74辅助标量组成，不冒称真实Pythia76参数。对状态/最后logits的独立字面hash核验不含任何新矩阵乘法或产品API。

两故障异常类型由冻结控件明确断言与passed绑定；保存轨迹含部分计数和完整状态，没有另存独立异常事件对象。本报告没有补造该对象。Session stub返回字面[1,2]并保留原safetensors，实际未执行它构造的Linear body。

## 真实成本

| 段 | CPU秒 | wall到cleanup秒 | wait4 RSS KiB |
|---|---:|---:|---:|
| A | 0.923456 | 1.921927871 | 31592 |
| B | 5.448716 | 7.349163733 | 46280 |
| venv | 0.053330 | 0.157198522 | 15052 |
| offline install | 7.865675 | 9.116373477 | 75552 |
| pip check | 0.901226 | 1.345184017 | 37172 |
| installed metadata | 2.438481 | 3.043483556 | 32816 |
| 八组资格child | **4.310407** | **4.796032556** | **442396** |

六供给child CPU合计17.630884秒，加资格child为21.941291秒；不能称完整Actions工作流CPU。setup-python、上传/下载action及runner其他费用另有未知，RSS不可相加作峰值。

资格CPU=4.065441user+.244966system，RSS是Linux direct-child wait4口径。预算CPU30/35、AS8GiB、1CPU/nice15、child alarm60、owner wall65、共用cleanup5秒、stdout/stderr各256KiB。AS不是RSS门。

内控cpu3.96233521/wall4.394319121999956在最终编码前截止，whole_child CPU/RSS保持null，由owner真实wait4补全。owner、supply、sealer自身也明确是最终serialization前截止，不含所有尾部fsync/退出/上传；未混作完整工作流成本。

## 尚未覆盖与新文件

未覆盖真实loader/checkpoint/tokenizer/真实gate和模型验收、生产generation并发/CAS/adoption、160examples与任意RPC/positions组合，以及所有进程故障路径。版本与类SHA一致不能推出跨CPU/platform hidden/logits逐位一致。既有Native跨环境负结果不被本次合成PASS改写；真实Provider下一轮应另行固定同process/device配对基线。

全部读取的原件和源stat前后不变。新增：

- PEER_ACTUAL_REVIEW_V1.json，118504 B，SHA bfe292bda36f314a8e97b2fc74cc021865dfdd787aba27fafee601b71e7cd8e0：1023条检查、完整读取身份。
- PEER_METADATA_AUDIT_V1.py，21125 B，SHA fee74c42bf2ff06998c6c4a125d1f193fed2973ef469ada6dc370bfe94c7f242：仅stdlib元数据/字面bytes核验，不是qualification runner。
- PEER_FROZEN_REFERENCES_V1.json，23536 B，SHA e20605dfde646d99c91d1a045ebfdca235d812fabd662aaf44da6540e589d81e：原freeze与40对象身份投影。

本轮metadata audit自身CPU0.194215417/wall0.195088632/RSS20020KiB，与原实际控制成本分开。无ref写入，由Root统一发布。
