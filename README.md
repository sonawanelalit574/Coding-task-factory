# Innodata AI Hackathon: Harbor task factory

This submission demonstrates a reusable, spec-driven strategy for producing realistic feature-development tasks as Harbor packages. It targets the required `pallets/click` repository and pins the starting source to Click 8.3.1 at commit `1d038f270701498433cb432f54db89f95f07a845`.

The generated task asks an agent to add scoped command aliases to `click.Group`. Its acceptance suite checks alias invocation, canonical command contexts and help, nested aliases, help/completion visibility, collisions, unknown aliases, and backwards-compatible positional constructor arguments. It also runs Click's existing command and formatting/help tests as regression checks. A git patch is included as the reference implementation.

## Reusable strategy

Each task is defined by a JSON manifest and four author-supplied assets:

- An actionable feature request that names the exact starting repository version.
- A Dockerfile template that describes the language/framework environment.
- Feature tests that fail on the baseline and pass after implementation.
- A reference patch used to prove the task is solvable.

`task_factory` validates repository allowlisting, full commit SHA syntax, safe asset paths, required behavior assets, regression test paths, and Dockerfile pin substitutions. It renders a Harbor 1.4 task configuration, baseline record, exact-commit Docker environment, oracle solution script, and numerical-reward verifier. It refuses to overwrite an existing generated task.

The same packaging strategy can target `colinhacks/zod` or `open-source-parsers/jsoncpp` by supplying repository-appropriate Dockerfile templates, tests, and reference patches in another manifest.

## Generate and validate

Requires Python 3.11 or later. Harbor v0.25.0 itself requires Python 3.12 or later.

```shell
python -m task_factory validate specs/click-group-command-aliases/task.json
python -m task_factory generate specs/click-group-command-aliases/task.json --output generated_tasks
```

The generated package follows Harbor's task layout:

```text
generated_tasks/click-group-command-aliases/
├── baseline.json
├── instruction.md
├── task.toml
├── environment/Dockerfile
├── solution/solve.sh
├── solution/reference.patch
└── tests/
    ├── test.sh
    └── test_feature.py
```

The container build checks out the pinned commit in detached mode and asserts the resulting `HEAD`; it installs the repository editable with pytest. `tests/test.sh` runs the feature suite and selected upstream regression files and writes `1` or `0` to Harbor's `/logs/verifier/reward.txt`.

## Verify locally

Run the generator tests from the project root:

```shell
python -m unittest discover -s tests -v
```

The reference implementation was validated by applying the included patch to a clean checkout of the pinned baseline, then running the feature tests and selected upstream regression tests. The Click source worktrees used for that validation are not required or included in this repository.

To run Harbor itself with the Oracle agent after generating the package, install Harbor v0.25.0 in a Python 3.12+ environment, then run:

```shell
harbor run -p generated_tasks/click-group-command-aliases -a oracle
```

## Validation evidence

- `python -m unittest discover -s tests -v`: 5 generator tests passed.
- The seven feature tests fail against the untouched baseline and pass with the reference implementation.
- Click's selected upstream command and formatting/help regression tests pass on the untouched baseline (96 passed).
- The feature tests plus those same regressions pass with the reference implementation (103 passed).
- The generated task contains the complete Harbor task layout, and its reference patch is byte-for-byte identical to the validated source patch.

The Harbor CLI and Docker are not available in this workspace, so a container build and `harbor run` could not be executed here. The package uses the Harbor v0.25.0 task schema and pins/verifies the source commit during its Docker build.
