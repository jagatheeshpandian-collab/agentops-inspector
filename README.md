# AgentOps Inspector

Catch missing tests, broken dependency references and cycles before merging a change to a Python agent repository. Runs locally with Git and Python 3.9+ and no third-party Python packages.

## What needs retesting?

Run these commands from your Inspector checkout, pointing at a separate Git repository with tracked Python agents. Stage the changes you want to review first.

```sh
python3 impact.py /path/to/repo
python3 impact.py /path/to/repo --base origin/main --summary
```

If editor depends on formatter and only formatter changes, both appear in the retest list. Remove formatter without updating editor and the check fails with an unknown dependency. Existing issues stay out of the way.

* The default comparison is HEAD versus the index. In CI, fetch the base revision and pass its SHA or the merge base to --base. Unstaged changes are ignored.
* Each file belongs to its nearest agent folder. Changes outside all agents recommend retesting everyone. Both the old and new dependency graphs count. Declare cross-folder dependencies explicitly. Dynamic imports and undeclared shared modules inside agent folders can be missed.
* Exit 0 means no new issue labels per agent, 1 means new findings, 2 means a read error or no remaining agents. Removing an unreferenced agent alone does not fail the check unless none remain. Use --require-config to require manifests.
* Use --summary for counts only. Its new_issues count is the number of affected agents. Full JSON includes names and dependency references. Review before sharing.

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
