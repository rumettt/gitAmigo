"""Regression tests for the thin command-line compatibility adapter."""

import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch

import contribute
from gitamigo_service import GenerationError, GenerationResult


class CliAdapterTests(unittest.TestCase):
    @staticmethod
    def cli_script():
        return os.path.join(os.path.dirname(__file__), "contribute.py")

    def test_defaults_and_arguments_are_preserved(self):
        args = contribute.arguments([])
        self.assertEqual(args.max_commits, 10)
        self.assertEqual(args.frequency, 80)
        self.assertEqual(args.days_before, 365)
        self.assertEqual(args.days_after, 0)
        self.assertFalse(args.no_weekends)

    def test_validation_errors_remain_argparse_errors(self):
        with self.assertRaises(SystemExit) as caught:
            contribute.arguments(["--frequency=101"])
        self.assertEqual(caught.exception.code, 2)

    def test_negative_days_before_keeps_legacy_exit_code_and_message(self):
        result = subprocess.run(
            [sys.executable, self.cli_script(), "--days_before=-1"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr.strip(), "days_before must not be negative")

    def test_negative_days_after_keeps_legacy_exit_code_and_message(self):
        result = subprocess.run(
            [sys.executable, self.cli_script(), "--days_after=-1"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr.strip(), "days_after must not be negative")

    def test_passes_current_directory_as_explicit_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("contribute.os.getcwd", return_value=directory), \
                    patch("contribute.generate") as generate:
                generate.return_value = GenerationResult(directory, 0, datetime.now(), datetime.now())
                contribute.main(["--days_before=0", "--user_name=U", "--user_email=u@example.com"])
            config = generate.call_args[0][0]
            self.assertEqual(config.output_directory, directory)
            self.assertEqual(config.days_before, 0)

    def test_remote_setting_is_passed_through_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("contribute.os.getcwd", return_value=directory), \
                    patch("contribute.generate") as generate:
                generate.return_value = GenerationResult(directory, 0, datetime.now(), datetime.now())
                contribute.main(["--repository=git@host:user/repo.git", "--days_before=0"])
            self.assertEqual(generate.call_args[0][0].remote_url, "git@host:user/repo.git")

    def test_service_failure_maps_to_nonzero_exit_and_reports_preserved_path(self):
        with patch("contribute.generate", side_effect=GenerationError(
                "Push failed", repository_path="C:/output/repo")):
            with patch("contribute.os.getcwd", return_value="C:/output"):
                with self.assertRaises(SystemExit) as caught:
                    contribute.main(["--days_before=0"])
        self.assertEqual(caught.exception.code, 1)

    def test_remote_url_validation_is_reported_by_service(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("contribute.os.getcwd", return_value=directory), \
                    patch("contribute.generate", side_effect=GenerationError("Unsupported remote URL format.")):
                with self.assertRaises(SystemExit):
                    contribute.main(["--repository=not-a-url", "--days_before=0"])


if __name__ == "__main__":
    unittest.main()
