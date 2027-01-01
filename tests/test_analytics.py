import unittest

from dashboard.analytics import (
    AnalyticsError,
    calculate_language_distribution,
    calculate_overview,
    generate_dashboard_data,
    select_repository_highlights,
)


def make_repository(
    name,
    stars=0,
    forks=0,
    is_fork=False,
    private=False,
):
    return {
        "name": name,
        "full_name": f"Ali34GHI/{name}",
        "private": private,
        "fork": is_fork,
        "stargazers_count": stars,
        "forks_count": forks,
        "description": f"{name} description",
        "html_url": f"https://github.com/Ali34GHI/{name}",
        "updated_at": "2026-12-31T10:00:00Z",
        "language": None,
    }


class TestCalculateOverview(unittest.TestCase):

    def test_calculates_public_statistics(self):
        repositories = [
            make_repository("project-a", stars=3, forks=2),
            make_repository("project-b", stars=5, forks=1),
            make_repository("forked-project", stars=1, is_fork=True),
        ]

        user = {
            "public_repos": 3,
            "followers": 7,
        }

        result = calculate_overview(user, repositories)

        self.assertEqual(result["public_repositories"], 3)
        self.assertEqual(result["retrieved_public_repositories"], 3)
        self.assertEqual(result["followers"], 7)
        self.assertEqual(result["stars"], 9)
        self.assertEqual(result["forks"], 3)
        self.assertEqual(result["original_repositories"], 2)

    def test_rejects_mismatched_repository_count(self):
        user = {"public_repos": 2, "followers": 0}
        repositories = [make_repository("project-a")]

        with self.assertRaises(AnalyticsError):
            calculate_overview(user, repositories)

    def test_rejects_invalid_metric(self):
        user = {"public_repos": True, "followers": 0}

        with self.assertRaises(AnalyticsError):
            calculate_overview(user, [])


class TestLanguageDistribution(unittest.TestCase):

    def test_aggregates_language_bytes(self):
        repositories = [
            make_repository("project-a"),
            make_repository("project-b"),
            make_repository("forked-project", is_fork=True),
        ]

        language_data = {
            "Ali34GHI/project-a": {
                "Python": 700,
                "HTML": 300,
            },
            "Ali34GHI/project-b": {
                "Python": 500,
                "JavaScript": 500,
            },
            "Ali34GHI/forked-project": {
                "Java": 10000,
            },
        }

        result = calculate_language_distribution(
            repositories, language_data
        )

        self.assertTrue(result["available"])
        self.assertEqual(result["total_bytes"], 2000)
        self.assertEqual(result["repositories_analyzed"], 2)
        self.assertEqual(
            result["languages"][0],
            {"name": "Python", "bytes": 1200, "percentage": 60.0},
        )
        self.assertNotIn(
            "Java",
            [language["name"] for language in result["languages"]],
        )

    def test_handles_unavailable_language_data(self):
        repositories = [make_repository("project-a")]

        result = calculate_language_distribution(
            repositories,
            {"Ali34GHI/project-a": {}},
        )

        self.assertFalse(result["available"])
        self.assertEqual(result["total_bytes"], 0)
        self.assertEqual(result["languages"], [])

    def test_rejects_negative_language_bytes(self):
        repositories = [make_repository("project-a")]

        with self.assertRaises(AnalyticsError):
            calculate_language_distribution(
                repositories,
                {"Ali34GHI/project-a": {"Python": -10}},
            )


class TestRepositoryHighlights(unittest.TestCase):

    def test_ranks_original_repositories(self):
        repositories = [
            make_repository("low-stars", stars=1),
            make_repository("high-stars", stars=10),
            make_repository("forked", stars=100, is_fork=True),
        ]

        result = select_repository_highlights(repositories)

        self.assertEqual(
            [repo["name"] for repo in result],
            ["high-stars", "low-stars"],
        )

    def test_respects_limit(self):
        repositories = [
            make_repository(f"project-{index}", stars=index)
            for index in range(6)
        ]

        result = select_repository_highlights(repositories, limit=3)

        self.assertEqual(len(result), 3)

    def test_rejects_invalid_limit(self):
        with self.assertRaises(AnalyticsError):
            select_repository_highlights([], limit=0)


class TestDashboardData(unittest.TestCase):

    def test_generates_complete_dataset(self):
        repositories = [make_repository("project-a")]

        result = generate_dashboard_data(
            {"login": "Ali34GHI", "public_repos": 1, "followers": 0},
            repositories,
            {"Ali34GHI/project-a": {"Python": 100}},
        )

        self.assertEqual(result["username"], "Ali34GHI")
        self.assertIn("generated_at", result)
        self.assertEqual(result["overview"]["public_repositories"], 1)
        self.assertTrue(result["languages"]["available"])
        self.assertEqual(len(result["highlights"]), 1)


if __name__ == "__main__":
    unittest.main()
