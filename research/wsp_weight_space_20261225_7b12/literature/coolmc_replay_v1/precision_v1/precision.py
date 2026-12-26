"""Resolve the frozen FrozenLake probability discrepancies; no network calls."""
import collections
from fractions import Fraction as F
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile

os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
if hasattr(os, "sched_getaffinity"):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
WORK = Path.cwd()
CPU_START, WALL_START = time.process_time(), time.monotonic()
COUNTS = collections.Counter()
RECORD = dict(schema="hepta-coolmc-frozenlake-precision-v1", completed=False,
              network_forwards=0, new_parameters=0, optimizer_steps=0, new_LLM_calls=0)
WHEELS = {
    (3, 13): ("stormpy-1.12.0-cp313-cp313-manylinux_2_34_x86_64.whl", "9b5a0f924a3efb6a9febbad21309fd0135118d02b223c5b851ea6a9407a2b9aa"),
    (3, 12): ("stormpy-1.12.0-cp312-cp312-manylinux_2_34_x86_64.whl", "33895e6c9657af7626138c19b03584623bc6d09c9a15871ff066a60261cc36e8"),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(name, value):
    (WORK / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def qrecord(x):
    x = F(x)
    return dict(numerator=str(x.numerator), denominator=str(x.denominator), display=float(x))


def install_storm():
    before = time.monotonic()
    filename, digest = WHEELS[sys.version_info[:2]]
    pins = [
        ("stormpy", "1.12.0", filename, digest),
        ("Deprecated", "1.2.18", "Deprecated-1.2.18-py2.py3-none-any.whl",
         "bd5011788200372a32418f888e326a09ff80d0214bd961147cfed01b5c018eec"),
        ("wrapt", "1.17.3", "wrapt-1.17.3-py3-none-any.whl",
         "7171ae35d2c33d326ac19dd8facb1e82e5fd04ef8c6c0e394d7af55a55051c22"),
    ]
    downloads, target = WORK / "dependency_download", WORK / "dependency_site"
    downloads.mkdir(exist_ok=False)
    target.mkdir(exist_ok=False)
    wheels, installed = [], []
    for package, version, filename, digest in pins:
        with urllib.request.urlopen(f"https://pypi.org/pypi/{package}/{version}/json", timeout=30) as r:
            meta = json.load(r)
        match = [x for x in meta["urls"] if x["filename"] == filename]
        assert len(match) == 1 and match[0]["digests"]["sha256"] == digest
        item = match[0]
        assert item["url"].startswith("https://files.pythonhosted.org/")
        assert 0 < item["size"] < 60 * (1 << 20)
        wheel = downloads / filename
        with urllib.request.urlopen(item["url"], timeout=45) as r, wheel.open("xb") as out:
            total = 0
            while data := r.read(1 << 20):
                total += len(data)
                assert total <= item["size"]
                out.write(data)
        assert wheel.stat().st_size == item["size"] and sha(wheel.read_bytes()) == digest
        wheels.append(str(wheel))
        installed.append({"package": package, "version": version, "wheel": filename,
                          "wheel_sha256": digest, "wheel_bytes": total})
    with (WORK / "dependency_install.log").open("w") as log:
        p = subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--no-index",
                            "--disable-pip-version-check", "--target", str(target), *wheels],
                           stdout=log, stderr=subprocess.STDOUT, timeout=150, check=False)
    assert p.returncode == 0
    sys.path.insert(0, str(target))
    # Use pip's existing requirement parser; do not resolve or upgrade anything.
    from pip._vendor.packaging.requirements import Requirement
    expected = {name.lower(): version for name, version, _, _ in pins}
    closure = []
    for package, version, _, _ in pins:
        distribution = importlib.metadata.distribution(package)
        assert distribution.version == version
        assert Path(distribution.locate_file("")).resolve() == target.resolve()
        for text in distribution.requires or []:
            requirement = Requirement(text)
            if requirement.marker is not None and not requirement.marker.evaluate({"extra": ""}):
                continue
            assert requirement.name.lower() in expected, (package, text)
            assert requirement.specifier.contains(expected[requirement.name.lower()], prereleases=True)
            closure.append({"package": package, "requires": text, "satisfied": True})
    RECORD["dependency"] = {"preinstalled": False, "packages": installed,
        "base_requirement_closure": closure, "wall_seconds": time.monotonic() - before,
        "installation_scope": "this task working directory only",
        "dependency_resolver_used": False, "wrapt_implementation": "official pure Python wheel"}



def fraction_solve(rows, target, stochastic):
    """Solve the least reachability solution after exact graph classification."""
    COUNTS['fraction_linear_solve_attempts'] += 1
    n = len(rows)
    predecessors = [[] for _ in rows]
    for i, row in enumerate(rows):
        assert all(p >= 0 for _, p in row)
        if stochastic:
            assert sum(p for _, p in row) == 1
        for j, p in row:
            if p:
                predecessors[j].append(i)
    reaches = set(target)
    queue = list(target)
    for j in queue:
        for i in predecessors[j]:
            if i not in reaches:
                reaches.add(i)
                queue.append(i)
    unknown = sorted(reaches - set(target))
    position = {s: i for i, s in enumerate(unknown)}
    equations = []
    for state in unknown:
        row = [F(int(state == s)) for s in unknown] + [F(0)]
        for child, p in rows[state]:
            if child in position:
                row[position[child]] -= p
            elif child in target:
                row[-1] += p
        equations.append(row)
    size = len(unknown)
    for k in range(size):
        pivot = next(i for i in range(k, size) if equations[i][k])
        equations[k], equations[pivot] = equations[pivot], equations[k]
        scale = equations[k][k]
        equations[k] = [x / scale for x in equations[k]]
        for i in range(size):
            if i == k or not equations[i][k]:
                continue
            scale = equations[i][k]
            equations[i] = [x - scale * y for x, y in zip(equations[i], equations[k])]
    value = [F(int(i in target)) for i in range(n)]
    for state, row in zip(unknown, equations):
        value[state] = row[-1]
    for i, row in enumerate(rows):
        if i not in target:
            assert value[i] == sum(p * value[j] for j, p in row)
    if stochastic:
        assert all(0 <= x <= 1 for x in value)
    COUNTS['fraction_linear_solve_completed'] += 1
    return value, dict(unknown_states=size, no_goal_path_states=n-len(reaches), exact_residual_zero=True)


def model_check(model, prop, environment, name):
    COUNTS[name + '_attempts'] += 1
    answer = stormpy.model_checking(model, prop, environment=environment)
    COUNTS[name + '_completed'] += 1
    return answer


def extract(model):
    values = [json.loads(str(model.state_valuations.get_json(i))) for i in range(model.nr_states)]
    assert all(set(v) == {"pos"} for v in values)
    choices = []
    for state in model.states:
        mapping = {}
        for a in range(model.get_nr_available_actions(state.id)):
            row = model.get_choice_index(state, a)
            names = list(model.choice_labeling.get_labels_of_choice(row))
            assert len(names) <= 1
            if names:
                mapping[names[0]] = row
        choices.append(mapping)
    return values, choices


def selected(model, choices, raw, labels):
    selected_rows, rows = [], []
    for i, action in enumerate(raw):
        mapping = choices[i]
        if mapping:
            label = labels[action] if labels[action] in mapping else sorted(mapping)[0]
            index = mapping[label]
            row = [(entry.column, entry.value()) for entry in model.transition_matrix.get_row(index)]
        else:
            index = model.transition_matrix.get_row_group_start(i)
            row = [(entry.column, entry.value()) for entry in model.transition_matrix.get_row(index)]
            assert len(row) == 1 and row[0][0] == i and row[0][1] == 1
        selected_rows.append(index)
        rows.append(row)
    return selected_rows, rows


def dtmc(model, rows, exact):
    COUNTS['exact_DTMC_build_attempts' if exact else 'float_DTMC_build_attempts'] += 1
    builder_type = stormpy.ExactSparseMatrixBuilder if exact else stormpy.SparseMatrixBuilder
    component_type = stormpy.SparseExactModelComponents if exact else stormpy.SparseModelComponents
    model_type = stormpy.storage.SparseExactDtmc if exact else stormpy.storage.SparseDtmc
    builder = builder_type(rows=len(rows), columns=len(rows), entries=0, force_dimensions=True,
                           has_custom_row_grouping=False)
    for i, row in enumerate(rows):
        for j, value in row:
            builder.add_next_value(i, j, value)
    components = component_type(transition_matrix=builder.build(), state_labeling=model.labeling,
                                rate_transitions=False)
    COUNTS["exact_DTMCS_built" if exact else "float_DTMCS_built"] += 1
    return model_type(components)


def main():
    global np, stormpy
    root = Path(sys.argv[1]).resolve()
    manifest = json.loads((root / "INPUT_MANIFEST.json").read_text())
    for f in manifest['files']:
        raw = (root / f['path']).read_bytes()
        assert len(raw) == f['bytes'] and sha(raw) == f['sha256']
    record = json.loads((root / "stage_inputs.json").read_text())
    stages = record['rows']
    assert len(stages) == 18 and len({x['raw_action_sha256'] for x in stages}) == 5
    RECORD.update(input_manifest_sha256=sha((root / 'INPUT_MANIFEST.json').read_bytes()),
                  parent_result_sha256=record['parent_result_sha256'],
                  parent_archive_sha256=record['parent_archive_sha256'], input_checked_before=True)
    dump('INTENT.json', RECORD)
    install_storm()
    import numpy as np
    import stormpy
    RECORD['environment'] = dict(python=sys.version, numpy=np.__version__, stormpy=importlib.metadata.version('stormpy'),
                                 CPU_affinity=sorted(os.sched_getaffinity(0)))
    program = stormpy.parse_prism_program(str(root / 'frozen_lake.prism'))
    program = stormpy.preprocess_symbolic_input(program, [], 'control=0.33,start_position=0')[0].as_prism_program()
    prop = stormpy.parse_properties_for_prism_program('Pmax=? [ F pos=15 ]', program)[0]
    options = stormpy.BuilderOptions([prop.raw_formula])
    options.set_build_state_valuations()
    options.set_build_choice_labels(True)
    COUNTS['float_MDP_build_attempts'] += 1
    float_model = stormpy.build_sparse_model_with_options(program, options)
    COUNTS['float_MDP_build_completed'] += 1
    COUNTS['exact_MDP_build_attempts'] += 1
    exact_model = stormpy.build_sparse_exact_model_with_options(program, options)
    COUNTS['exact_MDP_build_completed'] += 1
    fv, fc = extract(float_model)
    ev, ec = extract(exact_model)
    float_states = np.asarray([[int(v['pos'])] for v in fv], dtype=np.float32)
    state_hash = sha(float_states.tobytes())
    assert all(x['state_words_sha256'] == state_hash for x in stages)
    float_positions, exact_positions = [v['pos'] for v in fv], [v['pos'] for v in ev]
    assert set(float_positions) == set(exact_positions) == set(range(17))
    float_initial, exact_initial = float_model.initial_states[0], exact_model.initial_states[0]
    assert float_positions[float_initial] == exact_positions[exact_initial] == 0
    labels = sorted({c.action_name for m in program.modules for c in m.commands})
    exact_environment = stormpy.Environment()
    exact_environment.solver_environment.set_force_exact()
    elimination_environment = stormpy.Environment()
    elimination_environment.solver_environment.set_linear_equation_solver_type(stormpy.EquationSolverType.elimination)
    default_environment = stormpy.Environment()
    RECORD['default_solver_configuration'] = dict(
        native_method=str(default_environment.solver_environment.native_solver_environment.method),
        native_precision=str(default_environment.solver_environment.native_solver_environment.precision),
        minmax_method=str(default_environment.solver_environment.minmax_solver_environment.method),
        minmax_precision=str(default_environment.solver_environment.minmax_solver_environment.precision))
    float_optimum = model_check(float_model, prop, default_environment, 'default_float_MDP')
    exact_optimum = model_check(exact_model, prop, exact_environment, 'exact_MDP')
    opt = F(str(exact_optimum.at(exact_initial)))
    RECORD.update(float_positions=float_positions, exact_positions=exact_positions,
                  exact_optimum=qrecord(opt), default_float_optimum=float(float_optimum.at(float_initial)),
                  float_state_words_sha256=state_hash, unique_policy_results=[], stage_results=[])
    cache = {}
    for stage in stages:
        raw = stage['raw']
        assert sha(np.asarray(raw, dtype=np.int64).tobytes()) == stage['raw_action_sha256']
        fs, fr = selected(float_model, fc, raw, labels)
        assert fs == stage['selected_rows']
        key = stage['raw_action_sha256']
        if key not in cache:
            by_position = dict(zip(float_positions, raw))
            exact_raw = [by_position[p] for p in exact_positions]
            es, er = selected(exact_model, ec, exact_raw, labels)
            fdtmc, edtmc = dtmc(float_model, fr, False), dtmc(exact_model, er, True)
            fdefault = float(model_check(fdtmc, prop, default_environment, 'default_float_DTMC').at(float_initial))
            felimination = float(model_check(fdtmc, prop, elimination_environment, 'elimination_float_DTMC').at(float_initial))
            echeck = F(str(model_check(edtmc, prop, exact_environment, 'exact_DTMC').at(exact_initial)))
            er_fraction = [[(j, F(str(p))) for j, p in row] for row in er]
            fr_fraction = [[(j, F.from_float(float(p))) for j, p in row] for row in fr]
            independent, graph = fraction_solve(er_fraction, {exact_positions.index(15)}, True)
            stored_words, word_graph = fraction_solve(fr_fraction, {float_positions.index(15)}, False)
            assert independent[exact_initial] == echeck
            violations = []
            for i, mapping in enumerate(ec):
                if exact_positions[i] == 15:
                    continue
                for name, row in mapping.items():
                    q = sum(F(str(e.value())) * independent[e.column] for e in exact_model.transition_matrix.get_row(row))
                    if q > independent[i]:
                        violations.append(dict(pos=exact_positions[i], action=name, excess=qrecord(q-independent[i])))
            result = dict(raw_action_sha256=key, exact_probability=qrecord(echeck),
                exact_initial_optimality_gap=qrecord(opt-echeck), full_state_bellman_violations=violations,
                exact_probability_equals_independent_solution=True, exact_graph=graph,
                stored_float_words_linear_system_solution=qrecord(stored_words[float_initial]),
                stored_word_system_is_not_asserted_exact_stochastic=True, stored_word_graph=word_graph,
                default_float_probability=fdefault, elimination_float_probability=felimination,
                default_minus_exact=qrecord(F.from_float(fdefault)-echeck),
                default_minus_stored_word_solution=qrecord(F.from_float(fdefault)-stored_words[float_initial]),
                elimination_minus_stored_word_solution=qrecord(F.from_float(felimination)-stored_words[float_initial]),
                stored_word_solution_minus_PRISM_exact=qrecord(stored_words[float_initial]-echeck),
                exact_value_by_position=[dict(pos=exact_positions[i], value=qrecord(v)) for i, v in enumerate(independent)])
            cache[key] = result
            RECORD['unique_policy_results'].append(result)
        result = cache[key]
        echeck = F(int(result['exact_probability']['numerator']), int(result['exact_probability']['denominator']))
        saved = dict(label=stage['label'], raw_action_sha256=key, parent_default_probability=stage['q'],
            exact_probability=result['exact_probability'], original_parameter_words_sha256=stage['parameter_words_sha256'],
            default_replay_matches_parent_1e12=abs(result['default_float_probability']-stage['q']) <= 1e-12)
        if stage['author_export_result'] is not None:
            saved.update(author_export_probability=stage['author_export_result'],
                author_export_minus_exact=qrecord(F.from_float(stage['author_export_result'])-echeck))
        RECORD['stage_results'].append(saved)
        dump('PARTIAL_RESULT.json', RECORD)
    assert len(RECORD['unique_policy_results']) == 5
    for f in manifest['files']:
        assert sha((root / f['path']).read_bytes()) == f['sha256']
    RECORD.update(input_checked_after=True, completed=True,
        scope='same previously observed controller actions; exact PRISM and raw-binary64 linear-system audits; no new network forwards')


if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        RECORD.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    finally:
        RECORD.update(counts=dict(COUNTS), CPU_seconds=time.process_time()-CPU_START,
            wall_seconds=time.monotonic()-WALL_START,
            dependency_children_CPU_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime)
        dump('RESULT.json', RECORD)
        summary = {k:RECORD[k] for k in ['schema','completed','counts','CPU_seconds','wall_seconds','network_forwards','new_parameters','optimizer_steps','new_LLM_calls']}
        summary['result_sha256'] = sha((WORK/'RESULT.json').read_bytes())
        if 'error_type' in RECORD:
            summary['error_type'], summary['error'] = RECORD['error_type'], RECORD['error']
        if RECORD.get('completed'):
            summary.update(unique_policies=len(RECORD['unique_policy_results']), stages=len(RECORD['stage_results']), exact_optimum=RECORD['exact_optimum'])
        dump('SUMMARY.json', summary)
        with zipfile.ZipFile(WORK/'PRECISION_EVIDENCE.zip','w',zipfile.ZIP_DEFLATED) as archive:
            for name in ['INTENT.json','RESULT.json','SUMMARY.json','PARTIAL_RESULT.json','dependency_install.log']:
                if (WORK/name).exists():
                    archive.write(WORK/name,name)
        print(json.dumps(summary))
