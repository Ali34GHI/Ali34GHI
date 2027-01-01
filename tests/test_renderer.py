import unittest
import xml.etree.ElementTree as ET

from dashboard.renderer import render_dashboard, _safe_repository_url


def sample_data():
    return {
        "username": "Ali34GHI",
        "generated_at": "2026-12-31T19:00:00+00:00",
        "overview": {
            "public_repositories": 2,
            "original_repositories": 2,
            "followers": 10,
            "stars": 15,
            "forks": 3,
        },
        "languages": {
            "available": True,
            "languages": [
                {"name": "Python", "bytes": 7500, "percentage": 75.0},
                {"name": "HTML", "bytes": 2500, "percentage": 25.0},
            ],
        },
        "highlights": [
            {
                "name": "energy-platform",
                "description": "Energy systems & modelling",
                "stars": 10,
                "forks": 2,
                "language": "Python",
                "html_url": "https://github.com/Ali34GHI/energy-platform",
            }
        ],
    }


class RendererTests(unittest.TestCase):

    def test_renders_english_dashboard(self):
        svg = render_dashboard(sample_data(), "en")
        self.assertIn("GITHUB ANALYTICS", svg)
        self.assertIn("PUBLIC REPOSITORIES", svg)

    def test_renders_french_dashboard(self):
        svg = render_dashboard(sample_data(), "fr")
        self.assertIn("ANALYSE GITHUB", svg)
        self.assertIn("DÉPÔTS PUBLICS", svg)

    def test_output_is_valid_xml(self):
        for language in ("en", "fr"):
            with self.subTest(language=language):
                ET.fromstring(render_dashboard(sample_data(), language))

    def test_special_characters_are_escaped_correctly(self):
        data = sample_data()
        data["highlights"][0]["description"] = "Energy & hydrogen <systems>"
        svg = render_dashboard(data)
        self.assertIn("Energy &amp; hydrogen &lt;systems&gt;", svg)
        self.assertNotIn("&amp;amp;", svg)

    def test_unsafe_repository_url_is_rejected(self):
        unsafe_urls = [
            "http://github.com/user/repo",
            "https://github.com.evil.example/user/repo",
            "javascript:alert(1)",
            "https://user:password@github.com/user/repo",
        ]

        for url in unsafe_urls:
            with self.subTest(url=url):
                self.assertEqual(_safe_repository_url(url), "")

    def test_valid_repository_url_is_accepted(self):
        url = "https://github.com/Ali34GHI/energy-platform"
        self.assertEqual(_safe_repository_url(url), url)

    def test_invalid_language_percentage_is_rejected(self):
        data = sample_data()
        data["languages"]["languages"][0]["percentage"] = 120

        with self.assertRaises(ValueError):
            render_dashboard(data)

    def test_language_percentages_must_sum_to_approximately_100(self):
        data = sample_data()
        data["languages"]["languages"][1]["percentage"] = 10

        with self.assertRaises(ValueError):
            render_dashboard(data)

    def test_invalid_dashboard_language_is_rejected(self):
        with self.assertRaises(ValueError):
            render_dashboard(sample_data(), "de")

    def test_empty_language_data_is_supported(self):
        data = sample_data()
        data["languages"] = {
            "available": False,
            "languages": [],
        }

        svg = render_dashboard(data)
        self.assertIn("No language data available", svg)
        ET.fromstring(svg)

    def test_invalid_timestamp_is_rejected(self):
        data = sample_data()
        data["generated_at"] = "not-a-timestamp"

        with self.assertRaises(ValueError):
            render_dashboard(data)


if __name__ == "__main__":
    unittest.main()
