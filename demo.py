"""Create an isolated two-agent Git index for a local smoke test."""
from pathlib import Path
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory() as root:
    subprocess.run(['git', 'init', '-q', root], check=True)
    for name in ['editor', 'formatter']:
        folder = Path(root, name)
        folder.mkdir()
        (folder / 'README.md').write_text('# ' + name)
        (folder / 'agent.py').write_text('def run(text): return text.strip()')
        (folder / 'test_agent.py').write_text('from agent import run\ndef test_run(): assert run(" x ") == "x"')
        (folder / 'agent.json').write_text('{"depends_on":["formatter"]}' if name == 'editor' else '{}')
    subprocess.run(['git', '-C', root, 'add', 'editor', 'formatter'], check=True)
    cmd = [sys.executable, str(Path(__file__).with_name('inspector.py')), root, '--require-config']
    subprocess.run(cmd + ['--benchmark'], check=True)
    subprocess.run(cmd + ['--graph'], check=True)
    subprocess.run(['git', '-C', root, 'rm', '--cached', 'editor/README.md'], check=True)
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 1 or b'missing README' not in result.stdout:
        sys.exit('Failed to detect a missing tracked README')
