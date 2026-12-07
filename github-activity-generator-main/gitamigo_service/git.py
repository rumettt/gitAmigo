"""Git subprocess and identity helpers."""

import os
import subprocess

from .errors import GenerationError, GenerationValidationError


def run(commands, cwd, extra_env=None):
    env = None
    if extra_env:
        env = os.environ.copy()
        env.update(extra_env)
    return subprocess.run(commands, cwd=cwd, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, env=env, check=True)


def format_git_error(exc):
    parts = ["Git command failed (exit {}): {}".format(exc.returncode, " ".join(str(c) for c in exc.cmd))]
    if exc.stderr:
        value = exc.stderr.decode(errors="replace").strip()
        if value:
            parts.append("stderr: {}".format(value))
    if exc.output:
        value = exc.output.decode(errors="replace").strip()
        if value:
            parts.append("stdout: {}".format(value))
    return "\n".join(parts)


def check_git():
    try:
        subprocess.run(["git", "--version"], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise GenerationError("Git is unavailable or failed: {}".format(exc), cause=exc)


def check_identity(repo_dir, user_name, user_email):
    for key, value in (("user.name", user_name), ("user.email", user_email)):
        if value is not None:
            continue
        result = subprocess.run(["git", "config", "--global", "--get", key],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode != 0 or not result.stdout.decode(errors="replace").strip():
            raise GenerationValidationError("Git {} is not configured globally and was not supplied.".format(key))
