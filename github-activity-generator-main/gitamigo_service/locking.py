"""Cross-platform advisory repository locks."""

import hashlib
import os
import platform
import tempfile

if platform.system() != "Windows":
    import fcntl

_IS_WINDOWS = platform.system() == "Windows"
_LOCKS = {}


def lock_path(repo_path):
    key = os.path.realpath(os.path.abspath(repo_path))
    digest = hashlib.sha1(key.encode()).hexdigest()[:16]
    return os.path.join(tempfile.gettempdir(), "gag_lock_{}.lock".format(digest))


def acquire_lock(repo_path):
    flags = os.O_CREAT | os.O_WRONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(lock_path(repo_path), flags, 0o600)
    except OSError as exc:
        raise RuntimeError("Cannot create lock file: {}".format(exc))
    try:
        if _IS_WINDOWS:
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        raise RuntimeError("Another generation process is already working on '{}'".format(repo_path))
    _LOCKS[repo_path] = fd


def release_lock(repo_path):
    fd = _LOCKS.pop(repo_path, None)
    if fd is None:
        return
    try:
        if _IS_WINDOWS:
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
