"""Typed inputs and outputs for generation."""

from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional


@dataclass(frozen=True)
class GenerationConfig:
    output_directory: str
    days_before: int = 365
    days_after: int = 0
    frequency: int = 80
    max_commits: int = 10
    no_weekends: bool = False
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    remote_url: Optional[str] = None


@dataclass(frozen=True)
class GenerationProgress:
    stage: str
    completed_days: int
    total_days: int
    current_date: Optional[datetime] = None


ProgressCallback = Callable[[GenerationProgress], None]


@dataclass(frozen=True)
class GenerationResult:
    repository_path: str
    commits_created: int
    started_at: datetime
    completed_at: datetime
    remote_pushed: bool = False
