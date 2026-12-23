"""Complete saved checkpoints/layouts; no seed or neural forward replay."""
from audit_state import verify_checkpoint
from eval_common import *


def verify_delta(initial,head8,layout):
    need(len(initial)==len(head8)==3308588,'Complete827147 parameter words')
    need(initial[:OFFSET]==head8[:OFFSET] and initial[END:]==head8[END:],
         'Every nontext-head parameter byte identical')
    rows={row['name']:row for row in layout['layout']}
    need(len(rows)==19,'All19 complete checkpoint blocks')
    a,b=(rows[name] for name in ('base.head0_w','base.head0_b'))
    need(a['offset']==OFFSET and a['bytes']==1052672 and b['offset']==1110220
         and b['bytes']==65792 and b['offset']+b['bytes']==END,'Exact full text-head replacement')
    flow=rows['base.flow1_w']
    need(flow['shape']==[32,44] and flow['bytes']==32*44*4,'Original flow matrix')
    for row in range(32):
        start=flow['offset']+4*(44*row+21)
        need(initial[start:start+64]==b'\0'*64 and head8[start:start+64]==b'\0'*64,
             'All512 feedback-column F32 words stay positive zero')
    return dict(all_nonhead_parameter_bytes_equal=True,
        text_head_span=dict(offset=OFFSET,bytes=LENGTH,end_exclusive=END),
        flow_feedback_columns=[21,37],flow_feedback_word_count=512,
        flow_feedback_all_positive_zero=True,specific_frozen_model_premise=True,
        neural_values_independently_replayed=False)


def verify(bundle,config,report):
    raw,layouts,checked={},{},{}
    for label in LABELS:
        raw[label]=bundle.read('checkpoints/'+label+'.f32le')
        lr=bundle.read('checkpoints/'+label+'.layout.json',16384)
        need(identity(raw[label])==CHECKPOINTS[label] and identity(lr)==LAYOUTS[label],
             'Exact original full checkpoint/layout identities')
        layouts[label]=parse(lr)
        checked[label]=verify_checkpoint(raw[label],layouts[label],'phase_trainable')
    need({k:v for k,v in layouts['initial'].items() if k!='sha256'}==
         {k:v for k,v in layouts['head8'].items() if k!='sha256'},'Other layout fields unchanged')
    delta=verify_delta(raw['initial'],raw['head8'],layouts['initial'])
    span_raw=bundle.read('evidence/head8-head0-span.original.f32le')
    desc_raw=bundle.read('evidence/checkpoint-reconstruction.original.json',16384)
    need(len(span_raw)==LENGTH and span_raw==raw['head8'][OFFSET:END]
         and raw['initial'][:OFFSET]+span_raw+raw['initial'][END:]==raw['head8'],
         'Whole lossless reconstructed bytes')
    span=dict(offset=OFFSET,bytes=LENGTH,end_exclusive=END,
              blocks=['base.head0_w','base.head0_b'],sha256=sha(span_raw))
    expected=dict(schema='lossless-initial-plus-fixed-head0-span-v1',
        original_archive=ORIGINAL_TRAIN_ARCHIVE,initial=INITIAL,head8=HEAD8,layouts=LAYOUTS,
        span=span,non_span_original_bytes_equal=True,all_layout_metadata_except_sha_equal=True)
    need(parse(desc_raw)==expected,'Exact reconstruction descriptor')
    inputs={r['name']:{k:r[k] for k in ('bytes','sha256')} for r in config['private_input_files']}
    private={'initial.f32le':identity(raw['initial']),
        'initial.layout.json':LAYOUTS['initial'],'head8.layout.json':LAYOUTS['head8'],
        'head8-head0-span.f32le':identity(span_raw),'checkpoint-reconstruction.json':identity(desc_raw)}
    need(all(inputs[n]==v for n,v in private.items()),'Native private byte bindings')
    proof=dict(schema='fixed-pair-complete-checkpoint-reconstruction-proof-v1',
        original_archive=ORIGINAL_TRAIN_ARCHIVE,private_input_identities=private,
        full_initial_identity=INITIAL,full_head8_identity=HEAD8,span=span,
        complete_layout_identities=LAYOUTS,all_layout_metadata_except_sha_equal=True,
        non_span_reconstructed_bytes_equal=True,original_packer_non_span_comparison_claim=True,
        full_expected_checkpoint_sha_is_admission=True,ML_imported_by_reconstruction=False,
        floating_parameter_values_decoded=False,ML_modules_absent_before_and_after=True)
    need(read_json(bundle,'checkpoint_reconstruction.json',32768)==proof
         and report['complete_checkpoint_reconstruction']==proof,
         'Exact saved pre-ML reconstruction proof')
    roundtrips=[]
    for label in LABELS:
        before=read_json(bundle,'roundtrips/'+label+'.before.json',16384)
        expected=dict(label=label,checkpoint=bundle.files['checkpoints/'+label+'.f32le'],
            layout=bundle.files['checkpoints/'+label+'.layout.json'],
            full_before_identity=CHECKPOINTS[label],full_roundtrip_before=True,
            phase_train_body_preserved=True,original_parameter_requires_grad_preserved=True)
        need(before==expected,'Exact recorded pre-evaluation roundtrip')
        after=read_json(bundle,'roundtrips/'+label+'.after.json',16384)
        expected.update(full_after_identity=CHECKPOINTS[label],full_parameter_bytes_unchanged=True,
            full_layout_unchanged=True,actual_calls=CALLS)
        need(after==expected,'Exact recorded post-evaluation roundtrip')
        roundtrips.append(after)
    need(report['checkpoint_roundtrips']==roundtrips,'Both complete report roundtrips')
    init=read_json(bundle,'initialization.json',65536)
    need(set(init)=={'seed','generator_before_hex','generator_after_hex','data_sampling','initial_fusion',
         'parameters','initializer_draw_plan','phase_body_seed','fixed_trainable_initial_words_checked'}
         and type(init['seed']) is int and init['seed']==3126701
         and type(init['phase_body_seed']) is int and init['phase_body_seed']==2029249005
         and type(init['parameters']) is int and init['parameters']==827123
         and init['data_sampling'] is False and init['fixed_trainable_initial_words_checked'] is True
         and init['initial_fusion']=='typed-text-image-audio-video-4x768-to-4x4-v2'
         and init['initializer_draw_plan']=='V1 shapes/order; adapter row blocks, omit mask columns',
         'Original initialization metadata; seed is not replayed')
    for key in ('generator_before_hex','generator_after_hex'):
        value=init[key]
        need(type(value) is str and 0<len(value)<=32768 and len(value)%2==0
             and all(c in '0123456789abcdef' for c in value),'Canonical saved RNG-state hex')
    return dict(passed=True,checkpoints=checked,delta=delta,
        reconstruction_independently_rebuilt_from_original_bytes=True,
        seed_replayed=False,neural_forward_replayed=False,
        recorded_roundtrip_execution_independently_observed=False,
        producer_pre_ML_timing_and_absence_independently_observed=False)
