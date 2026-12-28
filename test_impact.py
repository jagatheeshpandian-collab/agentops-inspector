import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from impact import compare


def sample(edges, extra=None):
    files = {}
    for agent, deps in edges.items():
        files[agent + '/agent.py'] = 'pass'
        files[agent + '/agent.json'] = json.dumps({'depends_on': deps})
    files.update(extra or {})
    return files, files


class ImpactTests(unittest.TestCase):
    def test_chain(self):
        edges = {'a': ['b'], 'b': ['c'], 'c': [], 'd': []}
        r = compare(sample(edges), sample(edges, {'c/lib.py': 'edit'}))
        self.assertEqual(r['downstream'], ['a', 'b'])
        self.assertEqual(r['retest'], ['a', 'b', 'c'])
        self.assertFalse(r['new_issues'])

    def test_removed_dependency(self):
        r = compare(sample({'a': ['b'], 'b': []}), sample({'a': ['b']}))
        self.assertEqual(r['removed'], ['b'])
        self.assertEqual(r['new_issues'], {'a': ['unknown dependency: b']})
        self.assertEqual(r['retest'], ['a'])

    def test_shared(self):
        edges = {'a': [], 'b': []}
        r = compare(sample(edges), sample(edges, {'common.py': ''}))
        self.assertEqual(r['retest'], ['a', 'b'])
        self.assertEqual(r['unassigned_files'], 1)

    def test_cycle(self):
        r = compare(sample({'a': [], 'b': ['a']}), sample({'a': ['b'], 'b': ['a']}))
        self.assertEqual(len(r['new_issues']), 2)

    def test_nested(self):
        edges = {'a': [], 'a/b': []}
        self.assertEqual(compare(sample(edges), sample(edges, {'a/b/x': ''}))['direct'], ['a/b'])

    def test_real_index(self):
        with tempfile.TemporaryDirectory() as folder:
            def git(*args):
                subprocess.run(['git', '-C', folder, *args], check=True)

            def run(*args):
                return subprocess.run([sys.executable, str(Path(__file__).with_name('impact.py')),
                                       folder, *args], capture_output=True, text=True)
            git('init', '-q')
            agent = Path(folder, 'sample-agent')
            agent.mkdir()
            (agent / 'agent.py').write_text('raise RuntimeError()')
            docs = agent / 'README.md'
            docs.write_text('example')
            git('add', 'sample-agent')
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                'commit', '-qm', 'fixture')
            docs.unlink()
            self.assertEqual(run().returncode, 0)
            git('add', '-u')
            result = run('--summary')
            self.assertEqual(result.returncode, 1)
            self.assertNotIn('sample-agent', result.stdout)
            self.assertEqual(json.loads(result.stdout)['new_issues'], 1)
            self.assertEqual(run('--base', 'missing-ref').returncode, 2)
