"""Regression tests for the core checks; all project fixtures live in tempfile."""

import contextlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>\n'
MEASUREMENTS = {
    "q1": {
        "mass": {"value": 12, "unit": "kg"},
        "elapsed": {"value": 12, "unit": "s"},
        "coverage": {"value": 87.26, "unit": "%"},
    }
}
PAPER_TEMPLATE = (
    "# 摘要\n采用线性模型。结果为质量 {{result:q1.mass:2}}，"
    "耗时 {{result:q1.elapsed:2}}，覆盖率 {{result:q1.coverage:1}}。\n\n"
    "# 正文\n质量 {{result:q1.mass:2}}。耗时 {{result:q1.elapsed:2}}。"
    "覆盖率 {{result:q1.coverage:1}}。\n"
    "![质量](figures/fig_mass.svg)\n"
)
RENDERED_PAPER = (
    "# 摘要\n采用线性模型。结果为质量 12.00 kg，耗时 12.00 s，覆盖率 87.3%。\n\n"
    "# 正文\n质量 12.00 kg。耗时 12.00 s。覆盖率 87.3%。\n"
    "![质量](figures/fig_mass.svg)\n"
)


class _CliCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="shumo-core-")
        self.addCleanup(directory.cleanup)
        self.project = Path(directory.name).resolve()

    def text_file(self, name, text):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def json_file(self, name, data):
        return self.text_file(name, json.dumps(data, ensure_ascii=False))

    def run_script(self, name, *args):
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / name), *map(str, args)],
            cwd=self.project, capture_output=True, text=True, encoding="utf-8", timeout=30,
        )

    def assert_cli_status(self, result, expected):
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, expected, output)
        return output


class SanityCheckTests(_CliCase):
    def setUp(self):
        super().setUp()
        self.results = self.json_file("out/results.json", {
            "q1": {"mae": 12, "weights_train": [0.25, 0.75], "labels": ["a", "a", "b"]},
        })
        self.rules = self.project / "out/sanity_rules.json"

    def run_rules(self, rules):
        self.json_file("out/sanity_rules.json", rules)
        return self.run_script("sanity_check.py", self.results, "--rules", self.rules)

    def test_accepts_ranges_weight_sum_and_distinct_values(self):
        result = self.run_rules({
            "ranges": [
                {"key": "q1.mae", "min": 0, "max": 15},
                {"key": "q1.weights_*", "min": 0, "max": 1, "sum": 1},
            ],
            "distinct": [{"key": "q1.labels", "min_unique": 2}],
        })
        output = self.assert_cli_status(result, 0)
        for check in ("q1.mae", "q1.weights_train.sum", "q1.labels"):
            self.assertIn(check, output)

    def test_missing_and_empty_rules_do_not_pass(self):
        result = self.run_script("sanity_check.py", self.results)
        self.assertIn("未执行任何检查", self.assert_cli_status(result, 1))
        result = self.run_script("sanity_check.py", self.results, "--rules", self.rules)
        self.assertIn(self.rules.name, self.assert_cli_status(result, 1))
        result = self.run_rules({"ranges": [], "distinct": []})
        self.assertIn("未执行任何检查", self.assert_cli_status(result, 1))

    def test_unmatched_rule_fails_even_if_another_rule_matches(self):
        result = self.run_rules({"ranges": [
            {"key": "q1.mae", "min": 0},
            {"key": "q1.not_run_*", "min": 0},
        ]})
        self.assertIn("q1.not_run_*: 无匹配键", self.assert_cli_status(result, 1))

    def test_rejects_nonfinite_scalars_and_array_members(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            for key, content in (("mae", value), ("weights_train", [0.5, value])):
                with self.subTest(key=key, value=value):
                    # Python's JSON parser accepts these nonstandard literals; rules must not.
                    self.json_file("out/results.json", {"q1": {key: content}})
                    result = self.run_rules({"ranges": [{"key": f"q1.{key}", "min": 0}]})
                    self.assertIn("有限数值", self.assert_cli_status(result, 1))

    def test_weights_with_valid_members_but_wrong_sum_fail(self):
        self.json_file("out/results.json", {"q1": {"weights_train": [0.35, 0.35]}})
        result = self.run_rules({"ranges": [
            {"key": "q1.weights_train", "min": 0, "max": 1, "sum": 1},
        ]})
        self.assertIn("q1.weights_train.sum: 加和", self.assert_cli_status(result, 1))


class _PaperCase(_CliCase):
    def setUp(self):
        super().setUp()
        self.results = self.json_file("out/results.json", MEASUREMENTS)
        self.template = self.text_file("report/main.template.md", PAPER_TEMPLATE)
        self.paper = self.project / "report/main.md"

    def run_evidence(self, *args):
        return self.run_script(
            "check_results.py", self.paper, "--json", self.results, "--template", self.template, *args,
        )


class EvidenceTemplateTests(_PaperCase):
    def test_renders_and_checks_keyed_claims(self):
        self.assert_cli_status(self.run_evidence("--render"), 0)
        self.assertEqual(self.paper.read_text(encoding="utf-8"), RENDERED_PAPER)
        self.assertEqual(self.template.read_text(encoding="utf-8"), PAPER_TEMPLATE)
        self.assertIn("与模板一致", self.assert_cli_status(self.run_evidence(), 0))

    def test_same_value_from_another_metric_with_different_unit_fails(self):
        self.assert_cli_status(self.run_evidence("--render"), 0)
        changed = RENDERED_PAPER.replace("质量 12.00 kg", "质量 12.00 s", 1)
        self.text_file("report/main.md", changed)
        output = self.assert_cli_status(self.run_evidence(), 1)
        self.assertIn("不一致", output)
        self.assertEqual(self.paper.read_text(encoding="utf-8"), changed)

    def test_missing_key_and_malformed_placeholder_do_not_render(self):
        for marker, diagnostic in (
            ("{{result:q1.missing:2}}", "结果键不存在: q1.missing"),
            ("{{result:q1.mass:13}}", "未解析的占位符"),
        ):
            with self.subTest(marker=marker):
                self.text_file("report/main.template.md", "{{result:q1.mass:2}}；" + marker + "\n")
                self.assertIn(diagnostic, self.assert_cli_status(self.run_evidence("--render"), 1))
                self.assertFalse(self.paper.exists())


class LegacyResultsTests(_CliCase):
    def test_compact_units_unicode_minus_and_scientific_notation(self):
        paper = self.text_file("report/main.md", "拟合−1.60；测得1.2e3kg；覆盖3.2%。\n")
        results = self.json_file("out/results.json", {"slope": -1.6, "mass": 1200, "coverage": 0.032})
        result = self.run_script("check_results.py", paper, "--json", results)
        self.assertIn("论文数字（去重）: 3 个", self.assert_cli_status(result, 0))
        self.text_file("report/main.md", "测得123毫秒。\n")
        self.assertIn("123.0", self.assert_cli_status(self.run_script("check_results.py", paper, "--json", results), 1))

    def test_missing_results_does_not_return_success(self):
        paper = self.text_file("report/main.md", "误差为 7 kg。\n")
        self.assertIn("缺少结果文件", self.assert_cli_status(self.run_script("check_results.py", paper), 1))


class ProjectInitTests(_CliCase):
    def test_generated_exporter_locates_own_project_from_another_cwd(self):
        status = self.run_script("init_project.py", "fixture", "--dir", self.project, "--template", "cumcm")
        self.assert_cli_status(status, 0)
        project = self.project / "fixture"
        self.assertNotIn("已通过", (project / "report/main.tex").read_text(encoding="utf-8"))
        self.assertIn("out/sanity_rules.json", (project / "README.md").read_text(encoding="utf-8"))
        self.assertFalse((project / "out/sanity_rules.json").exists())
        run = subprocess.run([sys.executable, "-B", "-X", "utf8", str(project / "src/export_results.py")],
                             cwd=self.project, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assert_cli_status(run, 0)
        self.assertEqual(json.loads((project / "out/results.json").read_text(encoding="utf-8")), {})
        self.assertFalse((self.project / "out/results.json").exists())


class FigCheckTests(_CliCase):
    def run_figcheck(self, paper):
        return self.run_script("figcheck.py", self.project / "report", "--paper", paper)

    def test_missing_reference_fails_even_when_there_are_no_images(self):
        paper = self.text_file("report/main.md", "![质量](figures/fig_mass.svg)\n")
        output = self.assert_cli_status(self.run_figcheck(paper), 1)
        self.assertIn("无对应本地图文件", output)
        self.assertIn("figures/fig_mass.svg", output)

    def test_same_basename_in_another_directory_does_not_resolve_reference(self):
        paper = self.text_file("report/main.md", "![质量](figures/fig_mass.svg)\n")
        self.text_file("report/backup/fig_mass.svg", SVG)
        output = self.assert_cli_status(self.run_figcheck(paper), 1)
        self.assertIn("figures/fig_mass.svg", output)

    def test_correct_path_relative_to_paper_accepts_spaces(self):
        paper = self.text_file("report/chapter/main.md", "![质量](<../../assets/fig mass.svg>)\n")
        # This asset is outside the scanned report directory and must be found through the link.
        self.text_file("assets/fig mass.svg", SVG)
        self.assertIn("ok fig mass.svg", self.assert_cli_status(self.run_figcheck(paper), 0))

    def test_latex_default_extension_in_paper_directory_and_comments(self):
        paper = self.text_file("report/main.tex", "% \\includegraphics{not_needed}\n\\includegraphics[width=4cm]{figures/fig_mass}\n")
        self.text_file("report/figures/fig_mass.svg", SVG)
        self.assertIn("ok fig_mass.svg", self.assert_cli_status(self.run_figcheck(paper), 0))

    def test_plain_text_file_does_not_count_as_an_image(self):
        paper = self.text_file("report/main.md", "![质量](figures/mass.txt)\n")
        self.text_file("report/figures/mass.txt", "This is not an image.\n")
        self.assertIn("无对应本地图文件", self.assert_cli_status(self.run_figcheck(paper), 1))


class PrizeGateTests(_PaperCase):
    def setUp(self):
        super().setUp()
        self.text_file("report/main.md", RENDERED_PAPER)
        self.text_file("report/figures/fig_mass.svg", SVG)
        self.default_rules = self.project / "out/sanity_rules.json"

    def write_rules(self, maximum, name="out/sanity_rules.json"):
        return self.json_file(name, {"ranges": [{"key": "q1.mass.value", "min": 0, "max": maximum}]})

    def run_gate(self, *args):
        script = SCRIPTS / "prize_gate.py"
        gate = runpy.run_path(str(script))
        real_run = subprocess.run
        commands = {}

        def child_run(command, **kwargs):
            name = Path(command[1]).name
            commands[name] = command[2:]
            # Only the validators under test are invoked; no environment or editorial checks.
            if name in {"check_env.py", "verify_refs.py", "dedup_scan.py", "crosscheck.py"}:
                return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
            return real_run([command[0], "-B", *command[1:]], cwd=self.project, timeout=30, **kwargs)

        stdout = io.StringIO()
        stderr = io.StringIO()
        argv = [str(script), str(self.project), *map(str, args)]
        with mock.patch.object(subprocess, "run", side_effect=child_run), mock.patch.object(sys, "argv", argv):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                status = gate["main"]()
        return status, stdout.getvalue() + stderr.getvalue(), commands

    def assert_child_option(self, commands, child, option, path):
        argv = commands[child]
        self.assertIn(option, argv)
        self.assertEqual(Path(argv[argv.index(option) + 1]), path)

    def test_autodiscovers_default_rules_and_template(self):
        self.write_rules(20)
        status, output, commands = self.run_gate()
        self.assertEqual(status, 0, output)
        self.assert_child_option(commands, "check_results.py", "--template", self.template)
        self.assert_child_option(commands, "sanity_check.py", "--rules", self.default_rules)

    def test_does_not_fall_back_from_discovered_template_on_unit_mismatch(self):
        self.write_rules(20)
        self.text_file("report/main.md", RENDERED_PAPER.replace("质量 12.00 kg", "质量 12.00 s", 1))
        status, output, _ = self.run_gate()
        self.assertEqual(status, 1, output)
        self.assertIn("[FAIL] 数值对账（按键）", output)

    def test_rule_violation_blocks_gate(self):
        self.write_rules(10)
        status, output, _ = self.run_gate()
        self.assertEqual(status, 1, output)
        self.assertIn("[FAIL] 数值规则 sanity_check", output)

    def test_missing_rules_never_pass_the_gate(self):
        for args, label in (((), "SKIP"), (("--strict",), "FAIL")):
            with self.subTest(args=args):
                status, output, commands = self.run_gate(*args)
                self.assertEqual(status, 1, output)
                self.assertIn(f"[{label}] 数值规则", output)
                self.assertNotIn("sanity_check.py", commands)

    def test_explicit_rules_override_the_discovered_file(self):
        self.write_rules(10)
        explicit = self.write_rules(20, "config/custom rules.json")
        status, output, commands = self.run_gate("--rules", explicit)
        self.assertEqual(status, 0, output)
        self.assert_child_option(commands, "sanity_check.py", "--rules", explicit)


if __name__ == "__main__":
    unittest.main()
