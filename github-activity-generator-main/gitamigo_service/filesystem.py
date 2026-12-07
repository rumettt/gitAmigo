"""Filesystem safety and cleanup helpers."""

import os
import shutil
import stat

from .errors import GenerationValidationError


def validate_target_path(directory):
    if not os.path.isabs(directory):
        raise GenerationValidationError("Target path must be absolute.")
    if os.path.exists(directory):
        raise GenerationValidationError("Target path already exists: {}".format(directory))
    parent = os.path.dirname(directory)
    if not os.path.isdir(parent):
        raise GenerationValidationError("Parent directory does not exist: {}".format(parent))
    if not os.access(parent, os.W_OK):
        raise GenerationValidationError("Parent directory is not writable: {}".format(parent))


def remove_dir(path):
    def on_error(func, error_path, exc_info):
        try:
            os.chmod(error_path, stat.S_IWRITE)
            func(error_path)
        except OSError:
            pass
    shutil.rmtree(path, onerror=on_error)


def has_commits(path):
    import subprocess
    try:
        result = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=path,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return result.returncode == 0 and int(result.stdout.decode().strip()) > 0
    except (OSError, ValueError):
        return False
