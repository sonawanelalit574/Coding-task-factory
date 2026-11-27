from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any


ALLOWED_REPOSITORIES = {
    "https://github.com/pallets/click",
    "https://github.com/colinhacks/zod",
    "https://github.com/open-source-parsers/jsoncpp",
}
SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
TASK_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
REQUIRED_ASSETS = ("instruction", "dockerfile_template", "feature_tests", "reference_patch")
DOCKERFILE_TOKENS = {
    "{{REPOSITORY_URL}}",
    "{{BASELINE_COMMIT}}",
    "{{REPOSITORY_DIR}}",
}


class SpecError(ValueError):
    """A task manifest or one of its referenced assets is invalid."""


def _read_spec(spec_path: Path) -> tuple[dict[str, Any], Path]:
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SpecError(f"Cannot read task specification {spec_path}: {error}") from error

    if not isinstance(spec, dict):
        raise SpecError("The task specification must be a JSON object.")

    spec_root = spec_path.parent.resolve()
    required = {
        "task_id",
        "title",
        "repo_url",
        "repo_version",
        "baseline_commit",
        "difficulty",
        "category",
        "tags",
        "repository_dir",
        "regression_tests",
        "assets",
    }
    missing = sorted(required - spec.keys())

    if missing:
        raise SpecError(f"Missing required fields: {', '.join(missing)}")

    task_id = spec["task_id"]
    if not isinstance(task_id, str) or not TASK_ID_PATTERN.fullmatch(task_id):
        raise SpecError("task_id must be lowercase kebab-case.")

    if not isinstance(spec["repo_url"], str):
        raise SpecError("repo_url must be a URL from the approved list.")

    repo_url = spec["repo_url"].removesuffix(".git").rstrip("/")
    if repo_url not in ALLOWED_REPOSITORIES:
        raise SpecError(f"Repository is not in the approved list: {spec['repo_url']!r}")

    if not isinstance(spec["baseline_commit"], str) or not SHA_PATTERN.fullmatch(
        spec["baseline_commit"]
    ):
        raise SpecError("baseline_commit must be a full 40-character lowercase SHA.")

    for field in ("title", "repo_version", "difficulty", "category"):
        if not isinstance(spec[field], str) or not spec[field].strip():
            raise SpecError(f"{field} must be a non-empty string.")

    if not isinstance(spec["tags"], list) or not all(
        isinstance(tag, str) and tag.strip() for tag in spec["tags"]
    ):
        raise SpecError("tags must be a list of non-empty strings.")

    repository_dir = spec["repository_dir"]
    if not isinstance(repository_dir, str) or not re.fullmatch(
        r"/workspace/[a-zA-Z0-9._/-]+", repository_dir
    ) or ".." in Path(repository_dir).parts:
        raise SpecError("repository_dir must be an absolute path under /workspace.")

    assets = spec["assets"]
    if not isinstance(assets, dict) or set(REQUIRED_ASSETS) - assets.keys():
        raise SpecError(
            "assets must provide instruction, dockerfile_template, feature_tests, "
            "and reference_patch paths."
        )

    for key in REQUIRED_ASSETS:
        _asset_path(spec_root, assets[key])

    regression_tests = spec["regression_tests"]
    if not isinstance(regression_tests, list) or not regression_tests:
        raise SpecError("regression_tests must be a non-empty list of repository test paths.")

    for test_path in regression_tests:
        if (
            not isinstance(test_path, str)
            or test_path.startswith("/")
            or ".." in Path(test_path).parts
            or not test_path.startswith("tests/")
        ):
            raise SpecError(f"Invalid regression test path: {test_path!r}")

    return spec, spec_root


def _asset_path(spec_root: Path, relative_path: Any) -> Path:
    if not isinstance(relative_path, str) or not relative_path:
        raise SpecError("Asset paths must be non-empty relative paths.")

    path = (spec_root / relative_path).resolve()
    try:
        path.relative_to(spec_root)
    except ValueError as error:
        raise SpecError(f"Asset path escapes the specification directory: {relative_path}") from error

    if not path.is_file():
        raise SpecError(f"Required asset does not exist: {relative_path}")

    return path


def validate_spec(spec_path: Path) -> dict[str, Any]:
    spec, spec_root = _read_spec(spec_path)
    assets = spec["assets"]

    instruction = _asset_path(spec_root, assets["instruction"]).read_text(encoding="utf-8")
    dockerfile = _asset_path(spec_root, assets["dockerfile_template"]).read_text(
        encoding="utf-8"
    )
    feature_tests = _asset_path(spec_root, assets["feature_tests"]).read_text(
        encoding="utf-8"
    )
    patch = _asset_path(spec_root, assets["reference_patch"]).read_text(encoding="utf-8")

    if not instruction.strip():
        raise SpecError("The task instruction must not be empty.")
    if not feature_tests.strip():
        raise SpecError("Feature tests must not be empty.")
    if not patch.startswith("diff --git "):
        raise SpecError("reference_patch must be a git-format patch.")
    if not DOCKERFILE_TOKENS.issubset(set(re.findall(r"\{\{[A-Z_]+\}\}", dockerfile))):
        raise SpecError("Dockerfile template is missing required repository substitution tokens.")

    return spec


def _toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def _toml_array(values: list[str]) -> str:
    return "[" + ", ".join(_toml_string(value) for value in values) + "]"


def _render_task_toml(spec: dict[str, Any]) -> str:
    return f'''schema_version = "1.4"

[task]
name = "innodata-ai-hackathon/{spec["task_id"]}"
version = "1.0.0"
authors = []
keywords = {_toml_array(spec["tags"])}

[metadata]
author_name = "Innodata AI Hackathon"
difficulty = {_toml_string(spec["difficulty"])}
category = {_toml_string(spec["category"])}
tags = {_toml_array(spec["tags"])}

[verifier]
timeout_sec = 300.0

[agent]
timeout_sec = 1800.0

[environment]
build_timeout_sec = 1200.0
cpus = 2
memory_mb = 4096
storage_mb = 20480
gpus = 0
'''


def _render_test_script(spec: dict[str, Any]) -> str:
    repository_dir = spec["repository_dir"]
    tests = ["/tests/test_feature.py"] + [
        f"{repository_dir}/{path}" for path in spec["regression_tests"]
    ]
    command = " ".join(
        ["python", "-m", "pytest", "-q"] + [shlex_quote(path) for path in tests]
    )
    return f'''#!/bin/bash
set -u

mkdir -p /logs/verifier
if {command}; then
    printf '1\\n' > /logs/verifier/reward.txt
else
    printf '0\\n' > /logs/verifier/reward.txt
    exit 1
fi
'''


def shlex_quote(value: str) -> str:
    return "'" + value.replace("'", "'\\''") + "'"


def generate_task(spec_path: Path, output_root: Path) -> Path:
    spec = validate_spec(spec_path)
    spec_root = spec_path.parent.resolve()
    output_root = output_root.resolve()
    destination = output_root / spec["task_id"]

    if destination.exists():
        raise SpecError(f"Output already exists; refusing to overwrite: {destination}")

    output_root.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f".{spec['task_id']}-", dir=output_root))

    try:
        for directory in ("environment", "solution", "tests"):
            (stage / directory).mkdir()

        assets = spec["assets"]
        shutil.copyfile(_asset_path(spec_root, assets["instruction"]), stage / "instruction.md")
        shutil.copyfile(
            _asset_path(spec_root, assets["feature_tests"]),
            stage / "tests" / "test_feature.py",
        )
        shutil.copyfile(
            _asset_path(spec_root, assets["reference_patch"]),
            stage / "solution" / "reference.patch",
        )

        dockerfile_template = _asset_path(
            spec_root, assets["dockerfile_template"]
        ).read_text(encoding="utf-8")
        replacements = {
            "{{REPOSITORY_URL}}": spec["repo_url"].removesuffix(".git").rstrip("/"),
            "{{BASELINE_COMMIT}}": spec["baseline_commit"],
            "{{REPOSITORY_DIR}}": spec["repository_dir"],
        }
        for token, value in replacements.items():
            dockerfile_template = dockerfile_template.replace(token, value)
        if re.search(r"\{\{[A-Z_]+\}\}", dockerfile_template):
            raise SpecError("Dockerfile template contains an unknown substitution token.")
        (stage / "environment" / "Dockerfile").write_text(
            dockerfile_template, encoding="utf-8"
        )

        solve_script = f'''#!/bin/bash
set -euo pipefail
cd {shlex_quote(spec["repository_dir"])}
git apply --check /solution/reference.patch
git apply /solution/reference.patch
'''
        (stage / "solution" / "solve.sh").write_text(solve_script, encoding="utf-8")
        (stage / "tests" / "test.sh").write_text(
            _render_test_script(spec), encoding="utf-8"
        )
        (stage / "task.toml").write_text(_render_task_toml(spec), encoding="utf-8")
        (stage / "baseline.json").write_text(
            json.dumps(
                {
                    "repository": spec["repo_url"].removesuffix(".git").rstrip("/"),
                    "version": spec["repo_version"],
                    "commit": spec["baseline_commit"],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        with (stage / "task.toml").open("rb") as task_file:
            tomllib.load(task_file)

        os.replace(stage, destination)
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise

    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="task-factory",
        description="Validate a feature-task specification or generate its Harbor package.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate", help="validate a task specification")
    validate_parser.add_argument("spec", type=Path)

    generate_parser = subparsers.add_parser("generate", help="generate a Harbor task package")
    generate_parser.add_argument("spec", type=Path)
    generate_parser.add_argument("--output", type=Path, default=Path("generated_tasks"))

    args = parser.parse_args(argv)

    try:
        if args.command == "validate":
            spec = validate_spec(args.spec)
            print(f"Valid task specification: {spec['task_id']}")
        else:
            destination = generate_task(args.spec, args.output)
            print(f"Generated Harbor task: {destination}")
    except SpecError as error:
        print(f"task-factory: {error}", file=sys.stderr)
        return 2

    return 0
