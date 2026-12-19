import os
from unittest import TestCase
from unittest.mock import patch

import httpx

from automation.providers.local import endpoint, request, selected_model


class LocalServerTests(TestCase):
    def setUp(self):
        self.enterContext(
            patch.dict(os.environ, LLM_MODEL="", LLM_API_KEY="test-private-value")
        )
        selected_model.cache_clear()
        self.addCleanup(selected_model.cache_clear)

    def test_selection(self):
        with patch(
            "automation.providers.local.request",
            return_value={"data": [{"id": "a"}, {"id": "b"}]},
        ):
            with self.assertRaisesRegex(ValueError, "LLM_MODEL.*a.*b"):
                selected_model()
            os.environ["LLM_MODEL"] = "b"
            self.assertEqual(selected_model(), "b")

    def test_empty_or_invalid_listing(self):
        for data in ({"data": []}, {"error": "bad"}, {"data": [{}]}):
            with (
                patch("automation.providers.local.request", return_value=data),
                self.assertRaises(ValueError),
            ):
                selected_model()

    def test_endpoint(self):
        for base in (
            "http://remote.invalid/v1",
            "http://localhost@remote.invalid",
            "http://key@localhost:1234",
            "ftp://localhost",
        ):
            with (
                patch.dict(os.environ, LLM_API_BASE=base),
                self.assertRaises(ValueError),
            ):
                endpoint()

    def test_connection_help(self):
        with (
            patch.dict(os.environ, LLM_API_BASE="http://127.0.0.1:1234/v1"),
            patch.object(
                httpx.Client, "get", side_effect=httpx.ConnectError("offline")
            ),
        ):
            with self.assertRaisesRegex(ValueError, "Start the model server") as result:
                request("/models")
            self.assertNotIn("test-private-value", str(result.exception))
