"""Typed service failures, independent of command-line exit handling."""


class GenerationError(Exception):
    def __init__(self, message, repository_path=None, cause=None):
        super(GenerationError, self).__init__(message)
        self.repository_path = repository_path
        self.cause = cause


class GenerationValidationError(GenerationError, ValueError):
    pass
