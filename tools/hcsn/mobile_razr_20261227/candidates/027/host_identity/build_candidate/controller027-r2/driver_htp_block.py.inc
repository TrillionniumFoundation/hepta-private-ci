# Explicit successor route. None placeholders cannot authorize Phone or lock I/O.
CONTROLLER_PROTOCOL = 'hepta.ordinary-owned-ui.htp316-027.v1'
CONTROLLER_EVIDENCE_ROUTE = 'hepta.htp316.controller-evidence-route.v1'
HTP316_PROFILE = 'hepta-leased-stem-htp-fp32-f64-state316-notally'
HTP316_BUILD_BINDING = __BUILD_BINDING__
HTP316_BUILD_BINDING_SHA256 = __BUILD_BINDING_SHA256__
HTP316_PRODUCT_BINDING = __PRODUCT_BINDING__
HTP316_SUPPORT_PIN = __SUPPORT_PIN__
HTP316_ROUTE_PIN = {'bytes': 3458, 'sha256': '35210ef16cec67f2de5f46d44b83d76729223740d3673da3403686229e41e73b'}
HTP316_PAYLOAD_PINS = {'leased-stem-java-f64.bin': {'bytes': 151768, 'sha256': '101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6'}, 'phone-readout-edited.f32le': {'bytes': 7952, 'sha256': '936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929'}}
_htp316_support_module = None
_htp316_route_module = None
_htp316_contract_module = None
_htp316_note_module = None
_htp316_note_configured = False


def htp316_support_api():
    global _htp316_support_module
    if _htp316_support_module is None:
        path = Path(__file__).resolve().parent / 'htp316_controller_support.py'
        pin = HTP316_SUPPORT_PIN
        raw = regular(path, pin['bytes'])
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], '027 controller support source changed')
        value = types.ModuleType('hepta_027_htp_controller_support_pinned')
        value.__file__ = str(path)
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        need(value.PROTOCOL == CONTROLLER_PROTOCOL and value.ROUTE == CONTROLLER_EVIDENCE_ROUTE,
             '027 controller support domain differs')
        _htp316_support_module = value
    return _htp316_support_module


def htp316_require_build():
    value = htp316_support_api().binding(HTP316_BUILD_BINDING, HTP316_BUILD_BINDING_SHA256)
    need(HTP316_PRODUCT_BINDING == htp316_support_api().product(value, HTP316_BUILD_BINDING_SHA256),
         '027 driver and actual signed product binding differ')
    return value


def htp316_require_state(state):
    htp316_require_build()
    htp316_support_api().require_state(state, HTP316_BUILD_BINDING, HTP316_BUILD_BINDING_SHA256)


def htp316_contract_api():
    global _htp316_route_module, _htp316_contract_module, _htp316_note_module
    if _htp316_contract_module is None:
        root = Path(__file__).resolve().parent / 'htp316'
        path = root / 'htp316_route.py'
        pin = HTP316_ROUTE_PIN
        raw = regular(path, pin['bytes'])
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], '027 HTP route loader source changed')
        value = types.ModuleType('hepta_027_htp_route_pinned')
        value.__file__ = str(path)
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        need(value.ROUTE == CONTROLLER_EVIDENCE_ROUTE, '027 route domain differs')
        contract, workflow = value.load_modules(root)
        need(contract.PROFILE == HTP316_PROFILE and workflow.c is contract, '027 typed HTP dependency differs')
        _htp316_route_module, _htp316_contract_module, _htp316_note_module = value, contract, workflow
    return _htp316_contract_module


def htp316_selected(state):
    return (type(state) is dict and state.get('controller_protocol') == CONTROLLER_PROTOCOL
            and state.get('controller_evidence_route') == CONTROLLER_EVIDENCE_ROUTE
            and state.get('expected_profile') == HTP316_PROFILE
            and htp316_contract_api().selected(state))


def htp316_note_api():
    global _htp316_note_configured
    contract = htp316_contract_api()
    build = htp316_require_build()
    if not _htp316_note_configured:
        payload = Path(__file__).resolve().parent.parent / 'deps' / 'htp316'
        files = []
        for name in ('leased-stem-java-f64.bin', 'phone-readout-edited.f32le'):
            pin = HTP316_PAYLOAD_PINS[name]
            raw = regular(payload / name, pin['bytes'])
            need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], '027 fixed model payload changed')
            files.append(raw)
        model = contract.load_model(*files)
        # Phone.installed verifies this independently bound APK and UID before
        # evidence collection. A task receipt cannot choose these values.
        deployment = contract.Deployment(**build['deployment'])
        _htp316_note_module.configure(notally_workflow_api(), model, general_journal_identity, deployment)
        _htp316_note_configured = True
    need(_htp316_note_module.c is contract, '027 HTP workflow contract changed')
    return _htp316_note_module


def hcsn_profile_admitted(profile, compute, package, user, mode):
    return htp316_contract_api().admitted(profile, compute, package, user, mode)


def htp316_readiness_visible(node, state):
    return htp316_support_api().readiness(node, state, HTP316_BUILD_BINDING,
                                        HTP316_BUILD_BINDING_SHA256, htp316_selected)




