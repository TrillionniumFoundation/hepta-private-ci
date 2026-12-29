"""Assemble test modules from pinned upstream test sources and public APIs only."""
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
READ=lambda name:(HERE/name).read_text()

def take(text,start,end):
    a=text.index(start)
    return text[a:text.index(end,a+len(start))]

def subs(text,*changes):
    for a,b in changes:
        if text.count(a)!=1:raise ValueError(('anchor',a,text.count(a)))
        text=text.replace(a,b)
    return text

def rep(text,start,end,value):
    return subs(text,(take(text,start,end),value))

def catalog(roots,blob):
    data={}
    for key,files in [
        ('current',['tests/support/frozen_credit_objective.rs','tests/authbus_text_product.rs',
                    'src/prompt_runtime_tests.rs','src/native_terminal_owners_test_support.rs']),
        ('main',['src/intelligence_product_tests.rs','src/intelligence_evaluation_tests.rs']),
        ('latest',['src/intelligence_product.rs']),
    ]:
        for item in files:
            value=(Path(roots[key])/'codex-rs/hepta-agentd'/item).read_text()
            data[item]=(key,blob(value.encode()),value)
    return data

def assemble(roots,blob):
    data=catalog(roots,blob)
    manifest={k:list(v[:2]) for k,v in data.items()}
    assert manifest==json.loads(READ('sources.json'))
    def get(k):
        return data[k][-1]
    def mod(name,text):return 'mod '+name+' {\n'+text+'\n}\n'
    f=get('tests/support/frozen_credit_objective.rs')
    a=get('tests/authbus_text_product.rs')
    record=READ('record.rs')+take(a,'fn write_trust(','fn signed_text(')+take(a,'fn hex(','fn assert_server_rejection(')
    record+=f[f.index('const FROZEN_TEST_PROFILE:'):]
    # Use the upstream test credentials throughout. The objective is freshly compiled.
    o=get('src/native_terminal_owners_test_support.rs')
    o=o[:o.index('pub(crate) fn decision(')]
    o=subs(o,('    now: u64,\n) -> TestResult<(LedgerWriter, Signing)>',
              '    now: u64, objective_digest:Digest32,\n) -> TestResult<(LedgerWriter, ActivatedLearningTrustV1, Signing)>'),
         ('objective_digest: digest("native-objective"),','objective_digest,'),
         ('    let verifier = Arc::new(activated.verifier().clone());',
         '''    let independent = activate_learning_trust(&root, second_copy, None, now)?;
    assert_eq!(activated.distribution_digest(),independent.distribution_digest());
    let verifier = Arc::new(activated.verifier().clone());'''),
         ('    let activated = activate_learning_trust','    let second_copy=distribution.clone();\n    let activated = activate_learning_trust'),
         ('        writer,\n        Signing {','        writer,independent,\n        Signing {'))
    o=o.replace('authority_epoch: 7,','authority_epoch: 11,')
    # Construct one selected-candidate qualification using this same trust.
    e=get('src/intelligence_evaluation_tests.rs')
    evaluation=e[:e.index('fn principal(')]+take(e,'fn fold(','fn sign(')+'''
use codex_hepta_agentd::{AgentdSignedEvaluationV1,AgentdEvaluationBindingV1,intelligence_evaluation_binding_payload_v1};
pub fn material(binding:&AgentdEvaluationBindingV1,s:&crate::owners::Signing)->AgentdSignedEvaluationV1{
    let generator=s.principals[0].clone();
    let evaluator=s.principals[2].clone();
    let objective_digest=binding.objective_digest;
    let dataset_digest=digest("dataset");
    let estimand_digest=digest("qualification-estimand");
    '''+take(e,'let roles = vec![MetricRoleContractV2','let trust_definition = LearningEvidenceTrustV1')+'''
    let payload=evaluation_signing_payload_v2(&bundle,&roles).unwrap();
    let evidence=SignedEvaluationEvidenceV1 {
        generator_plan:s.sign(LearningEvidenceRoleV1::Generator,bundle.frozen_plan.plan_digest.as_array()).unwrap(),
        evaluator_bundle:s.sign(LearningEvidenceRoleV1::Evaluator,&payload).unwrap(),
    };
    let binding=intelligence_evaluation_binding_payload_v1(binding,&evidence).unwrap();
    let use_attestation=s.sign(LearningEvidenceRoleV1::Evaluator,&binding).unwrap();
    AgentdSignedEvaluationV1 {bundle,roles,evidence,use_attestation}
}
'''
    # The registration database is closed before Agentd opens its normal owner.
    p=get('src/prompt_runtime_tests.rs')
    registration=take(p,'use codex_hepta_prompt_optimizer::canonical::*;','struct ByteTokenizer;')+'''
use codex_hepta_prompt_registry::DurablePromptRegistry;
use std::path::Path;
pub struct Registration {
    pub registry:Digest32,
    pub tuple:PromptModelTupleV2,
    pub binding:PromptRealizationBindingV2,
}
pub fn register(base:&Path,home:&Path,prompt:&str)->Registration {
    let registry_root=home.join("prompt-registry");
    let authority_root=base.join("prompt-authority");
    let payload=prompt.as_bytes();
    let item:serde_json::Value=serde_json::from_str(&prompt[5..]).unwrap();
    let model_digest:Digest32=item["weights"].as_str().unwrap().parse().unwrap();
    let mut registry=DurablePromptRegistry::open_state_dir(&registry_root,16_384).unwrap();
    '''+take(p[p.index('fn named_agentd_pipeline'):],'let factor = PromptFactor {','    let logical_now = 100_u64;')+'''
    Registration {registry:registry.registry().unwrap().snapshot_digest(),tuple,binding:realization}
}
'''
    registration=rep(registration,'        let mut registry = pipeline','        registry\n            .register_factor','')
    registration=subs(registration,('model_id: id("model:agentd-product"),','model_id: id("mock-model"),'),
                 ('model_digest: digest("model:agentd-product"),','model_digest,'),
                 ('role: PromptRoleV2::DeveloperInstruction,','role: PromptRoleV2::UserTemplate,'),
                 ('"inspect evidence before mutation".to_owned()','"evaluate a synthetic numeric request".to_owned()'))
    s=get('src/intelligence_product_tests.rs')
    product='''use codex_hepta_agentd::*;
use codex_hepta_types::{StableId,Digest32,Generation};
use codex_hepta_intelligence_eval::EvaluationRequest;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_context_compiler::CompilationRequest;
use codex_hepta_ndu::{ContributionSet,EvaluationPolicyV1,ScalarizationProfile,UtilityProfile};
use codex_hepta_neuron::{SparseConfig,SparseTick,sparse_tick};
use codex_hepta_prompt_optimizer::OptimizationRequest;
use codex_hepta_learning_ledger::RunStartRecordV1;
use crate::registered::Registration;
'''+take(s,'use codex_hepta_context_compiler::ContextItem;','fn resource_axis(')
    product+=take(get('src/intelligence_product.rs'),'fn authority_signing_payload(','fn verify_authority_file(')
    product+=take(s,'fn owner_bindings()', 'struct Fixture {')
    for name in ('owner_bindings','write_authority_file','authority_verifier'):
        product=product.replace('fn '+name+'(','pub fn '+name+'(')
    product=subs(product,('key_digest: digest(&format!("{owner}:key")),','''key_digest: if owner=="learning.eval" {
            Digest32::of_bytes(&SigningKey::from_bytes(&[33;32]).verifying_key().to_bytes())
        } else {digest(&format!("{owner}:key"))},'''))
    product+='''
pub fn prepare(material:&AgentdCanonicalObjectiveMaterialV1<'_>,record:&RunStartRecordV1,reg:&Registration)
    ->(CanonicalIntelligenceRunRequestV1,AgentdIntelligenceOwnerInputsV1) {
    let owners=owner_bindings();
    let profile=material.objective_profile().clone();
    let envelope=material.objective_envelope().clone();
    let objective_context=material.objective_context().clone();
    let objective_digest=record.snapshot.objective_digest;
    '''+take(s,'let utility_profile = UtilityProfile {','        owners,\n    }\n}')+'''
    )
}
'''
    product=rep(product,'    let prompt_registry = digest(', '    let intuition_candidates', '''
    let binding=&reg.binding;
    let prompt_request=OptimizationRequest {
        decision_id:id("prompt-decision"),objective_digest,registry_snapshot_digest:reg.registry,
        budget:2048,maximum_selected:1,
        candidates:vec![PromptCandidate{
            candidate_id:id("prompt.physical"),factor_id:binding.factor_id.clone(),
            realization_id:binding.realization_id.clone(),admitted:true,legal:true,expected_gain:FixedQ32::ONE,
            cost:u64::from(binding.token_cost),registry_digest:reg.registry,support_digest:binding.digest(),
        }],
    };
''')
    product=rep(product,'        token_budget: 16,','    let evaluation_request = EvaluationRequest',
                '        token_budget: 2048,items:Vec::new(),\n    };\n')
    product=product.replace('id("run:agentd-intelligence")','record.snapshot.run_id.clone()')
    product=product.replace('support_digest: digest("action-support")','support_digest: binding.digest()')
    product=subs(product,('body_generation: generation(7),','body_generation: generation(record.snapshot.generation),'),
                 ('    Fixture {\n        request: CanonicalIntelligenceRunRequestV1 {','    (CanonicalIntelligenceRunRequestV1 {'),
                 ('        inputs: AgentdIntelligenceOwnerInputsV1 {','        AgentdIntelligenceOwnerInputsV1 {'))
    return ''.join(mod(n,v) for n,v in [('record',record),('owners',o),('registered',registration),('evaluation',evaluation),('product',product),('port',READ('port.rs'))])
