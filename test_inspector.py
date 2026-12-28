import unittest
from inspector import inspect


class InspectorTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(inspect({}), {})

    def test_missing(self):
        self.assertEqual(len(inspect({'agent.py': ''}, True)['.']['issues']), 3)

    def test_ready(self):
        files = dict.fromkeys(['a/agent.py', 'a/tests/test_a.py', 'a/README.md'])
        self.assertEqual(inspect(files)['a']['issues'], [])

    def test_cycle(self):
        files = {'a/agent.py': '', 'b/agent.py': '',
                 'a/agent.json': '{"depends_on":["b"]}',
                 'b/agent.json': '{"depends_on":["a"]}'}
        for row in inspect(files).values():
            self.assertIn('dependency cycle', row['issues'])

    def test_invalid(self):
        for data in ['[]', '{', '{"depends_on":"a"}', '{"depends_on":["../a"]}', None]:
            row = inspect({'agent.py': '', 'agent.json': data})['.']
            self.assertIn('invalid agent.json', row['issues'])

    def test_unknown(self):
        row = inspect({'agent.py': '', 'agent.json': '{"depends_on":["b"]}'})['.']
        self.assertIn('unknown dependency: b', row['issues'])
