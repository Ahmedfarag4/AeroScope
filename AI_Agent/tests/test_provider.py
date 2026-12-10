from io import BytesIO
import json
import os
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from AI_Agent.agent import TOOLS
from AI_Agent.provider import ChatProvider, ProviderError, ToolCallRejected


@patch.dict(os.environ, {"AEROSCOPE_LLM_BASE_URL": "http://127.0.0.1:6789/v1",
                         "AEROSCOPE_LLM_MODEL": "test-model",
                         "AEROSCOPE_LLM_API_KEY": "test-key"})
class ProviderTests(unittest.TestCase):
    def test_serializes_tools_and_reads_native_tool_calls(self):
        client = ChatProvider()
        message = {"tool_calls": [{"function": {"name": "clarify", "arguments": '{"topic":"scope"}'}}]}
        client.opener = MagicMock()
        response = client.opener.open.return_value.__enter__.return_value
        response.read.return_value = json.dumps({"choices": [{"message": message}]}).encode()
        self.assertEqual(client.complete([{"role": "user", "content": "A question"}], TOOLS), message)
        request = client.opener.open.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(request.full_url, "http://127.0.0.1:6789/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(request.get_header("User-agent"), "AeroScopeAI/1.0")
        self.assertEqual(body["model"], "test-model")
        self.assertEqual(body["tools"], TOOLS)

    def test_provider_http_error_uses_a_safe_message(self):
        client = ChatProvider()
        client.opener = MagicMock()
        client.opener.open.side_effect = HTTPError(client.url, 401, "private upstream error", {}, None)
        with self.assertRaisesRegex(ProviderError, "rejected the API key"):
            client.complete([], TOOLS)

    def test_native_validation_error_is_reported_without_echoing_arguments(self):
        client = ChatProvider()
        client.opener = MagicMock()
        payload = b'{"error":{"code":"tool_use_failed","failed_generation":"discarded"}}'
        client.opener.open.side_effect = HTTPError(client.url, 400, "Bad Request", {}, BytesIO(payload))
        with self.assertRaisesRegex(ToolCallRejected, "^The provider rejected the model's tool call[.]$"):
            client.complete([], TOOLS)
