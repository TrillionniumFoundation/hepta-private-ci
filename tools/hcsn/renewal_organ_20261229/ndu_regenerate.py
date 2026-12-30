"""Fresh proof path for one pinned NDU gate. Uses supplied bytes without executing them."""
from pathlib import Path
from hashlib import sha256
import sys,time,json,os,resource
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ndu_product import abstract,check,META
SOLVER={"binding_sha256":"47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61","library_sha256":"56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3","name":"Z3","version":"4.15.4"}
PIN={
 "z3/__init__.py": "53c4529a01f38e7c0d593b7548c79e0d7398aa09f7d7cbd1773470859ee2febd",
 "z3/lib/libz3.so": "56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3",
 "z3/z3.py": "928428b680721433616cd2ca6662c1ada979f4f322ccdd3825b09b5237dc7f26",
 "z3/z3consts.py": "59737a55612e9bddb33f7ec4a27db9fbc880a92053fa8a88919fcc934e1f7573",
 "z3/z3core.py": "801867d32d0eb6525c00a3dfeff2a877590c74fc0cb776d6cde1d4e7b8aa6d7f",
 "z3/z3num.py": "d7ad7cceb560867f55dcbd87c5866e1c365fddec92faa22321bf91b60c431dee",
 "z3/z3poly.py": "fd06029418e5899b300fe3b3a300d110c8e174e633cba8b751314f22a583394e",
 "z3/z3printer.py": "714f9fa34a1da9281bdc1a98d8e89d650daca6e99cd1839d325c4d3605a99730",
 "z3/z3rcf.py": "504e0339b1bb06075c19ca52e51457716671218a2f2191d0c9754e0b75bede87",
 "z3/z3types.py": "ba728354b4a9ee40bcfbd899f405d904bc4bb023e41807044c06c318548c3080",
 "z3/z3util.py": "7087f1bbb0119e0e8f545d70cba9a21446ff267cda1289e55b3c2e4e644effd9"
}
INPUT={
 "hepta/elf_shared_abi.py": "f9afbaa95a3aa5a9163546da42b601d3ac98648d8da68e6122008e381177ed02",
 "hepta/hia_arm64_encoding_native.py": "bad86486c93a93fc5b6840a1bb289abec74b3ea04adf52fee8da0b3e329d1ec3",
 "hepta/hia_arm64_object_container_native.py": "3a9e63c7e008ee151f445a33f94bbbe2c5361b0da7196e3007545121b8dc46ee",
 "hepta/hia_arm64_scalar_lowering_native.py": "32e335c6bff858d68398ca0a6d3a3ad5eaff9617dba6809012ab96a380b75689",
 "hepta/hia_arm64_scalar_packet_native.py": "bf90ddd16fbc5d6b8d14583123b0ca5d13f5a9a1858b3a59296c6007b9325a42",
 "hepta/hia_capability_flow.py": "305b5f747761f72c57dd5ff726ef6ef1350242cbdd5524931b7548eb5d7a5587",
 "hepta/hia_capability_renaming_native.py": "ada73917685e0076a65e0015d21508677f529bdbac1a0e2375ef110ef70a51cb",
 "hepta/hia_composite_constructor_errors.py": "d19bd1da6a08a4e78994fb97005061279569c2bb865486f8707927b281a583db",
 "hepta/hia_composite_constructor_native.py": "30dfbd3d89466b102512e8d9ef547eddb5982dff3f8a1da6f0b2f56b26db889d",
 "hepta/hia_composite_function_tokens.py": "d60f6e87242d85adbf752d7a3fdebc84bfb3949b0c0d11fb338ddfae679b6906",
 "hepta/__init__.py": "43cd8172431b605cf0dde08fded7f88fce808aab7018b2b0158334c114ff7fec",
 "hepta/hia_composite_functions_errors.py": "64324171706dc1f8646b124653327bd2d84b6d1ba5f110e7f4d356993a05f604",
 "hepta/hia_composite_functions_native.py": "5937cfc67acb33e74775bb5bb96ed4d735cc282a0dbd8afdcb178fdd83de8d1d",
 "hepta/hia_composite_origin.py": "2388b658025d4ccfc626825e05ddecc9230968b53920db4ea2527596a0df0554",
 "hepta/hia_composite_outer_native.py": "acd0e3907035abf0df884746a06c0998a361182a54edc100de2f743b55f0fe37",
 "hepta/hia_composite_types_native.py": "18a7ad425674355559db78186a7bf4d993e0aff6a6e3fc45e4988ee4847905fb",
 "hepta/hia_core_admission_native.py": "0a815c2c82bcef64d7e26656cb4499df97e7f3d1edc142d9b8f522d4eb1e8624",
 "hepta/hia_core_admission_sources.py": "0d904f4b9b57de2e958e7c09f767a070e1c155efef8edf4af9d9bf0ff3964ca5",
 "hepta/hia_core_json_intake_native.py": "0f2928c207f21323c8c8422debce61341e47d001d0c312530ed6e14db0717270",
 "hepta/hia_core_json_frontend_native.py": "0096940b5354d0c846535b189fff70392ec2f71f853139fc51dffd00b0160beb",
 "hepta/hia_core_module_graph_image.py": "8441b6562181755529a60f4784a84c544935c6ceb6b4d0ceb1733a7bbc6d5359",
 "hepta/hia_function_shape_native.py": "c13520b9aa18f0fb52167e0d35f4cf67e5c57cf5b3156c881847141eb32b3bed",
 "hepta/hia_instruction_policy_native.py": "73e771f4819199849f2d6148ec9d6e6c1ad9e90c847e6f95c7f32214e5e30e23",
 "hepta/hia_json_canonical_native.py": "002480a3af657bc6d28668d742a2f94425686db294b724ccbd9fe283b503357d",
 "hepta/hia_json_decode.py": "0f122e34ed779ed7eb1e2ed43e3cba18c0e6ff342c47a2d7c83cab5e8aec2e7e",
 "hepta/hia_json_decode_native.py": "5ed167e86808547e48e0d4cf75b97d678e421dda7f388adb2bdf82b7e7e4dbca",
 "hepta/hia_json_preflight_native.py": "d5c3cefcaf95d90369bb77f1b96bf0cfde2579831ee9c1224e0d695768e50dff",
 "hepta/hia_json_preflight.py": "026841bfdc0729838e739e5943b5571ed2b3f6338747bb543e001b25b5231964",
 "hepta/hia_loaded_source.py": "5a87d223045d7d1f0042b0ccccbd1e38bb5f5619c5fa15115246a01406cc6781",
 "hepta/hia_module_core_json_intake.py": "faec2e73198d9e2bf58ce77b7e8c617603feb83f058d91a480d19a13981b4666",
 "hepta/hia_native_helpers.py": "789022ff0514877512f27fcaf330f14b1bc681f6361e65952047b7b6b8122d39",
 "hepta/hia_native_admission_io.py": "0fd10458b236c0732a5ff797bf1d1696b81ff5e45900c7006a38c244192d7f67",
 "hepta/hia_opcodes.py": "89b65445d62f2b2c1476a8b70bb7dddf432aedba9bc021793c66cdcb5e705a75",
 "hepta/hia_program.py": "be01d89f00518a23ebd229a6fa906fec9fac00607f4b451b501a37c8b61ede11",
 "hepta/hia_program_composite.py": "937e76e8c77622120cb0851a1535198e04e28eb91dbb9d53a0650dc073d50a8c",
 "hepta/hia_program_shape_native.py": "e69825796cea37b008f585d589f597cd40efa74e42ba4d8ea6dfecb8a1cffb0a",
 "hepta/hia_producer_scope_state.py": "43e5a2a38bf8f812a9947ab226bb88357b35df3f9d3761ca07f2a8bf827e96f9",
 "hepta/hia_safe_core_elf.py": "f3388eb091a0d8bc15caac3eed450d4aa57dc787c04dae6d0119662124b5f257",
 "hepta/hia_safe_core.py": "fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78",
 "hepta/hia_safe_core_leaf_elf.py": "57e177e703756efbe72d02f197c74625d28ac50347e04e29b90a5a59226ea657",
 "hepta/hia_safe_core_partitions.py": "402e96f818070b4851875636a0c2282047e333bfea474c00051ad7ecb9e12f8a",
 "hepta/hia_safe_core_selfhost_elf.py": "77ee378ef0ae40c5e92c9dea59692625683eb34be9e40f23894069262822c0a9",
 "hepta/hia_safe_core_source_calls_elf.py": "fb175d5cdcdbd7c212a3cc7e84543fa8d77887a12093ad22953871eeb25820b5",
 "hepta/hia_scalar_helper_module_frontend_native.py": "3693d597006e122c011aaf7d038b8b7be7255a771dcdd784a8a2102edd2e17f4",
 "hepta/hia_safe_core_x64.py": "dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9",
 "hepta/hia_safe_core_static_elf.py": "d02a5bb5f7e33b44701b972c13ebfd4711bd8757cefcd64c744e8f069b1c225f",
 "hepta/hia_scalar_module_object_native.py": "f99dda3a5b4c0a9f62f5e8ff6a4db254a97a844f6b855c89afcad1a7e395d39a",
 "hepta/hia_schema.py": "5fcd97ac08de8ab618f047a47388e15c543c0ec7ac109cb9666eedae670e067d",
 "hepta/hia_sha256_native.py": "0f7fd574dfcc886e559c594eccb8f2aec163154a3c61080aabe9a93332a02013",
 "hepta/hia_task_helpers_native.py": "9dc0223190e45f08f93eb01c914eed3e73d2c4d2fb2a79f4efde1b19b72f9da7",
 "hepta/hia_sha256_stream_native.py": "95557ec0f9fb9d027290213d9b7e269a4feef7c2f5c8e90348e83db5b060b2ab",
 "hepta/hia_worker_artifact_bundle.py": "614108bb085405e266d2df3dbd097b1f92101c48b3966dc1053f383bf4131440",
 "hepta/hia_worker_bundle.py": "a32cee8164ac6b3cd9062fa6e637a37dcb3a34e11b0047015c3d6af3098384dc",
 "hepta/hia_worker_scheduling_bundle.py": "112e10ed38deb987743103e5e6d2807df6a4db6b84009b0406fe9cd97890db3c",
 "checked_mul_core.py": "fdc163beea42ac90091278d6e4dc4acd739f459faf3be03cee8f5fa8767e3d13",
 "checked_mul_x64.py": "43699f64e39a67fc112ad6b5c0d1eba61b03e17b7bd2421185a4b9401df9c56c",
 "validate_ndu.py": "8434fbac2fa3d08b2860d2b9feec27fb0456582fb0ef46e9476e556bf071fc9c",
 "core.json": "fea99d354f9c46a94c1dbb68c55ec58dcf86e65c82fe1801dee147d656f971ea",
 "ndu_box_monotonicity.so": "8e1e89768c968ba059f74ba1a28a82ddb440da7820cc6673c07376d5aeb6929f",
 "ndu_box_monotonicity.o": "7980636ffc14726efc0be157e217e121ca1c497aa1facd3945c6d77ffaa345ce"
}
ORIGINAL={
 "elf_shared_abi.py": "f9afbaa95a3aa5a9163546da42b601d3ac98648d8da68e6122008e381177ed02",
 "hia_arm64_encoding_native.py": "bad86486c93a93fc5b6840a1bb289abec74b3ea04adf52fee8da0b3e329d1ec3",
 "hia_arm64_object_container_native.py": "3a9e63c7e008ee151f445a33f94bbbe2c5361b0da7196e3007545121b8dc46ee",
 "hia_arm64_scalar_lowering_native.py": "32e335c6bff858d68398ca0a6d3a3ad5eaff9617dba6809012ab96a380b75689",
 "hia_arm64_scalar_packet_native.py": "bf90ddd16fbc5d6b8d14583123b0ca5d13f5a9a1858b3a59296c6007b9325a42",
 "hia_capability_flow.py": "305b5f747761f72c57dd5ff726ef6ef1350242cbdd5524931b7548eb5d7a5587",
 "hia_capability_renaming_native.py": "ada73917685e0076a65e0015d21508677f529bdbac1a0e2375ef110ef70a51cb",
 "hia_composite_constructor_errors.py": "d19bd1da6a08a4e78994fb97005061279569c2bb865486f8707927b281a583db",
 "hia_composite_constructor_native.py": "30dfbd3d89466b102512e8d9ef547eddb5982dff3f8a1da6f0b2f56b26db889d",
 "hia_composite_function_tokens.py": "d60f6e87242d85adbf752d7a3fdebc84bfb3949b0c0d11fb338ddfae679b6906",
 "hia_composite_functions_errors.py": "64324171706dc1f8646b124653327bd2d84b6d1ba5f110e7f4d356993a05f604",
 "hia_composite_functions_native.py": "5937cfc67acb33e74775bb5bb96ed4d735cc282a0dbd8afdcb178fdd83de8d1d",
 "hia_composite_origin.py": "2388b658025d4ccfc626825e05ddecc9230968b53920db4ea2527596a0df0554",
 "hia_composite_outer_native.py": "acd0e3907035abf0df884746a06c0998a361182a54edc100de2f743b55f0fe37",
 "hia_composite_types_native.py": "18a7ad425674355559db78186a7bf4d993e0aff6a6e3fc45e4988ee4847905fb",
 "hia_core_admission_native.py": "0a815c2c82bcef64d7e26656cb4499df97e7f3d1edc142d9b8f522d4eb1e8624",
 "hia_core_admission_sources.py": "0d904f4b9b57de2e958e7c09f767a070e1c155efef8edf4af9d9bf0ff3964ca5",
 "hia_core_json_frontend_native.py": "0096940b5354d0c846535b189fff70392ec2f71f853139fc51dffd00b0160beb",
 "hia_core_json_intake_native.py": "0f2928c207f21323c8c8422debce61341e47d001d0c312530ed6e14db0717270",
 "hia_core_module_graph_image.py": "8441b6562181755529a60f4784a84c544935c6ceb6b4d0ceb1733a7bbc6d5359",
 "hia_function_shape_native.py": "c13520b9aa18f0fb52167e0d35f4cf67e5c57cf5b3156c881847141eb32b3bed",
 "hia_instruction_policy_native.py": "73e771f4819199849f2d6148ec9d6e6c1ad9e90c847e6f95c7f32214e5e30e23",
 "hia_json_canonical_native.py": "002480a3af657bc6d28668d742a2f94425686db294b724ccbd9fe283b503357d",
 "hia_json_decode.py": "0f122e34ed779ed7eb1e2ed43e3cba18c0e6ff342c47a2d7c83cab5e8aec2e7e",
 "hia_json_decode_native.py": "5ed167e86808547e48e0d4cf75b97d678e421dda7f388adb2bdf82b7e7e4dbca",
 "hia_json_preflight.py": "026841bfdc0729838e739e5943b5571ed2b3f6338747bb543e001b25b5231964",
 "hia_json_preflight_native.py": "d5c3cefcaf95d90369bb77f1b96bf0cfde2579831ee9c1224e0d695768e50dff",
 "hia_loaded_source.py": "5a87d223045d7d1f0042b0ccccbd1e38bb5f5619c5fa15115246a01406cc6781",
 "hia_module_core_json_intake.py": "faec2e73198d9e2bf58ce77b7e8c617603feb83f058d91a480d19a13981b4666",
 "hia_native_admission_io.py": "0fd10458b236c0732a5ff797bf1d1696b81ff5e45900c7006a38c244192d7f67",
 "hia_native_helpers.py": "789022ff0514877512f27fcaf330f14b1bc681f6361e65952047b7b6b8122d39",
 "hia_opcodes.py": "89b65445d62f2b2c1476a8b70bb7dddf432aedba9bc021793c66cdcb5e705a75",
 "hia_producer_scope_state.py": "43e5a2a38bf8f812a9947ab226bb88357b35df3f9d3761ca07f2a8bf827e96f9",
 "hia_program.py": "be01d89f00518a23ebd229a6fa906fec9fac00607f4b451b501a37c8b61ede11",
 "hia_program_composite.py": "937e76e8c77622120cb0851a1535198e04e28eb91dbb9d53a0650dc073d50a8c",
 "hia_program_shape_native.py": "e69825796cea37b008f585d589f597cd40efa74e42ba4d8ea6dfecb8a1cffb0a",
 "hia_safe_core.py": "fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78",
 "hia_safe_core_elf.py": "f3388eb091a0d8bc15caac3eed450d4aa57dc787c04dae6d0119662124b5f257",
 "hia_safe_core_leaf_elf.py": "57e177e703756efbe72d02f197c74625d28ac50347e04e29b90a5a59226ea657",
 "hia_safe_core_partitions.py": "402e96f818070b4851875636a0c2282047e333bfea474c00051ad7ecb9e12f8a",
 "hia_safe_core_selfhost_elf.py": "77ee378ef0ae40c5e92c9dea59692625683eb34be9e40f23894069262822c0a9",
 "hia_safe_core_source_calls_elf.py": "fb175d5cdcdbd7c212a3cc7e84543fa8d77887a12093ad22953871eeb25820b5",
 "hia_safe_core_static_elf.py": "d02a5bb5f7e33b44701b972c13ebfd4711bd8757cefcd64c744e8f069b1c225f",
 "hia_safe_core_x64.py": "dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9",
 "hia_scalar_helper_module_frontend_native.py": "3693d597006e122c011aaf7d038b8b7be7255a771dcdd784a8a2102edd2e17f4",
 "hia_scalar_module_object_native.py": "f99dda3a5b4c0a9f62f5e8ff6a4db254a97a844f6b855c89afcad1a7e395d39a",
 "hia_schema.py": "5fcd97ac08de8ab618f047a47388e15c543c0ec7ac109cb9666eedae670e067d",
 "hia_sha256_native.py": "0f7fd574dfcc886e559c594eccb8f2aec163154a3c61080aabe9a93332a02013",
 "hia_sha256_stream_native.py": "95557ec0f9fb9d027290213d9b7e269a4feef7c2f5c8e90348e83db5b060b2ab",
 "hia_task_helpers_native.py": "9dc0223190e45f08f93eb01c914eed3e73d2c4d2fb2a79f4efde1b19b72f9da7",
 "hia_worker_artifact_bundle.py": "614108bb085405e266d2df3dbd097b1f92101c48b3966dc1053f383bf4131440",
 "hia_worker_bundle.py": "a32cee8164ac6b3cd9062fa6e637a37dcb3a34e11b0047015c3d6af3098384dc",
 "hia_worker_scheduling_bundle.py": "112e10ed38deb987743103e5e6d2807df6a4db6b84009b0406fe9cd97890db3c"
}

def bind(root,m):
    for k,v in m.items():
        p=root/k
        check(p.is_file() and not p.is_symlink() and sha256(p.read_bytes()).hexdigest()==v,k)

def prove(src,lib):
    start=time.monotonic()
    bind(src,INPUT)
    bind(lib,PIN)
    sys.path[:0]=[str(src),str(lib)]
    import z3 as z
    import validate_ndu as nd
    check(nd._checker_source_identity()==ORIGINAL,'checker identity')
    check(nd._solver_identity(z)==SOLVER,'solver identity')
    check(Path(z.__file__).resolve().is_relative_to(lib),'solver source origin')
    check(Path(nd.__file__).resolve()==src/'validate_ndu.py','consumer source origin')
    t=nd.CheckedMulTheory(z,60000)
    checked,fn,blocks=nd.admit_subject((src/'core.json').read_bytes())
    def data(k):return (src/('ndu_box_monotonicity.'+k)).read_bytes()
    binding=nd.bind_final_artifact(data('o'),data('so'),fn['name'])
    t.arguments(fn)
    check(len(t.words)==5 and t.loan is None,'input model')
    reference=t.reference(fn,blocks,None)
    machine=nd.CheckedMulExecutor(t,binding,t.words,t.loan)
    mul=sum(v.op=='mul_u64_rcx' for v in machine.code.values())
    check(mul==12,'12 unsigned products')
    observed=machine.run()
    assumptions=[z.UGE(machine.sp,16384),z.ULE(machine.sp,(1<<64)-16),machine.sp&t.bv(15)==8]
    rc,ra,rv,rm=t.merge(reference)
    mc,ma,mv,mm=t.merge(observed)
    false=z.BoolVal(False,ctx=t.ctx)
    def refinement(a,b,c):
        return z.Or(ra!=a,z.And(z.Not(ra),rv!=b),rm!=c)
    obligations=[z.BoolVal(True,ctx=t.ctx),z.Or(*machine.faults,false),
        z.Or(*machine.abi_faults,false),z.Or(z.Not(rc),z.Not(mc)),refinement(ma,mv,mm)]
    check(len(obligations)==len(nd.ARTIFACT_OBLIGATIONS)==len(META)==5,'inventory')
    def script(formula):
        solver=z.Solver(ctx=t.ctx)
        solver.set(timeout=15000)
        solver.add(*assumptions,formula)
        return solver.sexpr()+'\n(check-sat)\n'
    def discharge(q,expected):
        text,cuts=abstract(q)
        chosen=text if cuts else q
        if expected=='sat':check(not cuts,'sat requires exact semantics')
        trial=z.Solver()
        trial.set(timeout=10000)
        trial.from_string(chosen)
        result=str(trial.check())
        check(result==expected,'unexpected '+result)
        t.check_time()
        return dict(observed=result,products=len(cuts),occurrences=sum(w[2] for w in cuts),
                    transformed=sha256(chosen.encode()).hexdigest())
    rows=[]
    for i,v in enumerate(obligations):
        path,oid,h,e=META[i]
        name,expect=nd.ARTIFACT_OBLIGATIONS[i]
        check(path.endswith(name+'.smt2') and e==expect,'obligation identity')
        q=script(v)
        actual=sha256(q.encode()).hexdigest()
        check(actual==h,'query identity '+str(i)+' '+actual+' '+h)
        rows.append(dict(original=h,obligation=name,**discharge(q,e)))
    # Controls at an invalid n. Restrict only the negative controls to this witness.
    zero=t.bv(0)
    one=t.bv(1)
    fixed=[word==zero for word in t.words]
    def control(v):
        s=z.Solver(ctx=t.ctx)
        s.set(timeout=2000)
        s.add(*assumptions,*fixed,v)
        a=str(s.check())
        check(a=='sat','control '+a)
        return a
    mutations=[control(refinement(z.Not(ma),mv,mm)),control(refinement(ma,mv+one,mm)),
        control(refinement(ma,mv,z.Store(mm,zero,z.Select(mm,zero)^z.BitVecVal(1,8,ctx=t.ctx))))]
    bind(src,INPUT)
    bind(lib,PIN)
    check(nd._checker_source_identity()==ORIGINAL and nd._solver_identity(z)==SOLVER,'changed')
    elapsed=time.monotonic()-start
    check(elapsed<60,'timeout')
    return dict(subject=nd.SUBJECT,solver=SOLVER,checker_inputs=len(INPUT),subject_calls=0,
        source_paths=len(reference),machine_paths=len(observed),machine_instructions=len(machine.code),
        steps=machine.steps,mul=mul,queries=rows,changed_abort_return_memory_at_zero=mutations,
        elapsed_seconds=elapsed,max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        original_runner_modified=False,unproved=list(nd.UNPROVED_OBLIGATIONS))

if __name__=='__main__':
    check(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,'use -I -B -S')
    for tag,bound in ((resource.RLIMIT_AS,536870912),(resource.RLIMIT_CPU,60)):
        lo,hi=resource.getrlimit(tag)
        resource.setrlimit(tag,(min(lo,bound) if lo!=-1 else bound,min(hi,bound) if hi!=-1 else bound))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<10:os.nice(10-os.getpriority(os.PRIO_PROCESS,0))
    print(json.dumps(prove(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()),
        indent=2,sort_keys=True,allow_nan=False))
