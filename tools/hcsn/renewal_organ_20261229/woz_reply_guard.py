"""Optional source-consistency check. Uses only the independent grammar and reference.
No action is authorized. True means the text exactly reflects the declared snapshots.
"""
import woz_reply_parse as grammar
import woz_reply_ref as spec

__all__=['supports']


def _canonical(x):
    return (type(x) is dict and len(x)<=8 and
            all(type(k) is str and k in spec.VALID and type(v) is str and v in spec.VALID[k]
                for k,v in x.items()))


def supports(text,visible,service,action,lang='zh',*,previous=None):
    """Only a nonempty, exactly grounded controlled sentence can pass."""
    if (not _canonical(visible) or (previous is not None and not _canonical(previous))
            or (action=='correct' and previous is None)
            or type(service) is not str or service not in spec.SERVICES
            or type(action) is not str or action not in spec.ACTS
            or type(lang) is not str or lang not in spec.LANGS):
        return False
    parsed=grammar.parse(text)
    if parsed is None:
        return False
    return parsed==spec.expected(visible,previous or {},service,action,lang)
