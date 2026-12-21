# RoundContext F64 Phase-I 最终运行／冷验合同独立审阅

## 结论与适用对象

对 N 最终作者包 `0eebfb0f1ed9512741a3c79837a2f7e06fefbbb9`（35 payload，1,254,324 B）、具体 producer PROCESS `54601515abaeed0a29664ed908a447ba77d9ec80`，以及下列冷验模板，**未发现阻止 ROOT 按既定前提唯一发起该 producer 的新增静态问题**。本结论补充已封存的源码／INPUT 审阅 `89f58880cf700d7ba3efcb68542ea91a70efe8f3`；不重写其“最终合同待审”历史状态。

producer 最终源为 `e68e71857d9b02b024f674750c0dcb3efe78b201`，118,093 B，SHA256 `9ca4aa834e60ec9faa7b9ad82f7afd8d22e1d22602bfc04c40a4c7b09225ccbb`；INPUT 为 `29d8b3fc1eaf8bc5465603af24eeb03904cb918d`，36,048 B，SHA256 `bfb1169aa8677967dd8d47b8d23f8be0ad9773f104aa0b9fe38174015e7db592`。旧 a2d1954 草稿中把 leaf groups 当作 branch classes 的准入错误已保留；最终 e68e718 的准确修订和原 8×7 组检查由前一报告覆盖，未执行旧稿。

**冷验仍是待实际结果绑定的模板，当前不能派发。** 只有新 producer 的原始完整正常终态、RESULT、manifest 齐全，ROOT 核准并冻结精确 11 个允许字段及完整 INPUT 后，冷验才进入可执行状态。它不是 producer 自动后继，也不允许只检查选中候选。

本报告作者 T 仅静态阅读、正常不可变 Git 读写及纯文本元数据准备；H、模型、VJP、LP、codec、receiver、AST/import/compile、项目测试和 Git ref 操作均为零。

## 阅读与证据范围

本次完整阅读 PROCESS 54601515 的 386 内容行、WORK `fbe970c44b060da12c6bf97c4aecbcd4210e1bf6`、METHOD `3fd19e1904f2f5e89802eceb12df5165e3ef1078`、COLD_INPUT_TEMPLATE `963c264a0b84359f4f967f44218fb0523940a7e2`、COLD_PROCESS_TEMPLATE `86a53d3893147ccc9552a748620562128792cfb9`，以及 README、RECEPTION、SCOPE、ERRATUM、COLD_REUSE_MAP 正文。

冷验源 `1ff80f7e1f01898b0a1bde83ddd99839f4fed6c8`（74,370 B，SHA256 `75d41e33f519d69d6c2c08a73d6f1d00513e3c4dfa2b79a94622f8a08e84ce1a`）相对于已审、已实际正常运行的父源 `9794b4fa68251ce25cd5323195df529e18f5e46f`，完整 14-hunk 差分 `1387716cf230f65f11a08ca693e4e34dec85a133` 已逐段阅读；额外重读新源 1–230、766–972、973–1201 的准入、资源、全部候选循环和出版路径。原未变数学／codec 函数继承父源审阅，不宣称本次重新逐行阅读全部 1,201 行。一次合并输出发生截断，缺失的 1–230 与 766–972 已单独完整重读；截断本身不算阅读。

producer bootstrap `cc46ef1d00e1be375636a35f857b697f9ffba679`、cold bootstrap `f7c30bceae7e27be9ebaa20d287c18f09712e721`，以及各自完整 delta `68f5b2dbe6c407d7045d54146752a0eb5686d275`、`6a7229d05f711dd30602c7c756558527912d9181` 均已阅读。173 行 byte-only stage `fd867975e68432d1254870b4cd0e72ec555257d2` 全文已读。350,968 B STAGE_REQUEST `8cd2df7b65d0abcedd07a8697af0a9183079f308` 和 314,574 B envelope `63b5ed704fc99f6e14aeb52a6a95cbc3b1ddbe1b` 已正常完整 Git 读取，按控制字段及数据表检查；内联源码继承其已审原文，不把序列化重复文本算第二次科学源码审阅。

SOURCE_CLOSURE `dd7204365f2619a2190f64f077905ad6bd04cd63` 与 MODULE_SCOPE_STATIC `7204425c8c3e66f6b131094f0de83d88f30952fd` 的完整文本身份已取回，部分字段供交叉核对；作者自查不是 T 独立执行结果。父 CURRENT_ANCHOR_STATUS 62,334 B 仍仅有原 manifest/source-write/read 绑定，T 本次未独立全文读取其远端原件。ROOT 正常 stage 的完整读取是实际运行前的必要门，不以此审阅补造。

## 运行合同：科学工作与载体

PROCESS 中嵌入的 bootstrap 完整字节，正常取回前已独立算得与单独 blob cc46ef1d 一致；独立 REQUEST `2320cf9ce0f3ea533b4854236cd12619d454052b` 正常可取。使用新命名空间和新幂等身份；旧 failed127、历史 UNKNOWN、旧入口失败以及未执行草稿均不重放、不重判。

bootstrap 先核 coordinator、INPUT、全部 source 的完整大小／SHA、普通文件和稳定 inode 时间身份；实际 output、ROOT_BOOTSTRAP、tmp 都必须尚不存在。它从自身 /proc/self/cgroup 取得新 hepta-runtime-job unit，只对该 unit 用官方 systemctl 设置 MemorySwapMax=0；不操作历史 unit，不再尝试已实测不可设置的 RuntimeMaxUSec。实际 memory.max=1 GiB、cpu.max=100000 100000、swap0、CPU5、nice15 必须读回成立，才创建 tmp 和独占 bootstrap 原件并 exec 完全相同的冻结科学 argv。H timeout=255 秒；未另起 systemd 科学服务。设置 swap 的单个 systemctl 过程仅属开始前载体操作，仍计入整个新 cgroup 资源。

原 producer 工作 180 CPU／240 wall，出版 189 CPU／250 wall，RLIMIT_CPU 189／190；1 GiB、CPU100%、零 swap 和 CPU5 不变。源的 whole_cpu_seconds 使用自身／已收子进程与整个唯一 cgroup CPU 的最大值，不在 child 开始时重置，也不把 bootstrap 或运行中的 LP 排除。H 的 255 秒包含 bootstrap；科学 wall 从其入口开始，不能把前置耗时解释成新增预算。载体耗时可能使固定菜单不能完成，合同明确保留实际失败而不扩预算。

LP 只有一个子进程，仍在相同 cgroup／CPU5 中：4 秒／10,000 iteration 的 HiGHS-ds，1e-10 primal/dual tolerance、1e-12 small_matrix_value、threads1、parallel false 等保持。子工作 12 CPU／20 wall、出版 15／25，且从父剩余额度中使用；父发起前必须剩 17 CPU／27 wall。完整原始 child 终态、manifest 和最后 stdout/stderr 各 1 MiB 上限仍检查，数值 optimal 不替代原单位精确 primal 或实际质量门。没有 candidate 时保留前缀，不能伪造三个候选完成。

## 锚点及真正科学谓词

原始半径与四保护块原字节的 origin 始终为 677d…；历史 F64 功能种子 d082… 仍只是已执行实现验证；当前由 ROOT 正常接受的生成与 H/S filter 锚点是 5f668…，partial 80/96，非 θF。旧父 decision 的残差继续属于自己的 d082 参照，由 CURRENT_ANCHOR_STATUS 单独绑定。不能将任一参照替换成另一个来缩小实际距离或宣称可行。

固定菜单保持 8 train、48 完整 F64 VJP、2,304 新 GᵀB 收缩、一次 LP、三个 λ、24 真实树和 288 原 κ 位置；无 heldout、目标臂或自动追加轮。全16块梯度、未使用块显式零、完整新 forward 容器、原 norm 与归一／下溢范围按已审科学代码保持。新锚点容器对当前档案 head/state/policy 承诺检查；不能声称它们与旧 d082 全容器逐字相同，也没有把当前中间值全都独立重构的假声明。

两个 proxy flags 仅报告；false 不短路三个实际端点评估或真实筛选。每个候选从当前锚点更新，但实际 F32 总距离仍对原 677d 精确验 ≤1/8，四保护块包含负零的原字节保持。新候选 public partition 由真实 codec 字节重建；CELL_EXIT 与 PARTITION_CHANGED 独立记录，不代替原质量结论。nonregression 仅诊断，原 κ 与 H/S finite filter 不变。producer thetaF 始终 null；正常菜单完成也不等于全96可行。

## 冷验：新的动态锚点准入与完整三点检查

冷验首先 fullhash 自身和十个 helper，使用同一个冻结 round_context.py，从同一 producer INPUT 重读全部前驱证据；RUNTIME.round_identity 在 current_anchor_sha256 被实际使用前设置。新 helper 只做数据准入，未导入 norm、proxy、LP 或梯度程序。旧 retained_parameters 入口由正常 RoundContext 的完整来源关系替代，既不假造原旧 receiver schema，也不把已接收编辑范数称作新方向构造证明。

完整 producer 原 native terminal 必须 exit0、未取消／未超时、output complete/durable、protocol1，两个日志 seen=stored、synced、无 truncation/error。RESULT 必须绑定原 INPUT，manifest 必须完整，并保持 producer thetaF null、288 位置、zero objective/heldout/cold。实际新 job／terminal／manifest／RESULT 仍未知，因此模板的空字段具有实质意义。

完整新三点循环仍逐一读取全部 827,123 F32 参数、box4、四保护块，重新对原 θ₀算精确距离。每点冷载入完整 checkpoint，重建八树、每树76份媒体、原三 law／三 profile；24 ZIP、三份完整 assessment／structure／endpoint 及完整 decision 都须与 producer 原件逐字相等。不能因第一个候选失败、proxy false 或媒体看似不变而用一个子菜单冒充正常全部完成。实际 unavailable 的 288 位置保留，计数 get(...,0) 防止完整零 available 分支成为 KeyError，未把 None 转零。

冷验正确区分 generation/reference 5f668 和 total-radius 677d；quality_status 与已接受当前 endpoint 全对象相同，并由 reference 返回真实 pass count，不硬编码79或80。protected 减少的不是范数定义；cold_parameter_receipt 对全部候选重新算原范数。选择重建后与原 decision 全字节比较；cold 成功仅说明相同冻结实现的干净进程确定行为，仍不是该实现或全部 VJP／norm／Gram／weak dual 的独立数学证明。

冷验预算 90 CPU／140 wall、出版99／150、RLIMIT99／100、H155、1 GiB/swap0/CPU5/nice15、8 MiB单件、128 MiB总输出、256 MiB instrumented reads／1,024 次，未增加。母轮完整同24树实测是预算依据，不是未来时延保证。新 RoundContext 350 KB 级证据替换更大的旧 prior 组，没有新模型／codec／LP／梯度次数。

## 冷验具体化与 stage 边界

COLD_INPUT_TEMPLATE 的11个可改字段仅为 execution_binding_complete、producer job，以及 terminal／manifest／RESULT 各 bytes、SHA、Git。必须先完整冻结具体 INPUT，再把其 bytes、SHA 和真实 job 填入 cold bootstrap 最后三个 argv；原 bootstrap 自身不改变。Python -c 的 sys.argv 含脚本位，故 len=4 与这三个位置相容。它检查具体文件≤65,536 B、执行绑定 true、job 相同、全部源码和自己新 cgroup 的资源，再 exec 单一冷验入口。模板中的字符串占位不能原样派发。

metadata stage 只把固定37件994,713 B写到独占新目录：17源、INPUT、RoundContext与18原 JSON；10 inline／27 read-only copy。完整stdin314,574 B在固定524,288帽内。21继承只读原件26,708,511 B的表独立检查；解释器仅在明确且 pin 相等时可解析软链接，其余路径必须 canonical普通文件。输入表必须精确覆盖所有目的地，原旧目录不写。全部新件创建后完整读回，stage异常只保留部分新目录，不清除历史或推断科学是否启动。该程序不 import 科学代码，也不生成数据补缺。ROOT 报告 stage 正常由 ROOT 实际接收负责；T未另行 H 或远端读取。

## 检查中断及未扩大声明

先前 SOURCE_REVIEW 的760项纯文本元数据检查及正常 Git 身份保持。最终合同阅读完成后，T 尝试一次把新 cold／bootstrap 差分双向回拼、35项清单和控制字段一起核验；平台返回“exec runtime was replaced”，store全部清空，无该调用的正常结果。**本报告不给该调用任何 check credit，也不宣称它已完成机械回拼。** 已实际正常完整 fetch 的原文和阅读记录不因此变成科学执行；后继可另封元数据恢复附录。作者 COLD_REUSE_MAP 声称的28块全文复用与14hunk37+/23−，此处明确属于作者记录，T已阅读其所有变更并按源逻辑复核，不以被中断调用替代独立运行结果。

所有本轮源／合同保持不改。ROOT仍需完成自己的实际 source/data/resource 准入、唯一调度、完整终态接收与冷验后最终判定。当前结论仅为固定对象的静态非阻断审阅，不预填新实验、候选可行、θF、目标臂或部署成功。
