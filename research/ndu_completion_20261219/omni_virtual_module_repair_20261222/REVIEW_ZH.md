# Omni no-site 原件独立审阅与最小修复候选

## 结论

本次第一失败是来源检查对官方虚拟模块的文件语义判断错误。它不是保存日志中的 ABI 测试失败，也不是 checkpoint 加载失败。
归档的 imports.rejection.json 明确 module_name=torch.ops、original_filename=_ops.py、resolved_path=null。
worker.py 第 268 行调用 imports closure；loaded_closure.py 第 255 行把该相对名称 resolve(strict=True)，在任务 cwd 下寻找不存在的 _ops.py，抛 FileNotFoundError。
专门 ABI 调用位于下一阶段第 270 行；模型构造、checkpoint 流式加载和文本循环均在之后。对应 result 字段全部缺失，不能提前报告通过。

## 已保存的执行事实

| 项目 | 原件事实 |
| --- | --- |
| 科学 source publication | 3f9500c32c5a3d5fa0a1924280291450c562d122 |
| 科学 freeze | f82809785f982f5c6e2c9010b3d4285c4c4eef7368ce7c3f3e25aa02fa918d11 |
| 归档 | 3362952 B；SHA 80bbee0dbec119ed243625547babce80d551c9e4755a715314ca781d033a5c9e |
| 实际成员前缀 | evidence/；198 成员；本独审绑定根提供的已解包普通文件 |
| installer | Popen.wait=0，WNOWAIT=0，ECHILD observed=[] |
| science | Popen.wait=1，WNOWAIT=1，ECHILD observed=[]；未超时 |
| outer | 保存 RESULT passed=false，actual_owned_science_not_clean；外层传播不是第一原因 |
| 时长 | worker 164.975201981 s；owned science 168.710641081 s；含归档 elapsed 189.579421317 s |
| 科学日志 | stdout 521 B，stderr 1039 B；stderr 的 pydub/TensorFlow 信息不是保存的首个致命异常 |
| no-site | worker -I -S -B，CPython 3.13.18；no_site=true，未观察到 sitecustomize/usercustomize，candidate_pth_execution=false |
| 已存在的边界 | provider parent / installer 的 site effects 未由 worker追溯证明；provider 系统文件仍是明确的信任边界 |

provider failed/1 与正常 release/0 由根已持有的权威作业收据报告；本独审不新查询或重开云资源。独立读取的是归档内实际 owned wait/日志。
原 summary 的 actual_requests、actual_backbone_forwards 均为 null，保持 null，不补成 0。
science 自有计数字段 pre_ready_calls={frontend_calls:0,neural_calls_before_ready:0}、weight_files_written=0、optimizer_updates=0 另行原样保存。
已有 3 次 rapidfuzz native 距离检查，不能把“未进入专门 native_abi 阶段”误写为零 native 操作。

## 来源与首错的交叉证据

全 official Torch wheel 554620639 B/SHA 3a78ea0a4d6605c1e351b33ab8aabe44ddb815239cec00cc6f85555d26c0a5a5 已校验，whole_file_written=false。
overlay 12261 成员、1 份非导入备份首末不变；52 个 distribution 来源记录保存，最后已知文件 7944，实际迭代检查 1017，provider system 文件 224。
loaded_closure.observations=[]：imports 的完整 module/native-map 观察尚未成功。close 的 all_known_files_unchanged=true 不能替代该观察通过。
除完整 Torch wheel 的网络费用外，OfficialWheels 另记录 wire_bytes=2525065881、82 次 HTTP 请求；这些是已发生的依赖来源成本，不是 checkpoint 下载。这里不将二者提升为所有网络的完整总账。
140 条 events 已逐记录读取；含 36 条 required_import_passed、1 次 official_native_preimport_closed 与 3 对 dependency probe attempt/return。
来源快照有 10027 个模块，只有 torch.ops→_ops.py 与 torch.classes→_classes.py 两项非绝对、非空文件名；254 个 __file__=None，未擅自放大其许可范围。

三份实际字节与固定官方 pytorch commit 5c4886908584029761b579af026dcfb627c84070 对上：

| 文件 | 字节 | SHA256 |
| --- | ---: | --- |
| torch/_ops.py | 67363 | 55e4d9a86949d4960649283a43d2a09e20340f7d5fd8e83621646be5806cd72a |
| torch/_classes.py | 1786 | 0db3dc302e28fd085065ea2883ce33fa4af406b9fd1439f2a431f053e9a764b9 |
| 官方 overlay torch/__init__.py | 130530 | bd4a10ff16357ed78f45aaf4b46ce5b771fdc0e8549402206e324d0eb792c672 |

官方 _Ops/_Classes 直接继承 ModuleType，class __file__ 是上述 sentinel；真实 owner 各创建一个导出实例。
官方入口从 owner 导入实例，再用 sys.modules.setdefault 注册 torch.ops/classes。setdefault 本身不会替换冲突项，故修复必须核三方实例同一。
官方来源：[固定 _ops](https://github.com/pytorch/pytorch/blob/5c4886908584029761b579af026dcfb627c84070/torch/_ops.py)、[固定 _classes](https://github.com/pytorch/pytorch/blob/5c4886908584029761b579af026dcfb627c84070/torch/_classes.py)、[固定入口](https://github.com/pytorch/pytorch/blob/5c4886908584029761b579af026dcfb627c84070/torch/__init__.py)。
runtime_hia 独立读取该三源并重算 Git blob；本独审实际读其保存源片段，另与本次 TORCH_OVERLAY 的实际 owner 身份逐项相等核对。

## 候选修复与限制

candidate_v1/loaded_closure.py 只增加两项明确 virtual contract：实例/类/名称/sentinel 核验，真实 owner 与 torch 入口仍走原官方文件门，重复观察保持实例与来源相同。
其他相对路径、缺失文件、未绑定代码、native maps 与设备规则不放宽；不改变原模块对象、原来源文件、模型、费用、阶段顺序或绝对期限。
虚拟源记录由现有 observation 序列化与字节容量门计费。对象关系检验不等于绕过真实 owner RECORD/hash。
候选至交付时只有文本/AST 核对；18 项有限 guard 单元例仅源码。后续完整进程仍可能在 imports maps、ABI 或真实模型阶段失败，本次证据不作成功预测。

## 本独审元数据操作及历史

saved_projection_v2 只解析 8 件原文件：首末 bytes/SHA 与原 MANIFEST 相同；没有 candidate/Torch/model import。
真实只读投影 job 1a2a2b47439-d253-12adc actual0，stdout128 B/stderr0、双 EOF，终态 complete/durable/confirmed；报告记录 elapsed0.08223855006508529 s。
本独审第一 metadata helper 1a2a2b423c7-d253-12ad2 因新输出父目录不存在在首个 mkdir 失败，actual1、402 B stderr、未读取原输入；原请求/完整失败保留。第二版本只修 create-only 父目录创建，不重跑科学。
根较早的归档 helper 因猜测根层 MANIFEST 失败是另一个后处理错误，不能改写本次科学第一失败；本独审使用实际 evidence/ 前缀。
原 archive/science/source 均只读。新修复、有限测试计划与分析位于独立目录，原冻结文件不改；发布与后继执行由根统一处理。
