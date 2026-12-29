"""Build a disposable support workflow. Run beside inspector.py and impact.py."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PYTHON = sys.executable
# Each entry supplies declared dependencies, implementation and two test cases.
AGENTS = {
    'policy': ([], '''def run(hours):
    return hours >= 48
''', (True, True)),
    'reply': (['policy'], '''from policy.agent import run as late

def run(hours):
    return "Offer replacement" if late(hours) else "Send tracking update"
''', ('Offer replacement', 'Offer replacement')),
    'priority': (['policy'], '''from policy.agent import run as late

def run(hours):
    return "urgent" if late(hours) else "normal"
''', ('urgent', 'urgent')),
    'desk': (['priority', 'reply'], '''from priority.agent import run as priority
from reply.agent import run as reply

def run(hours):
    return priority(hours) + ": " + reply(hours)
''', ('urgent: Offer replacement', 'urgent: Offer replacement')),
    'metrics': ([], '''def run(hours):
    return hours // 24
''', (2, 3)),
}
UPDATED = {'policy': False, 'reply': 'Send tracking update', 'priority': 'normal',
           'desk': 'normal: Send tracking update', 'metrics': 2}


def write_tests(root, name, expected):
    source = f'''from {name}.agent import run
import unittest


class DeliveryTest(unittest.TestCase):
    def test_at_60_hours(self):
        self.assertEqual(run(60), {expected[0]!r})

    def test_at_72_hours(self):
        self.assertEqual(run(72), {expected[1]!r})
'''
    (root / name / 'test_delivery.py').write_text(source, encoding='utf-8')


def run_lab(root):
    def git(*args):
        subprocess.run(['git', *args], cwd=root, check=True)

    def report(tool, *args, expected=0):
        result = subprocess.run([PYTHON, str(HERE / tool), str(root), *args],
                                capture_output=True, text=True, cwd=root)
        if result.returncode != expected:
            raise RuntimeError(result.stderr or result.stdout)
        return json.loads(result.stdout)

    def test(names, expect_failure=False):
        modules = [n + '.test_delivery' for n in names]
        r = subprocess.run([PYTHON, '-B', '-m', 'unittest', *modules],
                           cwd=root, capture_output=True, text=True)
        if expect_failure:
            if r.returncode != 1 or 'failures=4' not in r.stderr or 'errors=' in r.stderr:
                raise RuntimeError(r.stderr)
            print('Expected regression: four 60-hour assertions failed.')
        elif r.returncode:
            raise RuntimeError(r.stderr)
        else:
            print(f'{2 * len(names)} tests passed.')

    git('init', '-q')
    for name, (deps, code, cases) in AGENTS.items():
        folder = root / name
        folder.mkdir()
        for file, content in {'agent.py': code, 'README.md': '# ' + name + '\n',
                              '__init__.py': '', 'agent.json': json.dumps({'depends_on': deps})}.items():
            (folder / file).write_text(content, encoding='utf-8')
        write_tests(root, name, cases)
    git('add', *AGENTS)
    git('-c', 'user.name=Example', '-c', 'user.email=example@example.invalid',
        '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Synthetic delivery baseline')
    print('1. Baseline')
    test(AGENTS)
    report('inspector.py', '--require-config')
    policy = root / 'policy' / 'agent.py'
    policy.write_text(AGENTS['policy'][1].replace('>= 48', '>= 72'), encoding='utf-8')
    print('2. Unstaged change, retest:', report('impact.py')['retest'])
    git('add', 'policy/agent.py')
    delta = report('impact.py')
    print('3. Staged change:', json.dumps(delta, indent=2))
    affected = delta['retest']
    if affected != ['desk', 'policy', 'priority', 'reply']:
        raise RuntimeError('Unexpected retest selection')
    test(affected, expect_failure=True)
    print('4. Adopt the approved 72-hour policy in the test expectations.')
    for name in affected:
        write_tests(root, name, (UPDATED[name], AGENTS[name][2][1]))
    git('add', *affected)
    test(AGENTS)
    manifest = root / 'policy' / 'agent.json'
    original = manifest.read_bytes()
    manifest.write_text('{"depends_on":["desk"]}', encoding='utf-8')
    git('add', 'policy/agent.json')
    issues = report('impact.py', expected=1)['new_issues']
    print('5. Accidental reverse dependency:', json.dumps(issues, indent=2))
    if sorted(issues) != affected or any('dependency cycle' not in v for v in issues.values()):
        raise RuntimeError('Unexpected cycle report')
    manifest.write_bytes(original)
    git('add', 'policy/agent.json')
    report('impact.py')
    report('inspector.py', '--require-config')
    print('6. Reverse edge removed. Structural checks passed.')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='delivery-lab-') as folder:
        run_lab(Path(folder))
