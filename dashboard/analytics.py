"""Validated analytics calculations for the GitHub profile dashboard."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any


class AnalyticsError(Exception):
    """Raised when dashboard analytics receive invalid input."""


def _non_negative_integer(value: Any, field: str) -> int:
    """Validate a non-negative integer without accepting booleans."""

    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise AnalyticsError(f"Invalid value for {field}: expected a non-negative integer.")

    return value


def calculate_overview(
    user: dict[str, Any],
    repositories: list[dict[str, Any]],
) -> dict[str, int]:
    """Calculate public profile and repository overview statistics."""

    if not isinstance(user, dict):
        raise AnalyticsError("User profile must be a dictionary.")

    if not isinstance(repositories, list):
        raise AnalyticsError("Repositories must be supplied as a list.")

    public_repositories = [
        repo for repo in repositories
        if isinstance(repo, dict) and repo.get("private") is False
    ]

    if len(public_repositories) != len(repositories):
        raise AnalyticsError("Repository list contains invalid or non-public entries.")

    reported_public_repositories = _non_negative_integer(
        user.get("public_repos"), "public_repos"
    )

    if reported_public_repositories != len(public_repositories):
        raise AnalyticsError(
            "Public repository count does not match the retrieved repository list."
        )

    stars = 0
    forks = 0
    original_repositories = 0

    for repo in public_repositories:
        stars += _non_negative_integer(
            repo.get("stargazers_count"), "stargazers_count"
        )
        forks += _non_negative_integer(
            repo.get("forks_count"), "forks_count"
        )

        if repo.get("fork") is False:
            original_repositories += 1

    return {
        "public_repositories": reported_public_repositories,
        "retrieved_public_repositories": len(public_repositories),
        "followers": _non_negative_integer(
            user.get("followers"), "followers"
        ),
        "stars": stars,
        "forks": forks,
        "original_repositories": original_repositories,
    }


def calculate_language_distribution(
    repositories: list[dict[str, Any]],
    language_data: dict[str, dict[str, int]],
) -> dict[str, Any]:
    """
    Aggregate language byte counts across original public repositories.

    Forked repositories are excluded to avoid counting inherited code.
    """

    if not isinstance(repositories, list) or not isinstance(language_data, dict):
        raise AnalyticsError("Invalid repository or language data.")

    totals: dict[str, int] = defaultdict(int)
    included_repositories = 0

    for repo in repositories:
        if not isinstance(repo, dict):
            raise AnalyticsError("Invalid repository entry.")

        if repo.get("private") is not False:
            raise AnalyticsError("Language analysis accepts public repositories only.")

        if repo.get("fork") is not False:
            continue

        name = repo.get("full_name")

        if not isinstance(name, str) or not name:
            raise AnalyticsError("Repository is missing its full_name.")

        if name not in language_data:
            continue

        languages = language_data[name]

        if not isinstance(languages, dict):
            raise AnalyticsError(f"Invalid language data for {name}.")

        included_repositories += 1

        for language, byte_count in languages.items():
            if not isinstance(language, str) or not language:
                raise AnalyticsError("Invalid language name.")

            totals[language] += _non_negative_integer(
                byte_count, f"{name}:{language}"
            )

    total_bytes = sum(totals.values())

    if total_bytes == 0:
        return {
            "available": False,
            "total_bytes": 0,
            "repositories_analyzed": included_repositories,
            "languages": [],
        }

    languages = [
        {
            "name": name,
            "bytes": byte_count,
            "percentage": round(byte_count / total_bytes * 100, 2),
        }
        for name, byte_count in sorted(
            totals.items(),
            key=lambda item: (-item[1], item[0].lower()),
        )
    ]

    return {
        "available": True,
        "total_bytes": total_bytes,
        "repositories_analyzed": included_repositories,
        "languages": languages,
    }


def select_repository_highlights(
    repositories: list[dict[str, Any]],
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Select public, original repositories using transparent ranking."""

    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise AnalyticsError("Highlight limit must be a positive integer.")

    if not isinstance(repositories, list):
        raise AnalyticsError("Repositories must be supplied as a list.")

    candidates = []

    for repo in repositories:
        if not isinstance(repo, dict):
            raise AnalyticsError("Invalid repository entry.")

        if repo.get("private") is not False or repo.get("fork") is not False:
            continue

        stars = _non_negative_integer(
            repo.get("stargazers_count"), "stargazers_count"
        )
        forks = _non_negative_integer(
            repo.get("forks_count"), "forks_count"
        )

        name = repo.get("name")
        full_name = repo.get("full_name")

        if not isinstance(name, str) or not isinstance(full_name, str):
            raise AnalyticsError("Repository is missing its identifying information.")

        candidates.append({
            "name": name,
            "full_name": full_name,
            "description": repo.get("description") or "",
            "html_url": repo.get("html_url") or "",
            "stars": stars,
            "forks": forks,
            "updated_at": repo.get("updated_at"),
            "language": repo.get("language"),
        })

    candidates.sort(
        key=lambda repo: (
            -repo["stars"],
            -repo["forks"],
            repo["name"].lower(),
        )
    )

    return candidates[:limit]


def generate_dashboard_data(
    user: dict[str, Any],
    repositories: list[dict[str, Any]],
    language_data: dict[str, dict[str, int]],
) -> dict[str, Any]:
    """Build the complete validated dataset consumed by the renderer."""

    overview = calculate_overview(user, repositories)
    languages = calculate_language_distribution(repositories, language_data)
    highlights = select_repository_highlights(repositories)

    return {
        "username": user["login"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overview": overview,
        "languages": languages,
        "highlights": highlights,
    }
