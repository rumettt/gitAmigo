"""Validation for service inputs and generation settings."""

import os
import re

from .errors import GenerationValidationError

_HTTPS_RE = re.compile(
    r"^https://[A-Za-z0-9._~-]+(?:/[A-Za-z0-9._~%!$&'()*+,;:@-]+)+(?:\.git)?$"
)
_SSH_RE = re.compile(
    r"^[A-Za-z0-9_-]+@[A-Za-z0-9._-]+:[A-Za-z0-9._~%!$&'()*+,;@/-]+(?:\.git)?$"
)


def validate_remote_url(url):
    if not url:
        raise GenerationValidationError("Remote URL is empty.")
    if url.startswith("https://") and "@" in url[8:].split("/")[0]:
        raise GenerationValidationError("Remote URL contains embedded credentials which are not supported.")
    if not (_HTTPS_RE.match(url) or _SSH_RE.match(url)):
        raise GenerationValidationError("Unsupported remote URL format.")


def validate_config(config):
    if (not config.output_directory or not os.path.isabs(config.output_directory)
            or not os.path.isdir(config.output_directory)):
        raise GenerationValidationError("Output directory must be an existing absolute directory.")
    if config.days_before < 0 or config.days_after < 0:
        raise GenerationValidationError("Day counts must not be negative.")
    if not 0 <= config.frequency <= 100:
        raise GenerationValidationError("Frequency must be between 0 and 100 inclusive.")
    for name, value in (("user.name", config.user_name), ("user.email", config.user_email)):
        if value is not None and not value.strip():
            raise GenerationValidationError("{} must not be empty or whitespace-only.".format(name))
    if config.remote_url is not None:
        validate_remote_url(config.remote_url)
