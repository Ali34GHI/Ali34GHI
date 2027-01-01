"""Generate bilingual GitHub analytics dashboards."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from typing import Any

# Resolve the project root independently of the working directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.analytics import (
    AnalyticsError,
    generate_dashboard_data,
)
from dashboard.github_api import (
    GitHubAPIClient,
    GitHubAPIError,
)
from dashboard.renderer import render_dashboard
from dashboard.validator import (
    DashboardValidationError,
    validate_dashboard_data,
    validate_svg,
)


USERNAME = "Ali34GHI"

OUTPUTS = {
    "en": PROJECT_ROOT / "assets" / "dashboard-en.svg",
    "fr": PROJECT_ROOT / "assets" / "dashboard-fr.svg",
}


class DashboardGenerationError(Exception):
    """Raised when dashboard generation cannot complete safely."""


def collect_language_data(
    client: GitHubAPIClient,
    repositories: list[dict[str, Any]],
) -> dict[str, dict[str, int]]:
    """
    Retrieve language statistics for every original public repository.

    Forks are excluded. An empty dictionary is retained when GitHub
    legitimately reports no language statistics for a repository.
    """

    language_data: dict[str, dict[str, int]] = {}

    for repository in repositories:
        if repository.get("fork") is not False:
            continue

        full_name = repository.get("full_name")

        if not isinstance(full_name, str) or not full_name:
            raise DashboardGenerationError(
                "A repository is missing its full_name."
            )

        try:
            language_data[full_name] = client.get_repository_languages(
                repository
            )
        except (GitHubAPIError, ValueError) as error:
            raise DashboardGenerationError(
                f"Could not retrieve language statistics for {full_name}: "
                f"{error}"
            ) from error

    return language_data


def render_dashboards(data: dict[str, Any]) -> dict[Path, str]:
    """Render and validate both language versions before writing anything."""

    rendered: dict[Path, str] = {}

    for language, output_path in OUTPUTS.items():
        svg = render_dashboard(data, language)

        validate_svg(svg)

        rendered[output_path] = svg

    return rendered


def atomic_write_if_changed(output_path: Path, content: str) -> bool:
    """
    Atomically replace one output file if its content has changed.

    The temporary file is created in the destination directory so that
    os.replace() operates on the same filesystem.
    """

    output_path.parent.mkdir(parents=True, exist_ok=True)

    if output_path.exists():
        try:
            if output_path.read_text(encoding="utf-8") == content:
                if output_path.stat().st_mode & 0o777 != 0o644:
                    os.chmod(output_path, 0o644)
                return False
        except OSError as error:
            raise DashboardGenerationError(
                f"Could not inspect or update permissions for {output_path}: {error}"
            ) from error

    temporary_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=output_path.parent,
            prefix=f".{output_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())

        os.chmod(temporary_path, 0o644)
        os.replace(temporary_path, output_path)
        temporary_path = None

        return True

    except OSError as error:
        raise DashboardGenerationError(
            f"Could not safely write {output_path}: {error}"
        ) from error

    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass


def publish_dashboards(rendered: dict[Path, str]) -> list[Path]:
    """Publish validated dashboards and return the files that changed."""

    changed: list[Path] = []

    for output_path, content in rendered.items():
        if atomic_write_if_changed(output_path, content):
            changed.append(output_path)

    return changed


def main() -> int:
    """Run the complete dashboard generation process."""

    print("========== GITHUB DASHBOARD GENERATION ==========")
    print(f"Profile: {USERNAME}")

    try:
        client = GitHubAPIClient(USERNAME)

        print("\n[1/6] Retrieving public profile...")
        user = client.get_user()

        print("[2/6] Retrieving public repositories...")
        repositories = client.list_public_repositories()

        print(f"      Retrieved: {len(repositories)} repositories")

        print("[3/6] Collecting language statistics...")
        language_data = collect_language_data(client, repositories)

        original_count = sum(
            1 for repository in repositories
            if repository.get("fork") is False
        )

        if len(language_data) != original_count:
            raise DashboardGenerationError(
                "Language retrieval is incomplete. "
                "Dashboard publication has been cancelled."
            )

        print(
            f"      Analyzed: {len(language_data)} original repositories"
        )

        print("[4/6] Calculating analytics...")
        data = generate_dashboard_data(
            user=user,
            repositories=repositories,
            language_data=language_data,
        )

        print("[5/6] Validating dashboard data...")
        validate_dashboard_data(data)

        rendered = render_dashboards(data)

        print("[6/6] Publishing validated dashboards...")
        changed = publish_dashboards(rendered)

        if changed:
            for output_path in changed:
                print(f"      Updated: {output_path.relative_to(PROJECT_ROOT)}")
        else:
            print("      No changes detected; existing dashboards preserved.")

        print("\n========== GENERATION SUCCESSFUL ==========")
        print(f"Public repositories: {data['overview']['public_repositories']}")
        print(f"Followers: {data['overview']['followers']}")
        print(f"Stars: {data['overview']['stars']}")
        print(f"Forks: {data['overview']['forks']}")
        print(f"Language data available: {data['languages']['available']}")
        print(f"Files updated: {len(changed)}")

        return 0

    except (
        GitHubAPIError,
        AnalyticsError,
        DashboardValidationError,
        DashboardGenerationError,
        OSError,
        ValueError,
        KeyError,
    ) as error:
        print("\n========== GENERATION FAILED ==========")
        print(str(error))
        print("Existing dashboard files have not been intentionally replaced.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
