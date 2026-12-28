"""Compare a Git revision with the index, without checking out or executing code."""
import argparse
from collections import defaultdict, deque
from pathlib import PurePosixPath as Path
import json
import subprocess
import sys

from inspector import inspect


def snapshot(repo, ref=None):
    def git(*args):
        return subprocess.check_output(['git', '-C', repo, *args], stderr=subprocess.DEVNULL)

    if ref is None:
        records = git('ls-files', '--stage', '-z')
    else:
        tree = git('rev-parse', '--verify', '--end-of-options', ref + '^{tree}').strip().decode()
        records = git('ls-tree', '-rz', tree)
    files, identities = {}, {}
    for record in records.split(b'\0'):
        if not record:
            continue
        meta, raw = record.split(b'\t', 1)
        mode, second, third = meta.split()
        if ref is None and third != b'0':
            raise ValueError
        oid = (second if ref is None else third).decode()
        name = raw.decode()
        identities[name] = (mode, oid)
        if mode.startswith(b'100'):
            files[name] = None
    for name in files:
        path = Path(name)
        if path.name == 'agent.json' and str(path.with_name('agent.py')) in files:
            oid = identities[name][1]
            if int(git('cat-file', '-s', oid)) <= 65536:
                files[name] = git('cat-file', 'blob', oid)
    return files, identities


def compare(before, after, strict=False):
    old, new = [inspect(s[0], strict) for s in (before, after)]
    left, right = before[1], after[1]
    changed = {p for p in left.keys() | right.keys() if left.get(p) != right.get(p)}
    owners, reverse = set(), defaultdict(set)
    for rows in (old, new):
        for name, row in rows.items():
            for dep in row['dependencies']:
                reverse[dep].add(name)
    shared = 0
    for name in changed:
        found = False
        for rows in (old, new):
            for parent in Path(name).parents:
                if str(parent) in rows:
                    owners.add(str(parent))
                    found = True
                    break
        if not found:
            shared += 1
    seen = set(owners)
    queue = deque(owners)
    while queue:
        for caller in reverse[queue.popleft()]:
            if caller not in seen:
                seen.add(caller)
                queue.append(caller)
    introduced = {}
    for name, row in new.items():
        added = set(row['issues']) - set(old.get(name, {}).get('issues', []))
        if added:
            introduced[name] = sorted(added)
    return dict(changed_files=len(changed), unassigned_files=shared,
                direct=sorted(owners & new.keys()), removed=sorted(old.keys() - new.keys()),
                downstream=sorted((seen - owners) & new.keys()),
                retest=sorted(new if shared else seen & new.keys()),
                new_issues=introduced, remaining_agents=len(new))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', nargs='?', default='.')
    parser.add_argument('--base', default='HEAD', help='existing commit or tag (default HEAD)')
    parser.add_argument('--require-config', action='store_true')
    parser.add_argument('--summary', action='store_true', help='counts only, omit all names')
    args = parser.parse_args()
    try:
        root = subprocess.check_output(['git', '-C', args.repo, 'rev-parse', '--show-toplevel'],
                                       stderr=subprocess.DEVNULL).decode().rstrip('\n')
        report = compare(snapshot(root, args.base), snapshot(root), args.require_config)
    except (OSError, ValueError, subprocess.CalledProcessError):
        print('Check repository, base revision, UTF-8 paths and merge conflicts.', file=sys.stderr)
        return 2
    output = report.copy()
    if args.summary:
        output = {k: len(v) if isinstance(v, (list, dict)) else v for k, v in report.items()}
    print(json.dumps(output, indent=2))
    if not report['remaining_agents']:
        return 2
    return int(bool(report['new_issues']))


if __name__ == '__main__':
    sys.exit(main())
