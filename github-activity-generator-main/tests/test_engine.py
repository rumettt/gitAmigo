import os
import shutil
import subprocess
import tempfile
import threading
import unittest
from datetime import datetime
from subprocess import CalledProcessError
from unittest.mock import patch

from gitamigo_service import GenerationConfig, GenerationProgress, generate
from gitamigo_service.errors import GenerationError, GenerationValidationError
from gitamigo_service import locking


class GenerationServiceTests(unittest.TestCase):
    def config(self, directory, **values):
        options = dict(output_directory=directory, days_before=2, days_after=0,
                       frequency=0, user_name="Test User", user_email="test@example.com")
        options.update(values)
        return GenerationConfig(**options)

    def test_requires_existing_explicit_output_directory(self):
        with self.assertRaises(GenerationValidationError):
            generate(GenerationConfig(output_directory=""))

    def test_missing_global_git_identity_is_a_validation_error(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory:
            with patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.git.subprocess.run",
                          return_value=SimpleNamespace(returncode=1, stdout=b"", stderr=b"")):
                with self.assertRaises(GenerationValidationError) as caught:
                    generate(self.config(directory, user_email=None))
            self.assertIn("user.email", str(caught.exception))
            self.assertEqual(os.listdir(directory), [])

    def test_explicit_identity_skips_global_identity_lookup(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.git.subprocess.run",
                          side_effect=AssertionError("global identity lookup was unexpected")), \
                    patch("gitamigo_service.engine.run"):
                result = generate(self.config(directory, days_before=0))
            self.assertTrue(os.path.isdir(result.repository_path))

    def test_returns_structured_result_and_progress(self):
        with tempfile.TemporaryDirectory() as directory:
            events = []
            with patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.engine.check_identity"), \
                    patch("gitamigo_service.engine.run"):
                result = generate(self.config(directory), events.append)
            self.assertEqual(os.path.dirname(result.repository_path), directory)
            self.assertTrue(os.path.basename(result.repository_path).startswith("repository-"))
            self.assertEqual(result.commits_created, 0)
            self.assertIsNotNone(result.started_at)
            self.assertIsNotNone(result.completed_at)
            self.assertEqual([event.stage for event in events], ["generating", "generating", "completed"])
            self.assertTrue(all(isinstance(event, GenerationProgress) for event in events))

    def test_progress_callback_failure_does_not_interrupt_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.engine.check_identity"), \
                    patch("gitamigo_service.engine.run"):
                with self.assertLogs("gitamigo_service.engine", level="WARNING") as logs:
                    result = generate(
                        self.config(directory),
                        lambda event: (_ for _ in ()).throw(RuntimeError("secret-token")),
                    )
            self.assertEqual(result.commits_created, 0)
            self.assertTrue(any("RuntimeError" in line for line in logs.output))
            self.assertNotIn("secret-token", " ".join(logs.output))

    def test_logging_failure_does_not_interrupt_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.engine.check_identity"), \
                    patch("gitamigo_service.engine.run"), \
                    patch("gitamigo_service.engine._LOGGER.warning",
                          side_effect=RuntimeError("logging unavailable")):
                result = generate(
                    self.config(directory),
                    lambda event: (_ for _ in ()).throw(RuntimeError("observer unavailable")),
                )
            self.assertEqual(result.commits_created, 0)

    def test_existing_target_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            os.mkdir(os.path.join(directory, "repository-existing"))
            with patch("gitamigo_service.engine.check_git"):
                with self.assertRaises(GenerationValidationError):
                    generate(self.config(directory, remote_url="https://host/user/repository-existing"))

    def test_embedded_remote_credentials_are_rejected_without_echoing_them(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(GenerationValidationError) as caught:
                generate(self.config(directory, remote_url="https://user:supersecret@example.com/u/r.git"))
            self.assertNotIn("supersecret", str(caught.exception))
            self.assertEqual(os.listdir(directory), [])

    @unittest.skipUnless(shutil.which("git"), "Git is required for this integration test")
    def test_generates_repository_with_matching_author_and_committer_dates(self):
        with tempfile.TemporaryDirectory() as directory:
            result = generate(self.config(directory, days_before=1, frequency=100, max_commits=1))
            log = subprocess.run(
                ["git", "log", "-1", "--pretty=%aI|%cI"], cwd=result.repository_path,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            author_date, committer_date = log.stdout.decode().strip().split("|")
            self.assertEqual(author_date[:19], committer_date[:19])
            self.assertEqual(result.commits_created, 1)

    @unittest.skipUnless(shutil.which("git"), "Git is required for this integration test")
    def test_date_boundaries_and_weekend_filter_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            fixed_now = datetime(2025, 3, 5, 12, 0)  # Wednesday

            class FixedDateTime(object):
                @staticmethod
                def now():
                    return fixed_now

            with patch("gitamigo_service.engine.datetime", FixedDateTime):
                result = generate(self.config(
                    directory, days_before=5, days_after=2, frequency=100,
                    max_commits=1, no_weekends=True))
            dates = subprocess.run(
                ["git", "log", "--format=%ad", "--date=short"], cwd=result.repository_path,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout.decode().splitlines()
            self.assertEqual(result.commits_created, 5)
            self.assertEqual(len(dates), 5)
            self.assertEqual(set(dates), {"2025-02-28", "2025-03-03", "2025-03-04", "2025-03-05", "2025-03-06"})
            messages = subprocess.run(
                ["git", "log", "--format=%s"], cwd=result.repository_path,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout.decode().splitlines()
            self.assertTrue(all('"' not in message for message in messages))

    def test_frequency_gate_and_random_call_order(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            values = [50, 1, 51, 49, 1, 99]

            def deterministic_randint(low, high):
                calls.append((low, high))
                value = values[len(calls) - 1]
                if not low <= value <= high:
                    raise AssertionError("{} is outside [{}, {}]".format(value, low, high))
                return value

            with patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.engine.check_identity"), \
                    patch("gitamigo_service.engine.run"), \
                    patch("gitamigo_service.engine._contribute") as commit, \
                    patch("gitamigo_service.engine.randint", side_effect=deterministic_randint):
                result = generate(self.config(
                    directory, days_before=4, frequency=51, max_commits=1))
            self.assertEqual(result.commits_created, 2)
            self.assertEqual(commit.call_count, 2)
            self.assertEqual(calls, [(0, 99), (1, 1), (0, 99), (0, 99), (1, 1), (0, 99)])

    def test_frequency_probability_boundaries_and_independent_daily_draws(self):
        cases = (
            (0, 3, [0, 99, 50], 0, [(0, 99)] * 3),
            # Each day gets an independent draw: 79 and 40 pass; 80, 99, and 80 fail.
            (80, 5, [79, 1, 80, 99, 40, 1, 80], 2,
             [(0, 99), (1, 1), (0, 99), (0, 99), (0, 99), (1, 1), (0, 99)]),
            (100, 3, [0, 1, 50, 1, 99, 1], 3,
             [(0, 99), (1, 1)] * 3),
        )
        for frequency, eligible_days, values, expected_commits, expected_calls in cases:
            with self.subTest(frequency=frequency):
                with tempfile.TemporaryDirectory() as directory:
                    calls = []

                    def deterministic_randint(low, high):
                        calls.append((low, high))
                        value = values[len(calls) - 1]
                        self.assertTrue(low <= value <= high)
                        return value

                    with patch("gitamigo_service.engine.check_git"), \
                            patch("gitamigo_service.engine.check_identity"), \
                            patch("gitamigo_service.engine.run"), \
                            patch("gitamigo_service.engine._contribute") as commit, \
                            patch("gitamigo_service.engine.randint", side_effect=deterministic_randint):
                        result = generate(self.config(
                            directory, days_before=eligible_days,
                            frequency=frequency, max_commits=1))

                    self.assertEqual(result.commits_created, expected_commits)
                    self.assertEqual(commit.call_count, expected_commits)
                    self.assertEqual(calls, expected_calls)

    def test_remote_push_command_sequence_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.engine.check_identity"), \
                    patch("gitamigo_service.engine.run") as run:
                result = generate(self.config(
                    directory, remote_url="https://host/user/repo.git"))
            commands = [call.args[0] for call in run.call_args_list]
            self.assertIn(["git", "remote", "add", "origin", "https://host/user/repo.git"], commands)
            self.assertIn(["git", "branch", "-M", "main"], commands)
            self.assertIn(["git", "push", "-u", "origin", "main"], commands)
            self.assertTrue(result.remote_pushed)

    def test_push_failure_preserves_repository_path(self):
        with tempfile.TemporaryDirectory() as directory:
            def fail_push(commands, cwd, extra_env=None):
                if "push" in commands:
                    raise CalledProcessError(1, commands, stderr=b"rejected")
            with patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.engine.check_identity"), \
                    patch("gitamigo_service.engine.run", side_effect=fail_push):
                with self.assertRaises(GenerationError) as caught:
                    generate(self.config(directory, remote_url="https://host/user/repo.git"))
            self.assertEqual(caught.exception.repository_path, os.path.join(directory, "repo"))
            self.assertTrue(os.path.isdir(caught.exception.repository_path))

    def test_first_commit_failure_cleans_new_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.engine.check_identity"), \
                    patch("gitamigo_service.engine.run"), \
                    patch("gitamigo_service.engine._contribute",
                          side_effect=CalledProcessError(1, ["git", "commit"])):
                with self.assertRaises(GenerationError):
                    generate(self.config(directory, days_before=1, frequency=100, max_commits=1))
            self.assertEqual(os.listdir(directory), [])

    def test_git_init_failure_cleans_new_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            def fail_init(commands, cwd, extra_env=None):
                if "init" in commands:
                    raise CalledProcessError(1, commands, stderr=b"init failed")
            with patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.engine.check_identity"), \
                    patch("gitamigo_service.engine.run", side_effect=fail_init):
                with self.assertRaises(GenerationError):
                    generate(self.config(directory, days_before=0))
            self.assertEqual(os.listdir(directory), [])

    def test_cleanup_failure_reports_retained_path(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.engine.check_identity"), \
                    patch("gitamigo_service.engine.run"), \
                    patch("gitamigo_service.engine.remove_dir", side_effect=OSError("busy")), \
                    patch("gitamigo_service.engine._contribute",
                          side_effect=CalledProcessError(1, ["git", "commit"])):
                with self.assertRaises(GenerationError) as caught:
                    generate(self.config(directory, days_before=1, frequency=100, max_commits=1))
            self.assertIsNotNone(caught.exception.repository_path)
            self.assertTrue(os.path.isdir(caught.exception.repository_path))

    def test_partial_repository_is_preserved_after_later_commit_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            from gitamigo_service import engine
            original_contribute = engine._contribute
            completed = [0]

            def fail_third_commit(date, repo_dir):
                if completed[0] == 2:
                    raise CalledProcessError(1, ["git", "commit"], stderr=b"failure")
                original_contribute(date, repo_dir)
                completed[0] += 1

            with patch("gitamigo_service.engine._contribute", side_effect=fail_third_commit):
                with self.assertRaises(GenerationError) as caught:
                    generate(self.config(directory, days_before=3, frequency=100, max_commits=1))
            self.assertEqual(completed[0], 2)
            self.assertTrue(os.path.isdir(caught.exception.repository_path))
            count = subprocess.run(
                ["git", "rev-list", "--count", "HEAD"], cwd=caught.exception.repository_path,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            self.assertEqual(count.stdout.decode().strip(), "2")

    def test_real_push_failure_preserves_generated_repository(self):
        from gitamigo_service import engine
        original_run = engine.run

        def fail_push(commands, cwd, extra_env=None):
            if "push" in commands:
                raise CalledProcessError(1, commands, stderr=b"remote rejected")
            return original_run(commands, cwd, extra_env)

        with tempfile.TemporaryDirectory() as directory:
            with patch("gitamigo_service.engine.run", side_effect=fail_push):
                with self.assertRaises(GenerationError) as caught:
                    generate(self.config(
                        directory, days_before=1, frequency=100, max_commits=1,
                        remote_url="https://example.com/user/repo.git"))
            self.assertTrue(os.path.isdir(caught.exception.repository_path))
            count = subprocess.run(
                ["git", "rev-list", "--count", "HEAD"], cwd=caught.exception.repository_path,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            self.assertEqual(count.stdout.decode().strip(), "1")

    def test_concurrent_service_calls_are_serialized_by_repository_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            from gitamigo_service import engine
            fixed_now = datetime(2025, 3, 4, 12, 0)

            class FixedDateTime(object):
                @staticmethod
                def now():
                    return fixed_now

            first_locked = threading.Event()
            release_first = threading.Event()
            original_acquire = locking.acquire_lock
            first_thread = [None]

            def coordinated_acquire(path):
                original_acquire(path)
                if threading.current_thread() is first_thread[0]:
                    first_locked.set()
                    if not release_first.wait(10):
                        raise RuntimeError("test synchronization timed out")

            with patch("gitamigo_service.engine.datetime", FixedDateTime), \
                    patch("gitamigo_service.engine.check_git"), \
                    patch("gitamigo_service.engine.check_identity"), \
                    patch("gitamigo_service.engine.run"), \
                    patch("gitamigo_service.engine.acquire_lock", side_effect=coordinated_acquire):
                first_result = []
                first_error = []

                def first_generation():
                    try:
                        first_result.append(generate(self.config(directory, days_before=0)))
                    except Exception as exc:
                        first_error.append(exc)

                worker = threading.Thread(target=first_generation)
                first_thread[0] = worker
                worker.start()
                self.assertTrue(first_locked.wait(5), "first generation did not acquire lock")
                with self.assertRaises(GenerationError) as caught:
                    generate(self.config(directory, days_before=0))
                self.assertIn("already working on", str(caught.exception))
                release_first.set()
                worker.join(10)
                self.assertFalse(worker.is_alive(), "first generation did not finish")
                self.assertEqual(first_error, [])
                self.assertEqual(len(first_result), 1)


if __name__ == "__main__":
    unittest.main()
