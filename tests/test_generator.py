import json
import shutil
import tempfile
import unittest
from pathlib import Path

from task_factory.generator import SpecError
from task_factory.generator import generate_task
from task_factory.generator import validate_spec


SPEC_DIRECTORY = (
    Path(__file__).resolve().parents[1]
    / "specs"
    / "click-group-command-aliases"
)


class GeneratorTests(unittest.TestCase):
    def test_click_spec_is_valid(self):
        spec = validate_spec(SPEC_DIRECTORY / "task.json")

        self.assertEqual(spec["repo_version"], "8.3.1")
        self.assertEqual(
            spec["baseline_commit"],
            "1d038f270701498433cb432f54db89f95f07a845",
        )

    def test_generation_emits_harbor_layout_and_pinned_baseline(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            package = generate_task(
                SPEC_DIRECTORY / "task.json", Path(temporary_directory)
            )

            expected_files = {
                "instruction.md",
                "task.toml",
                "baseline.json",
                "environment/Dockerfile",
                "solution/solve.sh",
                "solution/reference.patch",
                "tests/test.sh",
                "tests/test_feature.py",
            }
            generated_files = {
                str(path.relative_to(package)).replace("\\", "/")
                for path in package.rglob("*")
                if path.is_file()
            }

            self.assertEqual(generated_files, expected_files)
            dockerfile = (package / "environment" / "Dockerfile").read_text()
            self.assertIn("git checkout --detach 1d038f270701498433cb432f54db89f95f07a845", dockerfile)
            self.assertNotIn("{{", dockerfile)
            verifier = (package / "tests" / "test.sh").read_text()
            self.assertIn("/tests/test_feature.py", verifier)
            self.assertIn("/workspace/click/tests/test_commands.py", verifier)
            self.assertIn("/workspace/click/tests/test_formatting.py", verifier)

    def test_generator_rejects_unapproved_repository(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            source = json.loads((SPEC_DIRECTORY / "task.json").read_text())
            source["repo_url"] = "https://example.com/attacker/repo"
            spec_path = Path(temporary_directory) / "task.json"
            spec_path.write_text(json.dumps(source))

            with self.assertRaisesRegex(SpecError, "approved list"):
                validate_spec(spec_path)

    def test_generator_refuses_to_overwrite_an_existing_package(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_root = Path(temporary_directory)
            existing = output_root / "click-group-command-aliases"
            existing.mkdir()
            marker = existing / "keep.txt"
            marker.write_text("keep")

            with self.assertRaisesRegex(SpecError, "refusing to overwrite"):
                generate_task(SPEC_DIRECTORY / "task.json", output_root)

            self.assertEqual(marker.read_text(), "keep")

    def test_generator_rejects_asset_paths_outside_the_spec_directory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            source = json.loads((SPEC_DIRECTORY / "task.json").read_text())
            temporary_root = Path(temporary_directory)
            for asset_path in source["assets"].values():
                source_path = SPEC_DIRECTORY / asset_path
                (temporary_root / asset_path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source_path, temporary_root / asset_path)
            source["assets"]["instruction"] = "../../outside.md"
            spec_path = temporary_root / "task.json"
            spec_path.write_text(json.dumps(source))

            with self.assertRaisesRegex(SpecError, "escapes"):
                validate_spec(spec_path)


if __name__ == "__main__":
    unittest.main()
