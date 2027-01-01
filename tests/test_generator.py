"""Tests for the dashboard generation pipeline."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dashboard.github_api import GitHubAPIError
from scripts.generate_dashboard import (
    DashboardGenerationError,
    atomic_write_if_changed,
    collect_language_data,
    publish_dashboards,
)


class FakeGitHubClient:
    def __init__(self, responses=None, failure=None):
        self.responses = responses or {}
        self.failure = failure
        self.requested = []

    def get_repository_languages(self, repository):
        name = repository["full_name"]
        self.requested.append(name)

        if self.failure:
            raise self.failure

        return self.responses[name]


class TestCollectLanguageData(unittest.TestCase):

    def test_collects_languages_from_original_repositories(self):
        repositories = [
            {"full_name": "Ali34GHI/project-a", "fork": False},
            {"full_name": "Ali34GHI/project-b", "fork": False},
        ]
        client = FakeGitHubClient({
            "Ali34GHI/project-a": {"Python": 1200},
            "Ali34GHI/project-b": {"JavaScript": 800},
        })

        result = collect_language_data(client, repositories)

        self.assertEqual(
            result,
            {
                "Ali34GHI/project-a": {"Python": 1200},
                "Ali34GHI/project-b": {"JavaScript": 800},
            },
        )
        self.assertEqual(len(client.requested), 2)

    def test_excludes_forked_repositories(self):
        repositories = [
            {"full_name": "Ali34GHI/original", "fork": False},
            {"full_name": "Ali34GHI/forked", "fork": True},
        ]
        client = FakeGitHubClient({
            "Ali34GHI/original": {"Python": 500},
        })

        result = collect_language_data(client, repositories)

        self.assertEqual(
            result,
            {"Ali34GHI/original": {"Python": 500}},
        )
        self.assertEqual(client.requested, ["Ali34GHI/original"])

    def test_preserves_empty_language_results(self):
        repositories = [
            {"full_name": "Ali34GHI/empty-project", "fork": False},
        ]
        client = FakeGitHubClient({
            "Ali34GHI/empty-project": {},
        })

        result = collect_language_data(client, repositories)

        self.assertEqual(result, {"Ali34GHI/empty-project": {}})

    def test_rejects_original_repository_without_full_name(self):
        repositories = [{"fork": False}]
        client = FakeGitHubClient()

        with self.assertRaises(DashboardGenerationError):
            collect_language_data(client, repositories)

    def test_api_failure_stops_language_collection(self):
        repositories = [
            {"full_name": "Ali34GHI/project-a", "fork": False},
        ]
        client = FakeGitHubClient(
            failure=GitHubAPIError("API request failed")
        )

        with self.assertRaises(DashboardGenerationError):
            collect_language_data(client, repositories)


class TestAtomicWrite(unittest.TestCase):

    def test_creates_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dashboard.svg"

            changed = atomic_write_if_changed(path, "<svg></svg>")

            self.assertTrue(changed)
            self.assertEqual(path.read_text(encoding="utf-8"), "<svg></svg>")

    def test_does_not_rewrite_unchanged_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dashboard.svg"
            path.write_text("<svg></svg>", encoding="utf-8")

            changed = atomic_write_if_changed(path, "<svg></svg>")

            self.assertFalse(changed)
            self.assertEqual(path.read_text(encoding="utf-8"), "<svg></svg>")

    def test_replaces_changed_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dashboard.svg"
            path.write_text("<svg>old</svg>", encoding="utf-8")

            changed = atomic_write_if_changed(path, "<svg>new</svg>")

            self.assertTrue(changed)
            self.assertEqual(path.read_text(encoding="utf-8"), "<svg>new</svg>")

    def test_created_file_has_public_read_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dashboard.svg"

            atomic_write_if_changed(path, "<svg></svg>")

            self.assertEqual(path.stat().st_mode & 0o777, 0o644)

    def test_corrects_permissions_of_unchanged_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dashboard.svg"
            path.write_text("<svg></svg>", encoding="utf-8")
            path.chmod(0o600)

            changed = atomic_write_if_changed(path, "<svg></svg>")

            self.assertFalse(changed)
            self.assertEqual(path.stat().st_mode & 0o777, 0o644)

    def test_preserves_existing_file_when_replace_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dashboard.svg"
            path.write_text("<svg>original</svg>", encoding="utf-8")

            with patch(
                "scripts.generate_dashboard.os.replace",
                side_effect=OSError("Simulated replacement failure"),
            ):
                with self.assertRaises(DashboardGenerationError):
                    atomic_write_if_changed(path, "<svg>updated</svg>")

            self.assertEqual(
                path.read_text(encoding="utf-8"),
                "<svg>original</svg>",
            )


class TestPublishDashboards(unittest.TestCase):

    def test_reports_only_changed_files(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "dashboard-en.svg"
            second = Path(directory) / "dashboard-fr.svg"

            first.write_text("<svg>same</svg>", encoding="utf-8")

            changed = publish_dashboards({
                first: "<svg>same</svg>",
                second: "<svg>new</svg>",
            })

            self.assertEqual(changed, [second])
            self.assertEqual(second.read_text(encoding="utf-8"), "<svg>new</svg>")


if __name__ == "__main__":
    unittest.main()
