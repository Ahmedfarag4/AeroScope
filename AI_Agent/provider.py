import json
import logging
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .config import ConfigurationError, event, number, setting


class ProviderError(RuntimeError):
    pass


class ToolCallRejected(ProviderError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ChatProvider:
    """Native function calling through an OpenAI-compatible Chat Completions endpoint."""

    def __init__(self):
        endpoint = setting("AEROSCOPE_LLM_BASE_URL", "https://api.openai.com/v1")
        parsed = urlsplit(endpoint)
        loopback = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        if (not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment
                or (parsed.scheme != "https" and not (parsed.scheme == "http" and loopback))):
            raise ConfigurationError("Use an HTTPS LLM base URL or an HTTP loopback endpoint.")
        self.url = endpoint.rstrip("/") + "/chat/completions"
        self.model = setting("AEROSCOPE_LLM_MODEL")
        self.key = setting("AEROSCOPE_LLM_API_KEY")
        self.timeout = number("AEROSCOPE_LLM_TIMEOUT", 30, 1, 120)
        self.opener = build_opener(NoRedirect)

    def complete(self, messages, tools):
        body = json.dumps({"model": self.model, "messages": messages, "tools": tools,
                           "tool_choice": "auto", "max_completion_tokens": 1800}).encode()
        request = Request(self.url, data=body, headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "AeroScopeAI/1.0",
            "Authorization": "Bearer " + self.key,
        })
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                return json.loads(response.read(1_000_000))["choices"][0]["message"]
        except HTTPError as error:
            event(logging.WARNING, "provider_http_failure", status=error.code)
            status = error.code
            if status == 400:
                try:
                    code = json.loads(error.read(16_384))["error"]["code"]
                except (OSError, ValueError, KeyError, TypeError):
                    code = None
                finally:
                    error.close()
                if code == "tool_use_failed":
                    raise ToolCallRejected("The provider rejected the model's tool call.") from None
            else:
                error.close()
            if status == 401:
                raise ProviderError("The language-model provider rejected the API key. Check the local provider settings.") from None
            if status == 403:
                raise ProviderError("The language-model provider denied access. Check project and model permissions.") from None
            if status == 429:
                raise ProviderError("The language-model provider reached its rate limit. Wait before retrying.") from None
        except (URLError, OSError, ValueError, TypeError, KeyError, IndexError):
            event(logging.WARNING, "provider_response_failure")
        raise ProviderError("The language-model request failed. Check the endpoint, model, credentials, or network.")
