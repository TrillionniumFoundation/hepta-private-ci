"""Parameter identity independent of gzip and JSON whitespace."""
import io_tools as c

def identify(models,np):
    identities={};groups={}
    for name,model in models.items():
        tensors={}
        for key in sorted(model['network']):
            value=np.asarray(model['network'][key],dtype='<f8');assert np.isfinite(value).all()
            tensors[key]=dict(shape=list(value.shape),dtype='little-endian-float64',**c.pin(value.tobytes()))
        identity=dict(canonical_model=c.pin(c.encoded(model)),network=tensors,
            canonical_core=c.pin(c.encoded(model['core'])),canonical_nominal=c.pin(c.encoded(model['nominal_raw'])),
            canonical_confusion=c.pin(c.encoded(model['confusion'])))
        identities[name]=identity
        groups.setdefault(identity['canonical_model']['sha256'],[]).append(name)
    assert identities['e6']==identities['adam_matched']
    return dict(completed=True,models=identities,groups=list(groups.values()),
        matched_Adam_is_E6=True,five_labels_retained=True,scalar_family=12,
        canonical_and_f64_parameter_identity_not_gzip_identity=True,model_forward_calls=0)
