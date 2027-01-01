# 单次触发目标编辑与费用灵敏度：执行证据及再现

本轮原始本地 CPU 资格一次完成 **753/753 项检查、21 个案例**：13 个目标编辑和 8 个费用灵敏度案例，另有 12 个预定拒绝。实际科学调用没有使用云端资源。候选、独立参考、案例和误差门在首次科学调用前冻结；发布整理没有重新执行数值模型。

## 代码与依赖

活动源码为上一级的 `rate_edit.py` 和 `qualify_rate_edit.py`，复用同一级既有 `entropy_control.py` 和 `transient_reference.py`。本目录不再新增活动控制核或 R19 核。全部原始冻结输入保存在单独的私有原件归档；公开归档含9个原字节输入及2个事后公开元数据文件。

| 角色 | SHA256 |
| --- | --- |
| 目标编辑候选 | `1eb96b54e728b0e45ba14b2b628644d8a1cff14aab41dc2fc78ac1460a51adc8` |
| 资格驱动 | `55af8ec999944c6ba92af48f6206e812b90a08e64225ea2e1ef3dcf14e66796f` |
| 独立 100 位参考 | `6ecda5ca4ba406742c49eb2dc2906875ea99cffe4046d268986769c179181f3d` |
| 复用 entropy 控制核 | `a3d967fb331c975a9a8f38d8eec6db12da9c5839d4410bcdcd2f88484c8e3594` |
| 复用 R19 核 | `06c42cb344ffdb3e682c413ce5abf0943c6682006170e14b42abdbe3fe4a3363` |

## 原始执行与公开再现使用两个身份

原始执行的 11 个冻结输入共 66,907 字节。两个原始环境元数据文件含有配置设备别名；这些文件的原字节只保留在私有归档。公开材料保留所有原输入的 SHA256 和字节数、9 个不涉及该元数据的原始输入，以及全部原始科学输出。`provenance/PUBLIC_REPRODUCTION_MAPPING.json` 逐项说明原件与公开副本的对应关系。

| 身份 | 原始执行文件 SHA256 | 事后公开再现文件 SHA256 |
| --- | --- | --- |
| INPUT_MANIFEST.json | `4c205e66d10bb93dd108cfc358c29cd4124617fcdddb9e833ae48afdb273eca1` | `eb819da87abf6185b108a6357e1a9e6d3cc0ce516d408de7d66ed362e587c508` |
| QUALIFICATION_PROTOCOL.json | `f66c6801c9276bead72f5afda72a7925435df92a92a47c1d3848e2e7c445fe05` | `fb82b99d92fb84f67f14a90871cd5ee5d8f8cafe5f220ee3a22aa2115c6bcecb` |

公开元数据在原始执行后制作，去除 `execution_environment_revision` 中的设备别名，增加事后来源标签，并更新公开 manifest 对协议字节及哈希的绑定。所有数学源码、案例、参考和每一项数值门均与原执行一致。此公开元数据版本**未执行**；原始 `RESULT.json`、`INPUT_IDENTITIES.json`、`CALLS.jsonl` 和运行收据没有修改，仍绑定左列原始身份。

公开协议继承的 `status: frozen_before_first_numerical_execution` 描述原固定数学面板的冻结状态；新增 `public_reproduction_provenance` 明确公开元数据本身为事后制作且未执行，不能将这个继承字段解释为新元数据在原运行前就存在。

完整原件归档 `rate_edit_original_local_v2.private.tar.gz` 已单独保留，SHA256 为 `7a316fd96043ea5f941edc384dafc32cf993c29b508dc9dde70afc2b71f78809`，包含 11 个原执行输入、103 个原科学文件和 4 个原运行记录，共 118 个成员。私有归档未进入本公开目录。

## 公开归档及再现命令

`local_validation/public_reproduction_and_science.tar.gz` 同样有 118 个成员，但其中的 11 个输入是 9 个原字节输入加 2 个事后公开元数据文件；它不包含原始冻结输入的全部字节。其余 103 个原科学输出和 4 个运行记录均保持原字节。`ARCHIVE_MANIFEST.json` 列出完整成员、大小和 SHA256；28 个关键科学原件另外展开，完整逐项检查与所有案例输出仍在归档中。

下列命令从仓库根目录解包到一个新目录，再使用公开元数据执行新的再现。命令仅作为说明提供，发布过程没有运行它；其新输出不能追溯冒充原运行。需要 Python、NumPy、SciPy、mpmath，原运行版本见下一节。

```sh
set -eu
task_archive=tools/hcsn/stateful_linear_operator_20261231_r19/rate_edit_20270101/local_validation/public_reproduction_and_science.tar.gz
printf '%s  %s\n' 5759a43100ff21b652a957591719357fe56c060863886409c703f1e5e4e94341 "$task_archive" | sha256sum -c -
task_replay_dir=$(mktemp -d -t hcsn-rate-public-replay-XXXXXXXX)
tar -xzf "$task_archive" -C "$task_replay_dir"
cd "$task_replay_dir/public_reproduction_input"
timeout 540s python3 -B qualify_rate_edit.py --manifest INPUT_MANIFEST.json --output-dir public_replay_scientific_result
```

驱动要求输出目录不存在；首次错误会保留原始失败前缀和异常，禁止自动重跑或据结果放宽门限。需要逐字节审阅原执行环境元数据时，应读取单独保留的私有原件及其 manifest，而非以上公开再现元数据。

## 实际执行与结果

原请求 `hcsn-f7fe-rate-edit-local-v2` 的 provider 为 `local_workspace_cpu`。原运行环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、mpmath 1.3.0。科学墙钟 5.690321030000632 秒、CPU 5.924708625 秒，外部进程墙钟 5.8477400000010675 秒；进程返回 0，未超时，已回收。540 秒为上限，没有人为延长科学工作。

原结果 SHA256 为 `5e6ebfac9e782356a1d22b668e4d3915d337ea5ea695ec1ae52e356b915f6c30`。调用日志实录 67 次 entered：34 次独立参考（13 理想编辑、13 实际 binary64 写回参数、8 灵敏度）、21 次候选、12 次拒绝；55 次正常返回，12 次预定异常，无意外失败。成功候选内实测控制入口 34 次；包含拒绝入口后的总计为 40 次，不能混为同一个计数。底层实测 CDF/存活/密度/导数入口分别为 56/56/51/53 次。

候选实际写回后均值距目标的最大绝对误差为 `4.551914400963142e-15`；独立参考使用实际候选写回参数所得均值距目标的最大误差为 `5.384581669432009e-15`，均通过预先固定的 `2e-10` 绝对门。候选与该实际写回独立参考之间的均值最大差为 `8.992806499463768e-15`。原始参考值、候选值、每项门和检查结果均保留。

普通量使用 `2e-10` scaled absolute 门；稀有被动概率另有 `1e-8` relative 加 `1e-110` 门，非零导数另有 `1e-6` relative 加 `1e-110` 门。结构性零要求候选精确为零，独立微分参考允许 `1e-70` 噪声。资格包含小费用、稀有存活、正负费用和既有不应期年龄；最大完整事件上界实际测到 8，不代表对实现上限及全部可表示数值域的统一认证。

## 适用范围与保留历史

目标编辑适用于已知被动模型、固定初始状态且真实触发计数支持恰为 {0,1}、目标严格在 (0,1) 的窗口。T=h 时保守上界可能为 2，但 n=2 的概率为结构性零，这一窗口已单独验证；真实多事件窗口由此编辑入口拒绝。灵敏度入口针对给定费用与固定物理参数的完整计数律。所有提案保留 `owner_committed: false`、`iterative_steps: 0`，输入未被修改。

本结果不提供滚动窗口约束、未知环境、自适应参数估计、生产事务提交、原生 HIA 后端或 HCSN 全局能力提升的证据。不同费用下的最优值不能直接比较成收益。coupled/tree 模块不属于本次发布范围。

`history/preexecution_and_cloud_v1_sources.tar.gz` 保留 31 个事前材料，包括从未派发的云端 v1 输入、独立参考、冻结审阅和证明快照；其中的旧云端协议身份与实际本地运行身份不同。`cloud_v1_unexecuted/STATUS.json` 记录 rate 云端 plan/execute/science 均为 0；原 entropy 云端预检恢复仍未取得可运行状态确认，rate 云端未派发。所有材料原件及先前阻断状态均保留，未通过新结果覆盖。
