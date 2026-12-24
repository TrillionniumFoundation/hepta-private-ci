# encoder.0真实输入有限Native数值源码交付
## 主入口与冻结
源码根：/home/qian-qi/.cache/ndu-hia-encoder0-affine-source-282018167c22-v1
SOURCE_FREEZE.json：2840 B / b3b408d693ca939f26a73b62fe730b73e922893aeb40a5745f7fe8648539cec1；固定18输入，全部源码只读回，不执行Core解析、参考算术、Native、SMT、模型或H作业。
source/run_qualification.py：314行，复用原NativeBuild及tools.qualify_hia_selfhost.invoke；没有新Popen/loader/owner。主入口、独立Fraction参考、固定case及字节输入都可直接审阅。
source/encoder0_entry.hepta：5571 B / b21d92447ffea7ee92546c9b3c379ac021bf31373b239573a197710535d8bc13。
preview/encoder0_affine.hepta：29964 B / cf68384259202610de61344d2d19ac146fa882b2c2e84b45f4cf2be132319a7f。MINIMAL_CORE_DIFF.patch为仅f0变化；原f1–f14后缀0字节变化。
## 已闭合的真实输入
seed7103、原序0、ID1059；原data.npz 101091 B / 1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47。
1024 B真实输入行SHA2754ea69a439621ada9a805b9ca7a79d779568133ab5aa37255fa90332e6f034；由原512 B f32精确升f64，不解码labels/targets、不合成主数据。
完整模型父119864 B / 116d4a470398ca3fe540b04e837f7ca1aa7d4a4d4f61c955bcc0424e8e85aaf8；全部21角色逐字绑定。完整wire120888 B / c7a47406d7e4debd0cafdc19f616ae05df94425dae8ef782f1621f2d128f4960。
## 固定工作与失败出口
28个case：16literal+4真实model scalar+1真实32×128 affine+7拒绝控制。独立reference8242操作；主行4096MAC和32bias add，其他控制、编译、IO、CPU和native时窗分列。原标量只验证add/mul有限域，不宣称sub/div/compare已资格。
H1020s/1GiB/CPU100，work900/final1000，原byte-child20s/10CPU秒/256MiB，完整最终≤512files/64MiB；输出、首错、partial、不运行余项均保留。
QUALIFICATION_REQUEST.template.json仅有实际Python路径与实际RUNTIME_SELECTION SHA两个待填槽（sourcefreeze SHA已固定）；没有发起该请求。Root填真实选择并正常发布/回读后唯一派发。
## 实际待补依赖
没有已核的本地d3e2 checkout/.git/archive精确位置，不能声称已存在或以17a替换。固定commit d3e2c90173cf733e42b299d0c4274df4b593a12f、tree8d8b0fb8d015fb7edab302498bb9ed4c74ab6f49；普通host Git可在新owned目录只抓此提交。
COMPILER_REQUIREMENTS.json准确给出原NativeBuild要求：hepta/**、tools/**、examples/hia_bootstrap/**、固定HIA_SELFHOST_CORE_SUPPORT.json，另包括该contract.source_identity.files全部915项。355项位于三前缀外，含docs/tests/evidence/archive，不能因不执行test就跳过字节身份。
该固定contract来自正常Git文件读取，171295 B / bc309c5904b12ed57b8530b71de18c9044b4d24cd87c9f4fe5768e77e6b21257。Root须按实际tree获得完整依赖并填Python/GNU ld/git真实canonical size/SHA、sys.version；当前这些值没有伪填。
## 不继承的结论
原lowering_refinement仍unsupported/not executed；不存在新production admission。原库当前树缺失旧165810资格所引用完整驱动/结果，本源和RESULT明确不继承其PASS。本次有限数值对照不能替代机器证明、外部buffer证明、全域软件浮点证明、Torch/BLAS误差或完整非线性模型。
原64/96字事务、旧UNKNOWN及所有原失败保持原样。此交付仅源码与字节读取，没有等待回收的执行job。
