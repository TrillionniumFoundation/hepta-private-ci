"""Exact, pure HOST insertion for two independently verified N1 history types.

This module does not load the verifier, acquire a device lock, or call a Phone.
The caller must bind the pinned verifier's consume function to
``_hepta_fixed_n1_history_consume`` in the original driver's globals.
"""
import ast
import copy
import hashlib
import inspect


FUNCTION = 'general_reconcile'
ORIGINAL_FUNCTION_AST_SHA256 = '157731decd2c4004056e0b76f4b625ffaa54ad5316d23c41880b42f771a648fd'
CONSUMER_GLOBAL = '_hepta_fixed_n1_history_consume'
BRANCH = '''if receipt.get('schema') in (
        'hepta.fixed-n1-never-effective-continuation.v1',
        'hepta.fixed-n1-never-effective-continuation.v2'):
    typed_history = _hepta_fixed_n1_history_consume(
        data, state, task, request_id, receipt, receipt_ref, active, identity,
        terminal, terminal_ref, resource, resource_ref,
        _general_post_file, _general_post_journal)
    need(type(typed_history) is dict
         and set(typed_history) == {'completed', 'identity', 'sources', 'verification'}
         and type(typed_history['completed']) is bool
         and type(typed_history['sources']) is list,
         'GeneralApp fixed N1 typed history result differs')
    control['sources'].extend(typed_history['sources'])
    control.setdefault('fixed_n1_recovery_history', []).append(typed_history['verification'])
    if not typed_history['completed']:
        continue
    completed_recoveries += 1
    need(completed_recoveries == 1, 'multiple GeneralApp retirement claims are ambiguous')
    identity = typed_history['identity']
    control.update(start_observed=True, active=active is not None, cleanup_known=active is None,
                   phase='recovered' if active is None else 'retirement_pending',
                   recovered_current_absence=active is None)
    continue
'''


def need(condition, message):
    if not condition:
        raise RuntimeError('FIXED_N1_HISTORY_OVERLAY_' + message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def ast_text(node):
    options = {'include_attributes': False}
    if 'show_empty' in inspect.signature(ast.dump).parameters:
        options['show_empty'] = True
    return ast.dump(node, **options)


def one_function(tree):
    matches = [node for node in tree.body
               if isinstance(node, ast.FunctionDef) and node.name == FUNCTION]
    need(len(matches) == 1, 'exactly one module function')
    return matches[0]


def recovery_anchor(function):
    expected = ast.parse('if receipt is None:\n    continue\n').body[0]
    found = []
    for node in ast.walk(function):
        if (isinstance(node, ast.For) and isinstance(node.target, ast.Name)
                and node.target.id == 'request_id' and isinstance(node.iter, ast.Name)
                and node.iter.id == 'recoveries'):
            for index, child in enumerate(node.body):
                if ast_text(child) == ast_text(expected):
                    found.append((node, index, child))
    need(len(found) == 1, 'exact receipt-absent anchor in original recovery loop')
    return found[0]


def apply(source):
    """Return the source with one inserted If, plus a structural audit.

    Both an extracted original function and its complete driver are accepted.
    The expected original function AST is exact; all other AST nodes and all
    original source characters remain untouched.
    """
    need(type(source) is str, 'source text required')
    original = ast.parse(source)
    function = one_function(original)
    before = ast_text(function)
    need(digest(before.encode()) == ORIGINAL_FUNCTION_AST_SHA256,
         'original function differs or overlay is already present')
    need(all(not isinstance(node, ast.Name) or node.id != CONSUMER_GLOBAL
             for node in ast.walk(original)), 'consumer global already used')
    _, _, anchor = recovery_anchor(function)
    lines = source.splitlines(keepends=True)
    need(anchor.col_offset == 8, 'original recovery-loop indentation')
    insert = ''.join(' ' * 8 + line if line.strip() else line
                     for line in BRANCH.splitlines(keepends=True))
    offset = sum(len(line) for line in lines[:anchor.end_lineno])
    result = source[:offset] + insert + source[offset:]
    candidate = ast.parse(result)
    revised = one_function(candidate)
    loop, index, _ = recovery_anchor(revised)
    actual_branch = loop.body[index + 1]
    need(ast_text(actual_branch) == ast_text(ast.parse(BRANCH).body[0]),
         'inserted branch differs')
    restored = copy.deepcopy(candidate)
    restored_loop, restored_index, _ = recovery_anchor(one_function(restored))
    del restored_loop.body[restored_index + 1]
    need(ast_text(restored) == ast_text(original), 'an original AST node changed')
    compile(result, '<fixed-n1-history-driver-overlay>', 'exec')
    return result, {
        'schema': 'hepta.fixed-n1-history-exact-function-overlay.v1',
        'passed': True,
        'function': FUNCTION,
        'original_function_ast_sha256': digest(before.encode()),
        'candidate_function_ast_sha256': digest(ast_text(revised).encode()),
        'inserted_branch_ast_sha256': digest(ast_text(actual_branch).encode()),
        'original_source_sha256': digest(source.encode()),
        'candidate_source_sha256': digest(result.encode()),
        'original_function_inventory_unchanged': True,
        'all_original_ast_nodes_preserved': True,
        'original_source_characters_preserved': True,
        'new_control_fields': ['fixed_n1_recovery_history'],
        'goal_or_terminal_rewritten': False,
        'original_legacy_client_branch_preserved': True,
        'verifier_loaded': False,
        'phone_operations': 0,
    }
