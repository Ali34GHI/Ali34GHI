import unittest

from dashboard.validator import (
    DashboardValidationError,
    validate_dashboard_data,
    validate_svg,
)


def valid_data():
    return {
        "username": "Ali34GHI",
        "generated_at": "2026-12-31T19:00:00+00:00",
        "overview": {
            "public_repositories": 2,
            "retrieved_public_repositories": 2,
            "original_repositories": 2,
            "followers": 10,
            "stars": 15,
            "forks": 3,
        },
        "languages": {
            "available": True,
            "total_bytes": 10000,
            "repositories_analyzed": 2,
            "languages": [
                {"name": "Python", "bytes": 7500, "percentage": 75.0},
                {"name": "HTML", "bytes": 2500, "percentage": 25.0},
            ],
        },
        "highlights": [
            {
                "name": "energy-platform",
                "full_name": "Ali34GHI/energy-platform",
                "description": "Energy systems modelling",
                "html_url": "https://github.com/Ali34GHI/energy-platform",
                "stars": 10,
                "forks": 2,
                "updated_at": "2026-12-30T10:00:00Z",
                "language": "Python",
            }
        ],
    }


class DashboardDataValidatorTests(unittest.TestCase):

    def test_accepts_valid_dashboard_data(self):
        validate_dashboard_data(valid_data())

    def test_rejects_non_dictionary(self):
        with self.assertRaises(DashboardValidationError):
            validate_dashboard_data([])

    def test_rejects_incomplete_repository_retrieval(self):
        data = valid_data()
        data["overview"]["retrieved_public_repositories"] = 1

        with self.assertRaises(DashboardValidationError):
            validate_dashboard_data(data)

    def test_rejects_incomplete_language_retrieval(self):
        data = valid_data()
        data["languages"]["repositories_analyzed"] = 1

        with self.assertRaises(DashboardValidationError):
            validate_dashboard_data(data)

    def test_accepts_unavailable_language_data(self):
        data = valid_data()
        data["languages"] = {
            "available": False,
            "total_bytes": 0,
            "repositories_analyzed": 2,
            "languages": [],
        }

        validate_dashboard_data(data)

    def test_rejects_inconsistent_language_totals(self):
        data = valid_data()
        data["languages"]["total_bytes"] = 9000

        with self.assertRaises(DashboardValidationError):
            validate_dashboard_data(data)

    def test_rejects_invalid_github_url(self):
        data = valid_data()
        data["highlights"][0]["html_url"] = "https://evil.example/repo"

        with self.assertRaises(DashboardValidationError):
            validate_dashboard_data(data)

    def test_rejects_duplicate_language(self):
        data = valid_data()
        data["languages"]["languages"][1]["name"] = "Python"

        with self.assertRaises(DashboardValidationError):
            validate_dashboard_data(data)

    def test_rejects_duplicate_repository(self):
        data = valid_data()
        data["highlights"].append(data["highlights"][0].copy())

        with self.assertRaises(DashboardValidationError):
            validate_dashboard_data(data)

    def test_rejects_more_than_four_highlights(self):
        data = valid_data()
        data["highlights"] = data["highlights"] * 5

        with self.assertRaises(DashboardValidationError):
            validate_dashboard_data(data)

    def test_rejects_invalid_timestamp(self):
        data = valid_data()
        data["generated_at"] = "invalid"

        with self.assertRaises(DashboardValidationError):
            validate_dashboard_data(data)


class SVGValidatorTests(unittest.TestCase):

    def test_accepts_valid_svg(self):
        validate_svg(
            '<svg xmlns="http://www.w3.org/2000/svg">'
            '<text>GitHub Dashboard</text></svg>'
        )

    def test_rejects_invalid_xml(self):
        with self.assertRaises(DashboardValidationError):
            validate_svg("<svg><text>broken</svg>")

    def test_rejects_non_svg_root(self):
        with self.assertRaises(DashboardValidationError):
            validate_svg("<html></html>")

    def test_rejects_script_element(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg">'
            '<script>alert(1)</script></svg>'
        )

        with self.assertRaises(DashboardValidationError):
            validate_svg(svg)

    def test_rejects_event_handler(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg">'
            '<text onclick="alert(1)">Dashboard</text></svg>'
        )

        with self.assertRaises(DashboardValidationError):
            validate_svg(svg)

    def test_rejects_unsafe_external_link(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg">'
            '<a href="https://evil.example/">'
            '<text>Link</text></a></svg>'
        )

        with self.assertRaises(DashboardValidationError):
            validate_svg(svg)

    def test_accepts_github_external_link(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg">'
            '<a href="https://github.com/Ali34GHI">'
            '<text>GitHub</text></a></svg>'
        )

        validate_svg(svg)


if __name__ == "__main__":
    unittest.main()
