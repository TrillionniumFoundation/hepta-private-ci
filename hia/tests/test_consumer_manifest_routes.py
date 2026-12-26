"""Real Cargo declarations select a shared native module's actual consumers."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from consumer_manifest import select_consumers


class ConsumerRouteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='hia-consumer-routes-')
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.stream = {'package': 'codex-stream', 'path': 'codex-rs/stream'}
        self.bridge = {'package': 'codex-bridge', 'path': 'codex-rs/bridge'}
        self.context = {'package': 'codex-context', 'path': 'codex-rs/context',
                        'link_site': 'codex-rs/bridge/build.rs', 'link_feature': 'alpha'}
        declarations = {
            'stream': '[package]\nname = "codex-stream"\n[features]\nhia-native = []\n',
            'bridge': '[package]\nname = "codex-bridge"\n[features]\n'
                      'hia-native = []\nalpha = ["hia-native"]\n',
            'context': '[package]\nname = "codex-context"\n[features]\n'
                       'hia-native = ["dep:codex-bridge", "codex-bridge/alpha"]\n'
                       '[dependencies]\ncodex-bridge = { workspace = true, optional = true }\n',
        }
        for name, text in declarations.items():
            root = self.repo / 'codex-rs' / name
            root.mkdir(parents=True)
            (root / 'Cargo.toml').write_text(text)
        (self.repo / 'codex-rs/Cargo.toml').write_text(
            '[workspace.dependencies]\ncodex-bridge = { path = "bridge" }\n')
        (self.repo / 'codex-rs/bridge/build.rs').write_text(
            'fn main() { if std::env::var_os("CARGO_FEATURE_ALPHA").is_some() '
            '{ hia::link_native("alpha"); } }\n')
        self.owners = {row['package']: {**row, 'modules': ['alpha']}
                       for row in (self.stream, self.bridge)}
        self.row = {'module': 'alpha',
                    'production_link_sites': ['codex-rs/stream/build.rs', 'codex-rs/bridge/build.rs'],
                    'consumer_packages': [self.stream, self.context]}

    def select(self, row=None):
        return select_consumers(self.repo, [self.row if row is None else row], self.owners)

    def test_shared_module_retains_direct_and_exact_bridged_consumers(self):
        self.assertEqual(self.select(), [
            {'package': 'codex-context', 'path': 'codex-rs/context', 'modules': ['alpha']},
            {'package': 'codex-stream', 'path': 'codex-rs/stream', 'modules': ['alpha']},
        ])

    def test_ambiguous_absent_or_undeclared_link_sites_are_refused(self):
        for site in (None, '', 'codex-rs/unknown/build.rs', '../bridge/build.rs', False, []):
            with self.subTest(site=site):
                row = copy.deepcopy(self.row)
                if site is None:
                    del row['consumer_packages'][1]['link_site']
                else:
                    row['consumer_packages'][1]['link_site'] = site
                with self.assertRaises(ValueError):
                    self.select(row)

    def test_explicit_route_preserves_feature_dependency_and_optional_checks(self):
        path = self.repo / 'codex-rs/context/Cargo.toml'
        original = path.read_text()
        for broken in (original.replace(', "codex-bridge/alpha"', ''),
                       original.replace('optional = true', 'optional = false')):
            with self.subTest(declaration=broken):
                path.write_text(broken)
                with self.assertRaises(ValueError):
                    self.select()
        path.write_text(original)
        (self.repo / 'codex-rs/Cargo.toml').write_text(
            '[workspace.dependencies]\ncodex-bridge = { path = "stream" }\n')
        with self.assertRaisesRegex(ValueError, 'dependency path'):
            self.select()

    def test_direct_consumers_cannot_select_another_owners_link_site(self):
        row = copy.deepcopy(self.row)
        row['consumer_packages'][0]['link_site'] = 'codex-rs/bridge/build.rs'
        with self.assertRaisesRegex(ValueError, 'own native link site'):
            self.select(row)

    def test_original_single_site_route_keeps_implicit_owner_selection(self):
        row = copy.deepcopy(self.row)
        row['production_link_sites'] = ['codex-rs/bridge/build.rs']
        row['consumer_packages'] = [row['consumer_packages'][1]]
        del row['consumer_packages'][0]['link_site']
        self.assertEqual(self.select(row), [
            {'package': 'codex-context', 'path': 'codex-rs/context', 'modules': ['alpha']},
        ])
        row = {'module': 'alpha', 'production_link_sites': ['codex-rs/stream/build.rs']}
        self.assertEqual(self.select(row), [
            {'package': 'codex-stream', 'path': 'codex-rs/stream', 'modules': ['alpha']},
        ])

    def test_explicit_selection_keeps_duplicate_consumer_rejection(self):
        row = copy.deepcopy(self.row)
        row['consumer_packages'].append(copy.deepcopy(self.context))
        with self.assertRaisesRegex(ValueError, 'duplicate consumer'):
            self.select(row)


if __name__ == '__main__':
    unittest.main()
