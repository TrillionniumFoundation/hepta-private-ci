# 固定八组精确方向资格协议

状态：SOURCE_ONLY。作者不导入/调用候选、不运行资格、不执行模型/目标/native/H，也不改变旧 shared-W proposal。root在完整独审后可执行一次独立纯代数资格；任何失败保持原件，不自动改矩阵/阈值/位数/时间重跑。

## 1. 固定输入与预期关系

所有数值均在 `source/qualification.py` 原字固定；expected 只是待检查关系，不是实际通过。八组共19个公开数学入口请求、13个预期成功返回、6个预期拒绝、20个逻辑检查。每案输入、每个函数全返回、每个已试支持/活动面、异常和整组返回先durable，随后才断言。

| 组 | 固定问题 | 入口数 | 预声明检查 |
|---|---|---:|---|
| D01 | J=(1,0)，四H=(−1,1/2) | 1 | equal-five J斜率−3/5；凸包系数9/17、8/17；五斜率1/17 |
| D02 | J=(1,0)，H=(0,1),(0,−1),0,(1,0) | 2 | 全严格不存在；J严格/H弱可行；H_T=1/2+y−x²的1/16步明确下降 |
| D03 | J=(1,0)，H=(−1,0),(0,1),(0,−1),0 | 1 | 锥QP零方向；明确非负乘子阻断证据 |
| D04 | J=(0,1)，H=(1,0),(−1,0),0,0，前两rhs均1 | 2 | 原QP无KKT返回保留；Farkas=(1/2,1/2,0,0)，rhs矛盾1 |
| D05 | J=(1,0)，H=(0,1),(1,0),0,0，H_T下限1/2 | 2 | 原penalizedQP；J余量1、R²=2的最小范数5/4；减半方向破坏非零下限 |
| D06 | 五列相同、Gram全1 | 2 | 奇异重复列的凸包值1；J余量2、R²=1的最小范数4，半径不可行 |
| D07 | Gram中心I/对角误差1/10；两个固定F32落点 | 3 | 斜率[9/10,11/10]；正理想更新舍入不变；另一个理想J正而实际word斜率负 |
| D08 | float、非对称、非PSD、负半径、NaN词、257bit输入 | 6 | 六个显式异常；无静默转换或放宽 |

固定矩阵不读取真实 W、真实梯度、开发/holdout目标、F/R档案或任何模型权重。只有有限合成有理列。D07给定新/旧词，不执行cast；其四舍五入来源由文稿手推，库返回明确 `cast_executed=false`。

## 2. 唯一入口与环境

Linux/POSIX、标准库Python，记录实际Python版本/平台/字节序。一次入口：

```text
python3 -I /ABSOLUTE_SOURCE_ROOT/source/run_once.py --source-sha FROZEN_MANIFEST_SHA256 --output /ABSOLUTE_NEW_OUTPUT_ROOT
```

runner显式加入本包和固定依赖source路径，`-I`不破坏候选导入。输出父目录必须已存在，输出根create-only。实际normal key固定 `ndu-five-column-direction-29c21622-v1`，正常上限120s，1CPU/256MiB；这里不预填某个host/job成功。

## 3. 硬资源门与完整性

- 工作wall 90s；关闭wall最多20s；从Deadline入口起总wall≤110s。唯一关闭截止 D=min(entry+110,close_start+20)，工作alarm先武装这个硬截止再抛异常；到D直接os._exit(124)，不经ZIP上下文unwind；stdout/flush/最后退出也受同一D保护。
- RLIMIT_CPU soft80/hard100s，AS256MiB，最大单文件12MiB。默认SIGXCPU或OS资源终止只保证已经durable的前缀，不保证补齐ZIP/receipt；不得称失败为正常完整归档。
- 数学输入256bit、每个被计数中间值4096bit、每Work对象300000个有理操作。旧门原字继承。固定矩阵支持/活动面上界236；全部成功路径逻辑记录静态上界373，实际运行硬门512。无自适应加面。
- 每逻辑记录≤16KiB，完整JSONL≤8MiB。每个控制文件≤512KiB；归档前原件合计≤10MiB、最多16文件；ZIP_STORED≤12MiB。不假设压缩率。
- 固定源总字节≤4MiB，运行前现场空闲≥64MiB。成功工作目录上界为raw10+archive12+晚到receipt0.5=22.5MiB；源另≤4MiB，总<32MiB。资源上界不是保证在任意I/O/CPU竞争下完成。

## 4. 保存与检查顺序

请求/源before先保存；每个数学入口由资格层保存完整args，函数内保存所有面与全返回，资格层保存再次引用的完整返回，然后才检查。每个JSONL记录write+fsync后才ACK；目录创建项也fsync。Fraction以分子/分母十进制字符串保留，tuple有显式tag，metadata或故意拒绝的float以小端F64词tag保留，不把float当严格梯度输入。

正常关闭逐记录核SHA/sequence/label/offset/EOF和whole SHA，保存完整INDEX，核source-after。原件ZIP完整列成员、CRC、每成员SHA/EOF回读后才写receipt。receipt在ZIP形成后产生，作为晚到控制原件单独保留；ZIP不自含自身/receipt，不制造循环hash。

第一错误、后续保全错误分别记录。到绝对硬截止、CPU/AS/磁盘/记录门失败时保留实际前缀与normal失败；不猜失去的返回，不以更小记录或截断数组换取PASS。不执行任何资格函数的第二次检查以生成“独立结果”。

## 5. 接受语义

PASS仅表示本固定八组合成精确代数关系、调用账与完整保存通过。它不是shared-W五列实际梯度通过、任意Gram求解完毕、真实cast通过、hard质量提高或全局NDU最优。实际同点来源/大Gram/whole-endpoint仍按INTERFACE逐项另行准入。
