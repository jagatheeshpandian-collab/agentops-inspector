"""Inspect tracked Python agent layouts without importing agent code."""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import PurePosixPath as Path


def inspect(files, require_config=False):
    paths = {Path(name) for name in files if name}
    tests = {p.parent for p in paths if p.match('test_*.py') or p.match('*_test.py')}
    agents = {}
    for entry in sorted(p for p in paths if p.name == 'agent.py'):
        base = entry.parent
        issues = []
        if not any(base / name in paths for name in ('README.md', 'README.rst', 'README')):
            issues.append('missing README')
        if base not in tests and base / 'tests' not in tests:
            issues.append('missing tests')
        manifest = base / 'agent.json'
        deps = []
        if manifest in paths:
            try:
                config = json.loads(files[str(manifest)])
                deps = config.get('depends_on', [])
                if not isinstance(deps, list) or not all(
                    isinstance(d, str) and re.fullmatch(r'[\w./-]+', d)
                    and str(Path(d)) == d and not Path(d).is_absolute()
                    and '..' not in Path(d).parts for d in deps
                ):
                    raise ValueError
                deps = sorted(set(deps))
            except (TypeError, ValueError, AttributeError, RecursionError):
                issues.append('invalid agent.json')
                deps = []
        elif require_config:
            issues.append('missing agent.json')
        agents[str(base)] = dict(issues=issues, dependencies=deps)
    for name, row in agents.items():
        pending = list(row['dependencies'])
        seen = set()
        for dep in pending:
            if dep not in agents:
                row['issues'].append('unknown dependency: ' + dep)
        while pending:
            dep = pending.pop()
            if dep == name:
                row['issues'].append('dependency cycle')
                break
            if dep in agents and dep not in seen:
                seen.add(dep)
                pending.extend(agents[dep]['dependencies'])
    return agents


def index(repo):
    def git(*args):
        return subprocess.check_output(['git', '-C', repo, *args], stderr=subprocess.DEVNULL)
    files = {}
    for record in git('ls-files', '--stage', '-z').split(b'\0'):
        if not record:
            continue
        metadata, name = record.split(b'\t', 1)
        mode, oid, stage = metadata.split()
        if stage != b'0':
            raise ValueError
        if mode.startswith(b'100'):
            files[name.decode()] = oid.decode()
    for path, oid in list(files.items()):
        p = Path(path)
        if p.name == 'agent.json' and str(p.with_name('agent.py')) in files:
            files[path] = git('cat-file', 'blob', oid) if int(git('cat-file', '-s', oid)) <= 65536 else None
    return files


def graph(rows):
    print('flowchart LR')
    ids = {name: f'n{i}' for i, name in enumerate(rows)}
    for name, row in rows.items():
        label = re.sub(r'[^a-zA-Z0-9_./ -]', '_', name)
        print(f'  {ids[name]}["{label}"]')
        for dep in row['dependencies']:
            if dep in ids:
                print(f'  {ids[name]} --> {ids[dep]}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', nargs='?', default='.')
    parser.add_argument('--require-config', action='store_true')
    parser.add_argument('--graph', action='store_true', help='emit Mermaid instead of JSON')
    parser.add_argument('--benchmark', action='store_true', help='time the local scan')
    args = parser.parse_args()
    start = time.perf_counter()
    try:
        rows = inspect(index(args.repo), args.require_config)
    except (OSError, ValueError, subprocess.CalledProcessError):
        sys.exit('Cannot read Git index. Check Git, repository path, UTF-8 names and merge conflicts.')
    if args.benchmark:
        print(f'{len(rows)} agents in {time.perf_counter()-start:.4f}s', file=sys.stderr)
    if args.graph:
        graph(rows)
    else:
        print(json.dumps(rows, indent=2))
    return 2 if not rows else int(any(row['issues'] for row in rows.values()))


if __name__ == '__main__':
    sys.exit(main())
