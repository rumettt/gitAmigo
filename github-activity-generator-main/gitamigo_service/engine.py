"""Interface independent generation orchestration."""

import os
import logging
import subprocess
from datetime import datetime, timedelta
from random import randint

from .errors import GenerationError
from .filesystem import has_commits, remove_dir, validate_target_path
from .git import check_git, check_identity, format_git_error, run
from .locking import acquire_lock, release_lock
from .models import GenerationProgress, GenerationResult
from .validation import validate_config

_LOGGER = logging.getLogger(__name__)


def _notify(callback, event):
    if callback is None:
        return
    try:
        callback(event)
    except Exception as exc:
        # Log only the exception type, never its message or traceback: observer
        # exceptions can contain credentials or other caller supplied data.
        try:
            _LOGGER.warning(
                "Generation progress observer failed (%s); continuing.",
                type(exc).__name__,
            )
        except Exception:
            # A broken logging handler must not turn an observer issue into a
            # generation failure either.
            pass


def _contribute(date, repo_dir):
    message = date.strftime("Contribution: %Y-%m-%d %H:%M")
    with open(os.path.join(repo_dir, "README.md"), "a") as readme:
        readme.write(message + "\n\n")
    run(["git", "add", "."], cwd=repo_dir)
    date_str = date.strftime("%Y-%m-%d %H:%M:%S")
    run(["git", "commit", "-m", message, "--date", date_str], cwd=repo_dir,
        extra_env={"GIT_COMMITTER_DATE": date_str})


def generate(config, progress_callback=None):
    """Generate a repository under the explicitly supplied output directory."""
    validate_config(config)
    started_at = datetime.now()
    check_git()
    repository = config.remote_url
    if repository:
        url_path = repository.rstrip("/")
        if ":" in url_path.split("/")[0]:
            url_path = url_path.split(":", 1)[1]
        segment = url_path.split("/")[-1]
        directory = segment[:-4] if segment.endswith(".git") else segment
        if not directory:
            directory = "repository-" + started_at.strftime("%Y-%m-%d-%H-%M-%S")
    else:
        directory = "repository-" + started_at.strftime("%Y-%m-%d-%H-%M-%S")
    abs_dir = os.path.abspath(os.path.join(config.output_directory, directory))
    check_identity(directory, config.user_name, config.user_email)
    validate_target_path(abs_dir)
    try:
        acquire_lock(abs_dir)
    except RuntimeError as exc:
        raise GenerationError(str(exc), cause=exc)

    created_by_us = False
    commit_count = 0
    try:
        os.mkdir(abs_dir)
        created_by_us = True
        run(["git", "init", "-b", "main"], cwd=abs_dir)
        if config.user_name is not None:
            run(["git", "config", "user.name", config.user_name], cwd=abs_dir)
        if config.user_email is not None:
            run(["git", "config", "user.email", config.user_email], cwd=abs_dir)

        current_date = started_at
        start_date = current_date.replace(hour=20, minute=0) - timedelta(days=config.days_before)
        total_days = config.days_before + config.days_after
        for n in range(total_days):
            day = start_date + timedelta(days=n)
            _notify(progress_callback, GenerationProgress("generating", n, total_days, day))
            if config.no_weekends and day.weekday() >= 5:
                continue
            day_selected = randint(0, 99) < config.frequency
            if not day_selected:
                continue
            max_commits = max(1, min(20, config.max_commits))
            for m in range(randint(1, max_commits)):
                commit_time = day + timedelta(minutes=m)
                try:
                    _contribute(commit_time, abs_dir)
                    commit_count += 1
                except subprocess.CalledProcessError as exc:
                    if commit_count == 0:
                        try:
                            remove_dir(abs_dir)
                            created_by_us = False
                        except OSError:
                            pass
                    raise GenerationError(
                        "Commit failed for {}. {}".format(commit_time.isoformat(), format_git_error(exc)),
                        repository_path=(abs_dir if commit_count or os.path.exists(abs_dir) else None), cause=exc)

        pushed = False
        if repository is not None:
            try:
                run(["git", "remote", "add", "origin", repository], cwd=abs_dir)
                run(["git", "branch", "-M", "main"], cwd=abs_dir)
                run(["git", "push", "-u", "origin", "main"], cwd=abs_dir)
                pushed = True
            except subprocess.CalledProcessError as exc:
                raise GenerationError("Remote operation failed. {}".format(format_git_error(exc)),
                                      repository_path=abs_dir, cause=exc)
        _notify(progress_callback, GenerationProgress("completed", total_days, total_days))
        return GenerationResult(abs_dir, commit_count, started_at, datetime.now(), pushed)
    except GenerationError:
        raise
    except (SystemExit, Exception) as exc:
        if created_by_us and not has_commits(abs_dir):
            try:
                remove_dir(abs_dir)
            except OSError:
                pass
        raise GenerationError("Generation failed: {}".format(exc),
                              repository_path=abs_dir if created_by_us and os.path.exists(abs_dir) else None,
                              cause=exc)
    finally:
        release_lock(abs_dir)
