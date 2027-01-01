"""GitHub REST API client for the bilingual profile dashboard."""

from __future__ import annotations

import json
import os
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class GitHubAPIError(Exception):
    """Raised when a GitHub API request fails."""


class GitHubAPIClient:
    """Small, dependency-free client for public GitHub profile data."""

    BASE_URL = "https://api.github.com"
    API_VERSION = "2026-03-10"
    PER_PAGE = 100
    TIMEOUT = 15
    MAX_RETRIES = 3

    def __init__(
        self,
        username: str,
        token: str | None = None,
    ) -> None:
        username = username.strip()

        if not username:
            raise ValueError("GitHub username cannot be empty.")

        self.username = username
        self.token = token or os.getenv("GITHUB_TOKEN")

    def _request(self, url: str) -> Any:
        """Perform a GET request with bounded retries and error handling."""

        if not url.startswith(f"{self.BASE_URL}/"):
            raise GitHubAPIError("Refusing to request an unexpected API URL.")

        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": self.API_VERSION,
            "User-Agent": "Ali34GHI-Profile-Dashboard",
        }

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        for attempt in range(self.MAX_RETRIES + 1):
            request = Request(url, headers=headers, method="GET")

            try:
                with urlopen(request, timeout=self.TIMEOUT) as response:
                    return json.loads(response.read().decode("utf-8"))

            except HTTPError as error:
                body = error.read().decode("utf-8", errors="replace")

                retryable = error.code in {429, 500, 502, 503, 504}
                rate_limited = (
                    error.code == 403
                    and error.headers.get("X-RateLimit-Remaining") == "0"
                )

                if attempt < self.MAX_RETRIES and (retryable or rate_limited):
                    retry_after = error.headers.get("Retry-After")

                    if retry_after and retry_after.isdigit():
                        delay = int(retry_after)
                    elif rate_limited:
                        reset = error.headers.get("X-RateLimit-Reset")
                        delay = max(1, int(reset) - int(time.time())) if reset else 60
                    else:
                        delay = 2 ** attempt

                    time.sleep(min(delay, 60))
                    continue

                raise GitHubAPIError(
                    f"GitHub API returned HTTP {error.code}: {body[:500]}"
                ) from error

            except (URLError, TimeoutError) as error:
                if attempt < self.MAX_RETRIES:
                    time.sleep(2 ** attempt)
                    continue

                raise GitHubAPIError(
                    f"Could not connect to GitHub API: {error}"
                ) from error

            except (json.JSONDecodeError, UnicodeDecodeError) as error:
                raise GitHubAPIError(
                    "GitHub API returned an invalid JSON response."
                ) from error

        raise GitHubAPIError("GitHub API request failed after retries.")

    def get_user(self) -> dict[str, Any]:
        """Retrieve the user's public profile."""

        username = quote(self.username, safe="")
        data = self._request(f"{self.BASE_URL}/users/{username}")

        login = data.get("login") if isinstance(data, dict) else None

        if not isinstance(login, str) or login.lower() != self.username.lower():
            raise GitHubAPIError("GitHub returned an unexpected user profile.")

        return data

    def list_public_repositories(self) -> list[dict[str, Any]]:
        """Retrieve every accessible public repository owned by the user."""

        username = quote(self.username, safe="")
        repositories: list[dict[str, Any]] = []
        page = 1

        while True:
            url = (
                f"{self.BASE_URL}/users/{username}/repos"
                f"?type=owner&sort=updated&direction=desc"
                f"&per_page={self.PER_PAGE}&page={page}"
            )

            batch = self._request(url)

            if not isinstance(batch, list):
                raise GitHubAPIError("Unexpected repository response format.")

            for repository in batch:
                if not isinstance(repository, dict):
                    raise GitHubAPIError("Invalid repository entry received.")

                # Never include private repositories in the public dashboard.
                if repository.get("private") is False:
                    repositories.append(repository)

            if len(batch) < self.PER_PAGE:
                break

            page += 1

        return repositories

    def get_repository_languages(
        self,
        repository: dict[str, Any],
    ) -> dict[str, int]:
        """Retrieve language byte counts for one public repository."""

        if repository.get("private") is not False:
            raise ValueError("Language statistics are limited to public repositories.")

        languages_url = repository.get("languages_url")

        if not isinstance(languages_url, str):
            raise GitHubAPIError("Repository has no valid languages endpoint.")

        data = self._request(languages_url)

        if not isinstance(data, dict):
            raise GitHubAPIError("Unexpected language response format.")

        validated: dict[str, int] = {}

        for language, byte_count in data.items():
            if (
                not isinstance(language, str)
                or not language
                or isinstance(byte_count, bool)
                or not isinstance(byte_count, int)
            ):
                raise GitHubAPIError("Invalid language statistics received.")

            if byte_count < 0:
                raise GitHubAPIError("Negative language byte count received.")

            validated[language] = byte_count

        return validated

    def get_rate_limit(self) -> dict[str, Any]:
        """Retrieve current API rate-limit information."""

        data = self._request(f"{self.BASE_URL}/rate_limit")

        if not isinstance(data, dict):
            raise GitHubAPIError("Unexpected rate-limit response format.")

        return data
