#!/usr/bin/env python
"""Command line adapter for the GitAmigo generation service."""

import argparse
import os
import sys

from gitamigo_service import GenerationConfig, GenerationError, generate


def arguments(argsval):
    parser = argparse.ArgumentParser(
        description="Generate synthetic Git commit history to populate a GitHub contributions graph."
    )
    parser.add_argument("-nw", "--no_weekends", action="store_true", default=False,
                        help="Do not commit on weekends.")
    parser.add_argument("-mc", "--max_commits", type=int, default=10,
                        help="Maximum commits per day (1-20). The actual number is chosen randomly between 1 and this value. Default: 10.")
    parser.add_argument("-fr", "--frequency", type=int, default=80,
                        help="Percentage of eligible days that receive commits (0-100). 0 = no commits; 100 = commit every eligible day. Default: 80.")
    parser.add_argument("-r", "--repository", type=str,
                        help="Remote repository URL (HTTPS or SSH). Example: git@github.com:user/repo.git or https://github.com/user/repo.git")
    parser.add_argument("-un", "--user_name", type=str,
                        help="Override git user.name for the generated repository. Must be non-empty. If omitted, the global Git config value is used.")
    parser.add_argument("-ue", "--user_email", type=str,
                        help="Override git user.email for the generated repository. Must be non-empty. If omitted, the global Git config value is used.")
    parser.add_argument("-db", "--days_before", type=int, default=365,
                        help="Number of days before today to start committing (inclusive). Must be >= 0. Default: 365.")
    parser.add_argument("-da", "--days_after", type=int, default=0,
                        help="Number of days after today to continue committing. Must be >= 0. Default: 0.")
    ns = parser.parse_args(argsval)
    if ns.days_before < 0:
        raise SystemExit("days_before must not be negative")
    if ns.days_after < 0:
        raise SystemExit("days_after must not be negative")
    if not 0 <= ns.frequency <= 100:
        parser.error("frequency must be between 0 and 100 inclusive.")
    return ns


def main(def_args=None):
    args = arguments(sys.argv[1:] if def_args is None else def_args)
    config = GenerationConfig(
        output_directory=os.getcwd(),
        days_before=args.days_before,
        days_after=args.days_after,
        frequency=args.frequency,
        max_commits=args.max_commits,
        no_weekends=args.no_weekends,
        user_name=args.user_name,
        user_email=args.user_email,
        remote_url=args.repository,
    )
    try:
        result = generate(config)
    except GenerationError as exc:
        print("ERROR: {}".format(exc), file=sys.stderr)
        if exc.repository_path:
            print("Local repository preserved at: {}".format(exc.repository_path), file=sys.stderr)
        raise SystemExit(1)
    print("\nRepository generation \x1b[6;30;42mcompleted successfully\x1b[0m!")
    return result


if __name__ == "__main__":
    main()
