"""New scoped inert terminal-view reader; old live row ABI is never invoked."""
from rm_graph import SelectedEvidence
from rm_io import need, same, parse, pin
from inert_graph import GraphView
import gain_dense
import rm_contract as OLD

class RouteEvidence(SelectedEvidence):
    def value(self, e):
        self.archive.files.budget.work_check()
        raw = self.archive.member('evidence/entries/'+e['name'])
        same(pin(raw), {k:e[k] for k in ('bytes','sha256')}, 'Complete original selected entry')
        r = parse(raw)
        need(set(r) == {'schema','sequence','phase','label','run_identity','graph',
             'stencil_instances','dense_instances','cross_boundary_aliases_rejected','reused_candidate_entry'}
             and r['schema'] == OLD.REPRESENTATION and r['run_identity'] == self.run_identity
             and r['cross_boundary_aliases_rejected'] is True
             and r['reused_candidate_entry'] is None and r['stencil_instances'] == [],
             'No hidden stencil/candidate or cross-boundary alias in selected view')
        same({k:r[k] for k in ('sequence','phase','label')},
             {k:e[k] for k in ('sequence','phase','label')}, 'Original entry context')
        graph = dict(r['graph'])
        need(type(graph['parts']) is list and len(graph['parts']) <= 8
             and type(graph['node_count']) is int and graph['node_count'] <= 20000
             and sum(x['node_bytes'] for x in graph['parts']) <= 2 << 20,
             'This selected-view node envelope, without changing old format bounds')
        graph['parts'] = tuple(graph['parts'])
        view = GraphView(graph, self.part)
        try:
            report = view.validate()
            permitted = ({},)
            if e['label'] in ('gc.stop_current_output','gc.actual_child_output'):
                permitted = ({'qvi_batch.State':1}, {'natural400_readout.StateWords':1})
            need(report['passed'] is True and report['class_counts'] in permitted
                 and report['array_bytes'] + report['byte_value_bytes'] <= 1 << 20,
                 'Only inert physical state and complete bounded word pools')
            value = view.materialize(max_nodes=20000)
            value, dense = gain_dense.expand_inert(value, self.index['dense_tuples'], self.raw, r['dense_instances'])
        finally:
            view.close()
        cr = self.archive.member('evidence/comparisons/%06d.json' % e['sequence'])
        same(pin(cr), self.compare[e['sequence']], 'Original full pre-ACK comparison')
        c = parse(cr); same(c['entry'], e, 'Original comparison entry')
        need(c['passed'] is True and c['dense_tuple_original_words_compared_before_ACK'] is True
             and c['dense_tuple_instances'] == len(r['dense_instances']), 'Actual original word comparison')
        same(c['complete_original_comparison']['typed'], report, 'Independent exact typed validation')
        if e['sequence'] not in self.checked:
            summary = {'entry':e, 'typed':report, 'dense_expansion':dense,
                       'live_classes_restored':0, 'new_numeric_evaluations':0,
                       'scope':'immutable saved terminal view; not gc_forward.validate_row'}
            self.archive.files.json('checks/graph_%06d.json' % e['sequence'], summary)
            self.checked[e['sequence']] = summary
        return value
