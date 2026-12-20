# 共享策略训练：公开观察与actor特征入口修复 v2

本版继承完整数学/配方合同318c99bdef53a53349b68b21778114997fc653e8及不变v2数据包74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d；只修已实际确认的输入语义错误及独立运行身份。旧原件、source070b、原正常失败状态和negative peer ad2e61a65ccdd8635fa31468a28d8da6fa036f53全部保留，不改写为未执行或成功。

## 原因与精确修复

原source把controller的public_history observations与actor_feature observations两整个数组要求相等。ROOT原normal执行在full_public_observation_lookup停止，checks13693、cohort和Adam计数均0，未进入梯度检查或训练。这个错误来自作者混淆两种键；旧手读未发现不能作为通过该入口的证据。

public_history是长度分帧的完整公开历史：根192个hex字符，续行按实际raw长度变化。actor_feature是22个little-endian F32词，恰176个hex字符。二者分别有9项，没有逐项相等要求。

修复后仍用完整public_history bytes与原policy_node.public_history_sha256核同，仍仅用它们合并公开continuation；同一完整public observation必须同features的原门不改。每个actor项另核struct.pack('<22f', h16..., remaining/2, (2-remaining)/2, mask4...).hex()恰等原actor_feature保存项。

原h16来自保存F32词，两个budget特征与本输入全部true的mask可精确表示；检查原字节，不重新运行策略模型。独立仅JSON/struct保存数据读取已经核全部72个actor键及72个public SHA，旧72个交叉相等全部为false。该数据核没有调用源程序、evaluate、梯度、优化器或模型。

## 运行身份和数据身份分开

逻辑TASK仍为ndu-colab-shared-policy-ndu-training-v1，必须等于原INPUT_CONTRACT.task。新唯一RUN_ID为ndu-colab-shared-policy-ndu-training-v1-observation-repair-v2；normal router binding、private manifest owning_task、PLAN/EXECUTE/COLLECT request-id及idempotency key均使用RUN_ID。

新remote source/manifest分别为/home/qian-qi/HeptaRuntimeTasks/RUN_ID.py与RUN_ID.manifest.json。manifest读取已上传的原/home/qian-qi/HeptaRuntimeTasks/ndu-colab-shared-policy-ndu-training-v1.input.zip；该物理只读输入不覆盖、不改名、不重新生成，逻辑名仍original_inputs_v2.zip。每次normal private入口独立stage并核相同670503B/SHA。原ZIP的逻辑TASK不改为新的运输/运行ID。

## 不变部分和预算

前8999B修复adjoint、从policy_forward到candidate_assessment全部15239B数学定义逐字相同，SHA256 033ee410d3bda1d2de2b2e67a960cf4995816dcb0a8500a14abdd6c1bafd4fa3。七处精确位置替换只含RUN_ID声明与记录、normal task门、两域shape门和actor字节核；完整正逆delta随包保存。

原32κ、exact支持门、constant质量零梯度、两个96步、Adam和每请求dual4、8个有限差分门、227计划cohort/240上限全部不变。仍以完整public frame做同一递归评价，绝不以actor feature合并本来不同的公开后验。连续q、参考F32概率Hamilton、真实原D16基线保持独立语义；没有引入无偏随机票或STOP hazard。

仍要求CPython3.13.18与实际resource receipt一致；32CPU/45wall工作、58alarm、原45/46CPU/AS1GiB/FSIZE4MiB/NOFILE64/1CPU/nice15/cgroupfalse不增加。五输出每件1MiB/总3MiB及normal完整收件要求不变。旧失败已停止；本版是ROOT明确授权的诊断后修复任务，不在未知状态重发原operation。

## 当前状态

本修复源码、正常请求及合同仅准备；作者未AST、import或执行新source/梯度/训练/远程请求，也未写ref。ROOT独占后续本地admission-only验证与正常Colab单次运行。admission-only若执行，须另标其只读原ZIP和纯数据入口范围，不冒normal环境attestation或训练完成。

原failure只证明旧入口错，不推断修复后的梯度门、资源、训练可行性或候选效果；所有新actual字段保留null。
