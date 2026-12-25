# Omni R8：首次 imports_closure 定位（SOURCE ONLY）
## 目标与父来源
本轮是独立 imports-only 诊断，不是完整checkpoint成功条件的放宽。父完整运行保持R7 V2、固定lijiang/Omni-Diffusion@2233ee1ae2aa2b63e00466197afdeea0ca9e0901；其原failed/1及正常release原件不改。
R8模块诊断已在固定c89b69f2a897bc20525b9fbe5d8171c2d86e2a3f实际12case/14observe/177checks通过，worker只做AST、maps合成为空；不代表真实Colab来源/ABI通过。
本轮loaded_closure.py直接用该已资格字节33d5a850…；worker只收紧原顺序终点，不扩大任何来源、路径、设备、进程或网络允许集合。R7具体拒绝模块仍未知。

## 同一初始化路径
保持CPython3.13.18、原官方research-3600s-128m-v1、同账号单T4 STANDARD、原10私有wheel和现有provider setuptools。实际版本/官方wheel/外层完整RECORD及required-path依赖要求不变。
原顺序为私有wheel安装→实际native版本表和依赖metadata预检→完整官方Torch wheel→只读原库与官方入口overlay→完整native/preimport来源门→required_imports及required_additions→CUDA设备容量观察→原Omni和loader Python定义导入→首次imports_closure。
三个RapidFuzz小CPU调用、导入副作用及CUDA初始化成本均照实际记录；它们不等同Omni forward或四项ABI资格。
首次imports_closure拒绝时保存原异常、snapshot和具体模块/path/阶段/rule，worker及outer真实failed保留；不能把“有诊断信息”改成模型通过。
首次imports_closure通过时必须仍在1200s setup门内，立刻记录imports_closure_only完成并return。policy保持provenance_imported，不跳阶段伪造done。
不进入abi/meta/load/ready/generate：不构造模型或tokenizer，不创建checkpoint读取器，不请求checkpoint shard，不运行native_abi/forward/generation/训练。
原run的finally全部保留：先附加诊断再close，复核imports、closure、overlay、policy、environment与首末source/inputs；I/O及清理错误永久导致失败。

## 新结果合同
worker schema为hepta.omni.imports-diagnostic.worker.v1；诊断成功要求diagnostic_completed=true、完整闭包通过、精确省略阶段列表与0个请求/backbone/checkpoint读取/模型构造。
成功还需日志text_records与pending_reserved_bytes为0、pre_ready_calls两计数为0、没有native_abi/meta/load_commit/text结果字段、policy末阶段provenance_imported、全部原来源/overlay/身份和Owner实际退出门。
outer及external-summary使用独立imports-diagnostic schema；若worker早失败，summary的实际请求/forward保持未知null，原worker可得计数另保存。
完整checkpoint和四请求的旧成功判据仍留在旧R7源，不能把新诊断成功描述成其达成。官方来源HTTP字节与所有检查成本单列。

## 时钟与资源
起点仍是官方provider bootstrap的同一monotonic：小资产120s、launcher进入180s、private安装360s、worker启动480s；依赖/首次imports成功1200s。
受管worker wait上限1200s且绝对stop为provider+1210s；实际Owner收尾照原WNOWAIT/wait/ECHILD。closure/overlay返回检查1260s，outer身份1300s，归档返回1350s。
原官方3600s硬监督上限保持；较紧阶段是返回/准入门，不能宣称Python能抢占所有阻塞I/O。超时、未知及首失败不换key重跑。
原128MiB单文件、8MiB总日志、诊断8MiB单记录/32MiB总记录、16384模块上限保持。原CPU/GPU资源观察不是新模型峰值资格。
B整wheel<=5GiB和固定Torch554620639B、10个私有wheel及8小资产的实际流量均保留；本目标checkpoint body为0，绝不隐去依赖成本。
原完整来源/ABI文档作为父合同参考；本协议明确未执行其ABI、meta和模型阶段，不主张那些步骤通过。

## 失败与后续
原R1–R7失败链、旧metadata UNKNOWN、各自release状态均保持；不复用旧job/key或轮换账号。新资源只在冻结源码发布、真实readback/ref和具体官方plan确认后一次执行。
本次资格不能预测真实拒绝文件；拒绝path不因被观察而获准入。若它是生成源，后续仍要绑定具体官方生成器/输入/输出/副作用，不泛放行/tmp。
只定位当前新环境；imports_closed只说明此轮没复现该门，不补填R7缺失字段。完整模型→真实输出以及图像/语音/视频目标仍待闭合。
