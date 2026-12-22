"""Route a request to the Laya checkpoint best suited to it.

Three checkpoints, measured on a shared benchmark (17,416 questions, one T4, identical questions
per model -- see the repository's benchmark notebook):

  english          convaiinnovations/laya                421M  ModernBERT-large, 512 tokens
  multilingual     convaiinnovations/laya-multilingual   322M  mmBERT-base, 1024 tokens, 100+ langs
  typed-decisions  convaiinnovations/laya-typed-decisions 421M  ModernBERT-large, 1024 tokens,
                                                                fine-tuned on the typed-decisions
                                                                workflows

Why routing is worth it -- accuracy by language family:

                      english   multilingual
  MASSIVE intent  en    0.783       0.657        <- English checkpoint wins
  MASSIVE intent  non-en 0.306      0.451
  XNLI            en    0.860       0.843
  XNLI            non-en 0.521      0.731        <- +21 points for multilingual
  English suites        0.684       0.619

The English checkpoint does not gently degrade off English, it collapses: on 20-option MASSIVE
intent it scores 0.100 on Hindi and 0.103 on Korean, against 0.050 for random guessing -- and it
reports high confidence while doing so (ECE 0.855 on Hindi). Script detection is therefore the
primary routing signal.

`typed-decisions` is never selected automatically unless you opt in with
`auto_task_detection=True` or pass `task="typed_decisions"`: it is fine-tuned on four specific
synthetic workflows and should not be a silent default.
"""
import contextvars
import gc
import inspect
import json
import os
import re
import threading
import time
import warnings
from collections.abc import Sequence as SequenceABC
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from .confidence import apply_confidence_gate, check_min_confidence
from .hooks import (
    HookRegistry, PredictContext, aggregate_usage, compose_hooks, dispatch, normalise_hooks,
    validate_timeout,
)
from .hooks import _SKIP_DEFAULTS
from .lang import analyse

# The hub repo bundles all three checkpoints; only the requested subfolder is downloaded.
BUNDLE_REPO = "convaiinnovations/laya"
DEFAULT_MODELS = {
    "english": (BUNDLE_REPO, None),
    "multilingual": (BUNDLE_REPO, "multilingual"),
    "typed-decisions": (BUNDLE_REPO, "typed-decisions"),
}

# The same checkpoints also live in their own repos, for anyone who prefers them.
STANDALONE_MODELS = {
    "english": "convaiinnovations/laya",
    "multilingual": "convaiinnovations/laya-multilingual",
    "typed-decisions": "convaiinnovations/laya-typed-decisions",
}


def _repo_str(spec):
    """Human-readable id for a model spec: 'repo' or 'repo/subfolder'."""
    repo, sub = _split(spec)
    return "%s/%s" % (repo, sub) if sub else repo


def _split(spec):
    """Normalise a model spec to (repo_or_path, subfolder)."""
    if isinstance(spec, (tuple, list)):
        repo, sub = (list(spec) + [None])[:2]
        return repo, sub
    return spec, None

# Aliases people are likely to type.
_ALIASES = {
    "en": "english", "laya": "english", "default": "english",
    "multi": "multilingual", "ml": "multilingual", "laya-multilingual": "multilingual",
    "typed": "typed-decisions", "typed_decisions": "typed-decisions",
    "laya-typed-decisions": "typed-decisions", "decisions": "typed-decisions",
}

# Question-id signatures of the four typed-decisions workflows, used only when
# auto_task_detection is enabled.
_TYPED_DECISION_WORKFLOWS = {
    "agent_trace_observability": {"action", "needs_review", "outcome", "risk", "urgency"},
    "customer_service": {"action", "category", "churn_risk", "needs_human", "urgency"},
    "invoice_processing": {"discrepancy_severity", "disposition", "duplicate", "matches_order", "urgency"},
    "security_incidents": {"credential_compromise", "disposition", "severity", "true_positive", "urgency"},
}

# What a caller may name a checkpoint of their own, once `canonical_name` has trimmed and
# lowercased it (so `Papers` is registered as `papers`): letters, digits, `.`, `_` and `-`, starting
# with a letter or digit. No `/`, because a Hub id or a path is a source, not a name.
_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def canonical_name(name: Any) -> str:
    """Trim, lowercase and resolve an alias, without asking whether the result names a checkpoint.

    The spelling half of :func:`normalise_name`. `Router.resolve` applies it and then checks the
    Router's own registry, which holds the built-in checkpoints plus any the caller registered;
    `normalise_name` applies it and checks the built-in table alone.
    """
    key = str(name).strip().lower()
    return _ALIASES.get(key, key)


class RouteDecision(dict):
    """The routing outcome: which model, why, and what was detected.

    Behaves as a dict so it serialises straight into an API response.
    """

    @property
    def model(self) -> str:
        return self["model"]

    @property
    def reason(self) -> str:
        return self["reason"]

    def __repr__(self):
        return "RouteDecision(model=%r, reason=%r)" % (self["model"], self["reason"])


def normalise_name(name: str) -> str:
    """Canonical name of a built-in checkpoint, or ValueError.

    This is the registry of the checkpoints the package ships. A Router may know more -- the
    checkpoints registered on it with `Router(models=...)` or `Router.register` -- and resolves
    names through `Router.resolve`, which accepts those too. Code with no Router at hand (the CLI's
    `--model`, `laya.load`) keeps using this one.
    """
    key = canonical_name(name)
    if key not in DEFAULT_MODELS:
        raise ValueError("unknown model %r; choose one of %s (or an alias: %s)"
                         % (name, sorted(DEFAULT_MODELS), sorted(_ALIASES)))
    return key


def resolve_model_spec(name: str) -> Optional[Tuple[str, Optional[str]]]:
    """Registry spec for a checkpoint name or alias, or None when it is not one.

    The non-raising sibling of :func:`normalise_name`, for callers that also accept
    things the registry knows nothing about -- a Hub repo id, a local directory, an
    ONNX export. Those pass through untouched; a name or alias the registry does know
    resolves to its ``(repo, subfolder)`` pair, so ``load("typed-decisions")`` and
    ``Router(model="typed-decisions")`` name the same checkpoint from one table.
    """
    try:
        key = normalise_name(name)
    except ValueError:
        return None
    return tuple(_split(DEFAULT_MODELS[key]))


def match_typed_decisions_workflow(questions: Dict[str, Any]) -> Optional[str]:
    """Name of the typed-decisions workflow whose question ids these are, else None.

    Requires an exact id-set match, so an unrelated schema that happens to contain 'urgency'
    is never captured.
    """
    ids = set(questions or {})
    for wf, sig in _TYPED_DECISION_WORKFLOWS.items():
        if ids == sig:
            return wf
    return None


def _question_schema(questions: Dict[str, Any]) -> str:
    """Order-sensitive signature of a question schema, for sharing forward passes.

    sort_keys=False keeps insertion order significant at every nesting level, because
    option order is positional in render_options. default=str matches render_criterion's
    tolerance, so schemas that render identically still share a group.
    """
    return json.dumps(questions, sort_keys=False, ensure_ascii=False, default=str)


# Subtags that mean "the English checkpoint can read this". Routing needs one bit -- is this
# English Latin text, or something the English checkpoint cannot read -- not a language id, so
# every other code that names a language resolves to the multilingual checkpoint.
_ENGLISH_SUBTAGS = ("en", "eng", "english")

# Codes that are valid `$LANG` values but name no language, so they answer nothing about the
# state. `C`, `POSIX` and `C.UTF-8` are what minimal images ship -- `C.UTF-8` is the default
# `LANG` in the official Python image, which is where `laya-serve` runs -- and the ISO 639-2
# special codes say the same thing in the standard's own vocabulary: `und` undetermined,
# `zxx` no linguistic content, `mul` multiple languages. They abstain, which is what the blank
# case below already does, rather than forcing the multilingual checkpoint on English text.
_LANGUAGE_AGNOSTIC_CODES = ("c", "posix", "und", "zxx", "mul")


def _english_from_code(value: Any) -> Optional[bool]:
    """True/False for a language code, or None when the code identifies nothing.

    Accepts the forms a caller is likely to have to hand: `"en"`, `"EN"`, `"en-US"`, the
    POSIX `"en_US"` (which `$LANG` holds), and `"en_US.UTF-8"`. `None` here means "no usable
    hint", which is what lets a language-identification model abstain -- and it is also what a
    code that names no language returns, so `LANG=C` falls through to detection instead of
    pinning every request to one checkpoint.
    """
    if value is None:
        return None
    code = str(value).strip().lower()
    if not code:
        return None
    code = code.split(".", 1)[0]                       # en_US.UTF-8 -> en_US
    primary = code.replace("_", "-").split("-", 1)[0]  # en_US -> en
    if not primary or primary in _LANGUAGE_AGNOSTIC_CODES:
        return None
    return primary in _ENGLISH_SUBTAGS


def _takes_lang(fn) -> bool:
    """Whether `fn` can be given `lang=` as a keyword, read from its signature.

    The same predicate `laya.evals` uses for the optional arguments it forwards (`_takes_lang`'s
    `sort_by_length` and `min_confidence` siblings), with two differences worth naming:

    * The kind is checked, not just the name: a positional-only `lang` (`..., lang, /`) or a
      `*lang` cannot be passed as a keyword, so neither counts. A `**kwargs` forwarder does count,
      because whatever it forwards to is the real entry point, and a decorator built with
      `functools.wraps` is followed through to that entry point (`inspect.signature`'s default).
    * A callable whose signature `inspect` cannot produce is given the argument, where
      `laya.evals` withholds it. Opposite defaults for opposite stakes: `sort_by_length` is an
      optimisation whose absence changes no answer, while dropping a `lang` silently changes which
      language the document is read as. Passing it is also exactly what the Router did before, so
      it is the no-change branch. `Exception` rather than `(TypeError, ValueError)` for the same
      reason: `inspect.signature` reads `__signature__`, which is arbitrary code that can raise
      anything, and a deployer's agent must not become uncallable because its signature is
      awkward to introspect. (A `__call__` object is not this case: `inspect` reads its `__call__`
      and it is handled like any other signature.)
    """
    try:
        params = inspect.signature(fn).parameters.values()
    except Exception:                      # see above: any failure to introspect means "unknown"
        return True
    return any((p.name == "lang" and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY))
               or p.kind is p.VAR_KEYWORD for p in params)


class _ScanLong:
    """The scan `Router.predict_long` asks `predict` to run instead of `system_one`.

    This was a start hook, appended after every other one, and being a hook is what made the scan
    inherit the caller's hook machinery: `hooks_timeout` bounded laya's own inference and aborted
    it, so any timeout shorter than the scan failed the call (measured: a ~4 s scan failed at both
    `hooks_timeout=0.5` and `2.0`), `hooks_concurrent=False` held the hooks lock across the whole
    forward pass instead of across each hook, `_SKIP_DEFAULTS` had not been entered yet so every
    process-wide default hook fired a second time, and an error from the scan was swallowed under
    `hooks_raise=False`, answering a single window where a scan was asked for. It is a plain
    command object now, and `predict` runs it after the start chain returns.

    Everything it reads, it reads from `ctx` at the moment it runs, which is what keeps this
    equivalent to the hook it replaces: `ctx.agent` rather than the agent `predict` resolved, and
    `ctx.decision` for the detected language, both of which a start hook can still have rewritten.
    `predict` runs it last and only when nothing else has answered, so a hook that called
    `ctx.skip(...)` or rewrote the state/questions wins exactly as before.
    """

    def __init__(self, window, stride, aggregate, batch_size, lang):
        self.window = window
        self.stride = stride
        self.aggregate = aggregate
        self.batch_size = batch_size
        self.lang = lang

    def run(self, ctx):
        """Scan `ctx.states[0]` on `ctx.agent`, or refuse plainly when that agent cannot."""
        agent = ctx.agent
        scan = getattr(agent, "predict_long", None)
        if scan is None:
            raise TypeError(
                "%s has no predict_long, so a state longer than its window cannot be scanned; "
                "the PyTorch Agent and ONNXAgent implement it, and an agent attached by hand needs "
                "it too" % type(agent).__name__
            )
        lang = self.lang
        if lang is None:
            lang = ((ctx.decision or {}).get("detection") or {}).get("language")
        kwargs = {"window": self.window, "stride": self.stride, "aggregate": self.aggregate,
                  "batch_size": self.batch_size}
        # `lang` is passed only to an entry point whose signature takes it -- the check
        # `laya.evals` already makes for the arguments it forwards. Deciding this from the
        # signature rather than from a `TypeError` matters here: catching the error cannot tell
        # `predict_long` refusing `lang` from something deeper inside it refusing `lang`, so a
        # retry would re-run the whole scan, drop the caller's language, and answer as if nothing
        # had happened. Nothing is caught, so every error the scan raises is the caller's to see.
        if _takes_lang(scan):
            kwargs["lang"] = lang
        elif lang is not None:
            # What reaches the log line is bounded, and so is the work of building it, because
            # `lang` is caller data: `serve.py` type-checks it but does not cap its length, and the
            # library entry point does not even do that. So an exact `str` is sliced to 32
            # characters BEFORE it is rendered -- slicing the value rather than the rendered text,
            # because a `str` subclass can report `len() == 2` with a megabyte of `__repr__`, and
            # because slicing a subclass would run the subclass's `__getitem__` -- and anything
            # else is a constant. Not even its type name: `__name__` is a writable slot on any heap
            # type and a metaclass can make it a property that returns a megabyte, returns an
            # object whose `__str__` then runs, or simply raises. A constant has no such reach.
            # `repr` on the `str` branch is not decoration -- it is what escapes NUL and
            # ANSI escapes out of the value, so a terminal-injection payload in `lang` reaches a
            # log inert. Simplifying it to `%s` would be a regression, not a tidy-up.
            if type(lang) is str:
                shown = repr(lang[:32]) + ("..." if len(lang) > 32 else "")
            else:
                shown = "<not a string>"
            warnings.warn(
                "laya: Router.predict_long: %s.predict_long has no `lang` parameter, so the %s "
                "language %s is not reaching it and the scan runs without it"
                % (type(agent).__name__,
                   "requested" if self.lang is not None else "detected", shown),
                # 4, not 2: the frames from here are `run` -> `predict` -> `predict_long` -> the
                # caller, so 2 points inside this file. That is not only the wrong attribution --
                # the default "once per location" filter keys its registry on the frame this picks,
                # so at 2 a process that drops the same language at twenty call sites would warn
                # once and stay silent for the rest of its life.
                RuntimeWarning, stacklevel=4)
        return scan(ctx.states[0], ctx.questions, **kwargs)


# How `predict_long` reaches `predict` without widening `predict`'s signature: a parameter there is
# public API -- `tests/test_serve.py` asserts `predict`'s parameter list equals serve's
# `BODY_CONTROLS | BODY_REFUSALS`, so a new one has to be forwarded from or refused on the HTTP body
# -- and this is internal plumbing with no wire meaning. It travels the way `_SKIP_DEFAULTS` does.
# `predict` clears it on read, so a hook that calls back into `predict` cannot inherit a scan that
# was not meant for it.
_SCAN: "contextvars.ContextVar[Optional[_ScanLong]]" = contextvars.ContextVar(
    "laya_router_scan", default=None)


# Checkpoint options a Router will not accept through `agent_kwargs`: the ones it sets for itself
# on every `Agent(...)` it builds, plus the hook family, which has its own home in `Router(hooks=)`
# and would otherwise fire from two registries at once.
_ROUTER_OWNED_AGENT_ARGS = frozenset({
    "model_id_or_path", "device", "token", "subfolder", "revision",
    "hooks", "on_predict_start", "on_predict_end", "hooks_raise", "hooks_concurrent",
    "hooks_timeout",
})


def check_agent_kwargs(agent_kwargs: Dict[str, Any]) -> None:
    """Reject `agent_kwargs` names a Router cannot honour, before any checkpoint is loaded.

    The accepted names are read out of `Agent.__init__`'s signature rather than written down here:
    the whole point of `agent_kwargs` is that this file stops keeping its own list of checkpoint
    options, so a hard-coded copy of them would go stale in exactly the way this argument removes.
    The import is only reached when a caller passes the argument, which is also the moment torch is
    about to be loaded anyway.
    """
    from .agent import Agent

    accepted = set(inspect.signature(Agent.__init__).parameters) - {"self"}
    reserved = sorted(set(agent_kwargs) & _ROUTER_OWNED_AGENT_ARGS)
    if reserved:
        raise ValueError(
            "Router sets %s itself; pass them to Router(...) instead of in agent_kwargs"
            % (", ".join(repr(n) for n in reserved),))
    unknown = sorted(set(agent_kwargs) - accepted)
    if unknown:
        raise ValueError(
            "Agent accepts none of %s; it accepts %s"
            % (", ".join(repr(n) for n in unknown), sorted(accepted - _ROUTER_OWNED_AGENT_ARGS)))


def _digests_from_env(models: Dict[str, Any], resolve=normalise_name) -> Dict[str, Optional[Dict[str, str]]]:
    """Turn `LAYA_SHA256_DIGESTS` into per-checkpoint digest maps when it names models.

    The variable has two shapes, and the value types say which. A flat
    `{artifact: digest}` map is `laya.revisions.verify_digests`'s own reading -- the same
    files checked on every checkpoint the process loads -- and is returned as `{}` here so
    that path stays untouched. A nested `{model: {artifact: digest}}` map pins each
    checkpoint with its own files, which is what a server holding several resident needs:
    the bundled repository ships a separate `model.safetensors` per checkpoint, so one flat
    map can only ever match one of them and refuses the rest at startup.

    A checkpoint the nested map does not name is returned as `{}`, meaning "not covered by this
    variable, and do not let `verify_digests` read this nested map as an artifact map either" -- it
    would fail with `cannot verify 'english': no such file` on a checkpoint the variable never
    named. It needs no distinguishing from a `{}` somebody wrote: both name no files, and
    `_merge_expected_digests` merges them identically.
    Keys are normalised exactly as `Router(sha256_digests=...)` normalises them, so `en`
    names `english` and a name core does not know raises here rather than quietly leaving
    that checkpoint unverified. Unset, empty or unparseable input names nothing:
    `laya.revisions` reports a malformed value in its own words.
    """
    raw = os.environ.get("LAYA_SHA256_DIGESTS", "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    if not isinstance(data, dict) or not data:
        return {}
    values = list(data.values())
    if all(isinstance(v, str) for v in values):
        return {}                                     # flat: laya.revisions already applies it
    if not all(isinstance(v, dict) for v in values):
        raise ValueError("LAYA_SHA256_DIGESTS must be either {artifact: digest} for every "
                         "checkpoint or {model: {artifact: digest}} per checkpoint; %s mixes "
                         "the two or holds a value that is neither" % sorted(data))
    per_model = {resolve(k): dict(v) for k, v in data.items()}
    for name in models:
        per_model.setdefault(resolve(name), {})
    return per_model


def _revision_pin(value: Optional[str]) -> Optional[str]:
    """The revision `value` asks for, or None when it asks for nothing.

    Unset and blank are the same answer, because both are what a configuration line that did not
    get filled in leaves behind, and neither is a commit anything can be pinned to.
    """
    return value if value is not None and str(value).strip() else None


def _digest_entry(
    digests: Dict[str, Optional[Dict[str, str]]],
    key: str,
) -> Optional[Dict[str, str]]:
    """One checkpoint's own digest entry, as `Router.sha256_digests` holds it right now.

    None when the checkpoint has no entry at all, which is what leaves `verify_digests` its own
    environment fallback; `{}` for an entry that names no files, whether that is the placeholder a
    nested `LAYA_SHA256_DIGESTS` left or a `None` a caller wrote.
