import json
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from dashboard.github_api import GitHubAPIClient, GitHubAPIError


def make_repository(number, private=False):
    return {
        "id": number,
        "name": f"repo-{number}",
        "full_name": f"Ali34GHI/repo-{number}",
        "private": private,
        "fork": False,
        "languages_url": (
            f"https://api.github.com/repos/Ali34GHI/repo-{number}/languages"
        ),
    }


class GitHubAPIClientTests(unittest.TestCase):

    def setUp(self):
        self.client = GitHubAPIClient("Ali34GHI", token="test-token")

    def test_rejects_empty_username(self):
        with self.assertRaises(ValueError):
            GitHubAPIClient(" ")

    def test_user_profile_is_validated(self):
        self.client._request = MagicMock(
            return_value={"login": "Ali34GHI", "followers": 5}
        )

        result = self.client.get_user()

        self.assertEqual(result["login"], "Ali34GHI")

    def test_rejects_wrong_user_profile(self):
        self.client._request = MagicMock(
            return_value={"login": "DifferentUser"}
        )

        with self.assertRaises(GitHubAPIError):
            self.client.get_user()

    def test_rejects_non_string_user_login(self):
        self.client._request = MagicMock(
            return_value={"login": 123}
        )

        with self.assertRaises(GitHubAPIError):
            self.client.get_user()

    def test_rejects_non_dictionary_user_response(self):
        self.client._request = MagicMock(return_value=[])

        with self.assertRaises(GitHubAPIError):
            self.client.get_user()

    def test_repository_pagination_and_private_filtering(self):
        first_page = [
            make_repository(i) for i in range(1, 101)
        ]
        second_page = [
            make_repository(101),
            make_repository(102, private=True),
        ]

        self.client._request = MagicMock(
            side_effect=[first_page, second_page]
        )

        repositories = self.client.list_public_repositories()

        self.assertEqual(len(repositories), 101)
        self.assertTrue(
            all(repo["private"] is False for repo in repositories)
        )
        self.assertEqual(self.client._request.call_count, 2)

        first_url = self.client._request.call_args_list[0].args[0]
        second_url = self.client._request.call_args_list[1].args[0]

        self.assertIn("page=1", first_url)
        self.assertIn("page=2", second_url)
        self.assertIn("type=owner", first_url)

    def test_rejects_invalid_repository_response(self):
        self.client._request = MagicMock(return_value={"repositories": []})

        with self.assertRaises(GitHubAPIError):
            self.client.list_public_repositories()

    def test_rejects_invalid_repository_entry(self):
        self.client._request = MagicMock(return_value=["invalid"])

        with self.assertRaises(GitHubAPIError):
            self.client.list_public_repositories()

    def test_rejects_private_repository_language_request(self):
        with self.assertRaises(ValueError):
            self.client.get_repository_languages(
                make_repository(1, private=True)
            )

    def test_retrieves_repository_languages(self):
        repository = make_repository(1)

        self.client._request = MagicMock(
            return_value={"Python": 7500, "HTML": 2500}
        )

        result = self.client.get_repository_languages(repository)

        self.assertEqual(result["Python"], 7500)
        self.assertEqual(result["HTML"], 2500)

    def test_rejects_negative_language_bytes(self):
        repository = make_repository(1)

        self.client._request = MagicMock(
            return_value={"Python": -10}
        )

        with self.assertRaises(GitHubAPIError):
            self.client.get_repository_languages(repository)

    def test_rejects_boolean_language_bytes(self):
        repository = make_repository(1)

        self.client._request = MagicMock(
            return_value={"Python": True}
        )

        with self.assertRaises(GitHubAPIError):
            self.client.get_repository_languages(repository)

    def test_rejects_non_dictionary_language_response(self):
        repository = make_repository(1)
        self.client._request = MagicMock(return_value=[])

        with self.assertRaises(GitHubAPIError):
            self.client.get_repository_languages(repository)

    def test_rejects_unexpected_api_url(self):
        with self.assertRaises(GitHubAPIError):
            self.client._request("https://evil.example/api")

    @patch("dashboard.github_api.urlopen")
    def test_request_sends_expected_headers(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = json.dumps({"ok": True}).encode()
        response.__enter__.return_value = response
        mock_urlopen.return_value = response

        result = self.client._request(
            "https://api.github.com/rate_limit"
        )

        self.assertEqual(result, {"ok": True})

        request = mock_urlopen.call_args.args[0]

        self.assertEqual(
            request.get_header("Authorization"),
            "Bearer test-token",
        )
        self.assertEqual(
            request.get_header("X-github-api-version"),
            self.client.API_VERSION,
        )

    @patch("dashboard.github_api.time.sleep")
    @patch("dashboard.github_api.urlopen")
    def test_retries_temporary_server_error(
        self, mock_urlopen, mock_sleep
    ):
        error = HTTPError(
            "https://api.github.com/rate_limit",
            503,
            "Service Unavailable",
            {},
            None,
        )

        response = MagicMock()
        response.read.return_value = b'{"ok": true}'
        response.__enter__.return_value = response

        mock_urlopen.side_effect = [error, response]

        result = self.client._request(
            "https://api.github.com/rate_limit"
        )

        self.assertEqual(result, {"ok": True})
        self.assertEqual(mock_urlopen.call_count, 2)
        mock_sleep.assert_called_once()

    def test_rate_limit_response(self):
        self.client._request = MagicMock(
            return_value={"resources": {"core": {"remaining": 50}}}
        )

        result = self.client.get_rate_limit()

        self.assertEqual(result["resources"]["core"]["remaining"], 50)


if __name__ == "__main__":
    unittest.main()
