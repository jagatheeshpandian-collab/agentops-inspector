# AgentOps Inspector

Catch missing tests, broken dependency references and cycles before merging a change to a Python agent repository. Runs locally with Git and Python 3.9+ and no third-party Python packages.

## Try it

Run `python3 demo.py` from this directory. It creates a temporary Git repository, prints a report and dependency graph, checks that removing a tracked README causes a failure, then cleans up.

```mermaid
flowchart LR
  editor --> formatter
```

## Inspect a project

```sh
python3 inspector.py /path/to/repo --benchmark
python3 inspector.py /path/to/repo --graph > agents.mmd
python3 inspector.py /path/to/repo --require-config
```

Point the command at the repository root. It reads the Git index, including staged changes. Unstaged edits, symlinks, submodule contents and untracked files are excluded. Each tracked agent.py defines one agent. Include a README.md, README.rst or README beside it, plus a test_*.py or *_test.py file beside it or in its tests/ folder. This checks filenames only. Central test suites may need a different layout.

An optional sibling agent.json contains a JSON object up to 64 KiB. For example, editor/agent.json can declare `{"depends_on":["formatter"]}`. Dependencies are folder paths relative to the repository root. Use `.` for a root agent. An empty object means no dependencies. Unknown fields are ignored. Use --require-config to make manifests mandatory.

JSON lists issues by directory. --graph emits Mermaid for known edges instead, with special label characters replaced by underscores. --benchmark writes scan time to stderr. No agent code runs. The tool does not measure model latency or evaluate agent behavior.

Exit 0 means checks passed, 1 means findings or a read error, and 2 means no agents or incorrect arguments. For CI, copy inspector.py into your project and run `python3 inspector.py .` after checkout. The included workflow runs the inspector's own tests and demo.

## Privacy and development

No network service or API key is required. Reports include directory and dependency names. Review before sharing or logging in public CI. Use trusted local Git installations and repositories.

Run `python3 -m unittest -v` and `python3 demo.py` before contributing. Use synthetic fixtures only.
