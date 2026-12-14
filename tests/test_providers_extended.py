"""Essential tests for provider functionality."""

import json
import os
from unittest.mock import Mock, patch, MagicMock
import pytest

from promptheus.providers import (
    LLMProvider,
    GeminiProvider,
    AnthropicProvider,
    OpenAIProvider,
    GroqProvider,
    QwenProvider,
    GLMProvider,
    OpenRouterProvider,
    CompatibleChatProvider,
    get_provider,
    _parse_question_payload,
    _append_json_instruction,
    _build_chat_messages,
    _coerce_message_content,
)
from promptheus.config import Config


class MockProvider(LLMProvider):
    """Mock provider for testing purposes."""
    
    def generate_questions(self, initial_prompt: str, system_instruction: str):
        # Not used in these tests but required for abstract base class
        return None
    
    def get_available_models(self):
        return ["test-model"]
    
    def _generate_text(self, prompt: str, system_instruction: str, json_mode: bool = False, max_tokens=None):
        return "Mocked response from provider"


def test_abstract_base_class():
    """Test that LLMProvider can't be instantiated without implementing abstract methods."""
    with pytest.raises(TypeError, match="abstract methods"):
        LLMProvider()


def test_parse_question_payload_valid():
    """Test parsing of valid JSON question payload."""
    valid_json = '{"task_type": "generation", "questions": [{"question": "Test?"}]}'
    result = _parse_question_payload("TestProvider", valid_json)
    
    assert result == {"task_type": "generation", "questions": [{"question": "Test?"}]}


def test_parse_question_payload_invalid_json():
    """Test parsing of invalid JSON."""
    invalid_json = "not json at all"
    result = _parse_question_payload("TestProvider", invalid_json)
    
    assert result is None


def test_parse_question_payload_missing_task_type():
    """Test parsing of JSON without task_type."""
    json_without_task_type = '{"questions": [{"question": "Test?"}]}'
    result = _parse_question_payload("TestProvider", json_without_task_type)
    
    assert result is None


def test_parse_question_payload_adds_empty_questions():
    """Test that missing questions field gets added."""
    json_without_questions = '{"task_type": "analysis"}'
    result = _parse_question_payload("TestProvider", json_without_questions)
    
    assert result == {"task_type": "analysis", "questions": []}


def test_append_json_instruction():
    """Test appending JSON instruction to prompts."""
    result = _append_json_instruction("Hello world")
    expected_suffix = (
        "Respond ONLY with a valid JSON object using double-quoted keys. "
        "Include the fields specified in the instructions (for example, task_type and questions). "
        "Do not wrap the JSON in markdown code fences or add commentary."
    )
    
    assert result.endswith(expected_suffix)


def test_append_json_instruction_idempotent():
    """Test that appending JSON instruction is idempotent."""
    prompt = "Hello world"
    first_result = _append_json_instruction(prompt)
    second_result = _append_json_instruction(first_result)
    
    assert first_result == second_result


def test_build_chat_messages():
    """Test building chat messages from system instruction and prompt."""
    messages = _build_chat_messages("system", "user prompt")
    
    assert len(messages) == 2
    assert messages[0] == {"role": "system", "content": "system"}
    assert messages[1] == {"role": "user", "content": "user prompt"}


def test_build_chat_messages_no_system():
    """Test building chat messages with no system instruction."""
    messages = _build_chat_messages("", "user prompt")
    
    assert len(messages) == 1
    assert messages[0] == {"role": "user", "content": "user prompt"}


def test_coerce_message_content_string():
    """Test coercing message content from string."""
    result = _coerce_message_content("hello world")
    assert result == "hello world"


def test_coerce_message_content_list():
    """Test coercing message content from list."""
    content_list = [{"text": "hello"}, {"content": "world"}]
    result = _coerce_message_content(content_list)
    assert result == "helloworld"


def test_coerce_message_content_with_attr():
    """Test coercing message content from object with text attribute."""
    mock_obj = Mock()
    mock_obj.text = "hello from object"
    result = _coerce_message_content(mock_obj)
    assert result == "hello from object"


def test_provider_factory_google(monkeypatch):
    """Test provider factory function for Google (Gemini models)."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    sample_models = {
        "providers": {
            "google": {
                "default_model": "gemini-pro",
                "models": ["gemini-pro", "gemini-1.5-pro"],
                "api_key_env": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
                "api_key_prefixes": ["AIza", "AQ."],
            }
        },
        "provider_aliases": {"gemini": "google"},
    }
    monkeypatch.setattr("promptheus.config.Config.load_provider_config", lambda self: sample_models)
    
    config = Config()
    config.set_provider("google")
    
    provider = get_provider("google", config, "gemini-pro")
    
    assert isinstance(provider, GeminiProvider)
    assert provider.model_name == "gemini-pro"


def test_provider_factory_openai(monkeypatch):
    """Test provider factory function for OpenAI."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    
    sample_models = {
        "providers": {
            "openai": {
                "default_model": "gpt-4o",
                "models": ["gpt-4o", "gpt-4o-mini"],
                "api_key_env": "OPENAI_API_KEY",
                "api_key_prefixes": ["sk-"],
            }
        },
        "provider_aliases": {"openai": "OpenAI"},
    }
    monkeypatch.setattr("promptheus.config.Config.load_provider_config", lambda self: sample_models)
    
    config = Config()
    config.set_provider("openai")
    
    provider = get_provider("openai", config, "gpt-4o-mini")
    
    assert isinstance(provider, OpenAIProvider)
    assert provider.model_name == "gpt-4o-mini"


def test_provider_factory_unknown():
    """Test provider factory function with unknown provider."""
    config = Mock()
    
    with pytest.raises(ValueError, match="Unknown provider: unknown"):
        get_provider("unknown", config)


def test_format_refinement_payload():
    """Test formatting of refinement payload."""
    # Since _format_refinement_payload is a concrete method that doesn't use abstract methods,
    # we can test it by creating a mock provider that implements abstract methods
    provider = MockProvider()
    
    payload = provider._format_refinement_payload(
        "Initial prompt",
        {"audience": "developers", "tone": "professional"},
        {"audience": "Who is the audience?", "tone": "What tone to use?"}
    )
    
    assert "Initial Prompt: Initial prompt" in payload
    assert "Who is the audience?: developers" in payload
    assert "What tone to use?: professional" in payload
    assert "Please generate a refined, optimized prompt" in payload


def test_format_tweak_payload():
    """Test formatting of tweak payload."""
    # Use the mock provider to test the concrete method
    provider = MockProvider()

    payload = provider._format_tweak_payload(
        "Current prompt",
        "Make it more formal"
    )

    assert "<<<CURRENT_PROMPT>>>" in payload
    assert "Current prompt" in payload
    assert "<<<END_CURRENT_PROMPT>>>" in payload
    assert "<<<TWEAK_REQUEST>>>" in payload
    assert "Make it more formal" in payload
    assert "<<<END_TWEAK_REQUEST>>>" in payload
    assert "Now return the tweaked prompt:" in payload


def test_format_tweak_payload_adds_guards_and_delimiters():
    """Tweak payload should include delimiters and preservation instructions."""
    provider = MockProvider()

    payload = provider._format_tweak_payload(
        "Line one\n- Bullet\nLine two",
        "Keep format, change tone"
    )

    assert "Preserve all line breaks" in payload
    assert "Keep length within ±10%" in payload
    assert "<<<CURRENT_PROMPT>>>" in payload
    assert "<<<END_CURRENT_PROMPT>>>" in payload
    assert "<<<TWEAK_REQUEST>>>" in payload
    assert "<<<END_TWEAK_REQUEST>>>" in payload


def test_refine_from_answers():
    """Test refining prompt from answers."""
    provider = MockProvider()
    # Mock the _generate_text method to return a specific value
    with patch.object(provider, '_generate_text', return_value="refined prompt") as mock_gen:
        result = provider.refine_from_answers(
            "initial",
            {"audience": "developers"},
            {"audience": "Who is the audience?"},
            "system instruction"
        )
        
        assert result == "refined prompt"
        mock_gen.assert_called_once()
        # Check that the call includes the formatted payload
        call_args = mock_gen.call_args
        assert "initial" in call_args[0][0]  # first argument is the prompt
        assert "Who is the audience?: developers" in call_args[0][0]


def test_tweak_prompt():
    """Test tweaking prompt with instruction."""
    provider = MockProvider()
    with patch.object(provider, '_generate_text', return_value="tweaked prompt") as mock_gen:
        result = provider.tweak_prompt(
            "current prompt",
            "Make it shorter",
            "system instruction"
        )
        
        assert result == "tweaked prompt"
        mock_gen.assert_called_once()
        call_args = mock_gen.call_args
        assert "current prompt" in call_args[0][0]
        assert "Make it shorter" in call_args[0][0]


def test_light_refine():
    """Test light refinement functionality."""
    provider = MockProvider()
    with patch.object(provider, '_generate_text', return_value="light refined prompt") as mock_gen:
        result = provider.light_refine("initial prompt", "system instruction")

        assert result == "light refined prompt"
        mock_gen.assert_called_once()


# ========================
# OpenAI-Compatible Provider Utility Tests
# ========================

def test_coerce_message_content_various_types():
    """Test _coerce_message_content handles various input types."""
    from promptheus.providers import _coerce_message_content

    # Test empty list
    result = _coerce_message_content([])
    assert result == ""

    # Test mixed types in list
    content_list = [{"text": "hello"}, "world", {"type": "text", "content": "test"}]
    result = _coerce_message_content(content_list)
    assert result == "hellotest"

    # Test None input
    result = _coerce_message_content(None)
    assert result == ""

    # Test numeric input
    result = _coerce_message_content(123)
    assert result == "123"


# ========================
# OpenRouter Provider Tests
# ========================


def _make_httpx_response(status_code=200, text="", json_data=None):
    """Helper to build a minimal httpx-like response object for OpenRouter tests."""

    class DummyResponse:
        def __init__(self, code, body, data):
            self.status_code = code
            self.text = body
            self._data = data

        def json(self):
            if isinstance(self._data, Exception):
                raise self._data
            return self._data

    return DummyResponse(status_code, text, json_data)


def test_openrouter_text_success(monkeypatch):
    """OpenRouterProvider should return text when API responds with choices."""
    import httpx

    calls = []

    def fake_post(url, headers, json, timeout):
        calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        data = {
            "choices": [
                {"message": {"content": "hello from openrouter"}},
            ]
        }
        return _make_httpx_response(status_code=200, text="", json_data=data)

    monkeypatch.setattr(httpx, "post", fake_post)

    provider = OpenRouterProvider(api_key="test-key", model_name="openrouter/auto")
    result = provider._generate_text("prompt", "system", json_mode=False, max_tokens=32)

    assert result == "hello from openrouter"
    assert len(calls) == 1
    assert calls[0]["json"]["model"] == "openrouter/auto"


def test_openrouter_uses_fallback_model_when_no_providers(monkeypatch):
    """OpenRouterProvider should fall back to OPENROUTER_FALLBACK_MODEL when platform returns 404 with No allowed providers."""
    import httpx

    calls = []

    def fake_post(url, headers, json, timeout):
        calls.append(json["model"])
        if len(calls) == 1:
            # First call: auto-routing model with no allowed providers
            return _make_httpx_response(
                status_code=404,
                text="No allowed providers for this key",
                json_data={"error": "No allowed providers"},
            )
        # Second call: fallback model succeeds
        data = {
            "choices": [
                {"message": {"content": "fallback response"}},
            ]
        }
        return _make_httpx_response(status_code=200, text="", json_data=data)

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setenv("OPENROUTER_FALLBACK_MODEL", "fallback/model")

    provider = OpenRouterProvider(api_key="test-key", model_name="openrouter/auto")
    result = provider._generate_text("prompt", "system", json_mode=False, max_tokens=16)

    assert result == "fallback response"
    # First call should use openrouter/auto, second the fallback
    assert calls == ["openrouter/auto", "fallback/model"]


def test_openrouter_non_200_raises_provider_error(monkeypatch):
    """Non-200 responses should raise ProviderAPIError with sanitized message."""
    import httpx
    from promptheus.exceptions import ProviderAPIError

    def fake_post(url, headers, json, timeout):
        return _make_httpx_response(status_code=500, text="Internal server error", json_data={})

    monkeypatch.setattr(httpx, "post", fake_post)

    provider = OpenRouterProvider(api_key="test-key", model_name="openrouter/auto")

    with pytest.raises(ProviderAPIError) as excinfo:
        provider._generate_text("prompt", "system")

    message = str(excinfo.value)
    assert "API call failed" in message
    assert "Status 500" in message


def test_openrouter_invalid_json_raises_provider_error(monkeypatch):
    """Invalid JSON from OpenRouter should raise ProviderAPIError."""
    import httpx
    from promptheus.exceptions import ProviderAPIError

    def fake_post(url, headers, json, timeout):
        # json() raises ValueError to simulate invalid JSON
        return _make_httpx_response(status_code=200, text="not-json", json_data=ValueError("invalid json"))

    monkeypatch.setattr(httpx, "post", fake_post)

    provider = OpenRouterProvider(api_key="test-key", model_name="openrouter/auto")

    with pytest.raises(ProviderAPIError) as excinfo:
        provider._generate_text("prompt", "system")

    assert "Invalid JSON response from OpenRouter" in str(excinfo.value)


def test_openrouter_missing_choices_raises_provider_error(monkeypatch):
    """Responses without choices should raise ProviderAPIError."""
    import httpx
    from promptheus.exceptions import ProviderAPIError

    def fake_post(url, headers, json, timeout):
        # No 'choices' key
        return _make_httpx_response(status_code=200, text="", json_data={"object": "chat.completion"})

    monkeypatch.setattr(httpx, "post", fake_post)

    provider = OpenRouterProvider(api_key="test-key", model_name="openrouter/auto")

    with pytest.raises(ProviderAPIError) as excinfo:
        provider._generate_text("prompt", "system")

    assert "OpenRouter response missing choices" in str(excinfo.value)


def test_openrouter_missing_text_raises_provider_error(monkeypatch):
    """Responses with empty message content should raise ProviderAPIError."""
    import httpx
    from promptheus.exceptions import ProviderAPIError

    def fake_post(url, headers, json, timeout):
        data = {"choices": [{"message": {"content": ""}}]}
        return _make_httpx_response(status_code=200, text="", json_data=data)

    monkeypatch.setattr(httpx, "post", fake_post)

    provider = OpenRouterProvider(api_key="test-key", model_name="openrouter/auto")

    with pytest.raises(ProviderAPIError) as excinfo:
        provider._generate_text("prompt", "system")

    assert "OpenRouter response missing text output" in str(excinfo.value)


def test_openrouter_error_payload_raises_provider_error(monkeypatch):
    """JSON responses with an error field should raise ProviderAPIError."""
    import httpx
    from promptheus.exceptions import ProviderAPIError

    def fake_post(url, headers, json, timeout):
        data = {"error": "simulated platform error"}
        return _make_httpx_response(status_code=200, text="", json_data=data)

    monkeypatch.setattr(httpx, "post", fake_post)

    provider = OpenRouterProvider(api_key="test-key", model_name="openrouter/auto")

    with pytest.raises(ProviderAPIError) as excinfo:
        provider._generate_text("prompt", "system")

    message = str(excinfo.value)
    assert "API call failed" in message
    assert "simulated platform error" in message


def test_openrouter_available_models_auto_only():
    """get_available_models should return the curated auto-routing model list."""
    provider = OpenRouterProvider(api_key="test-key", model_name="openrouter/auto")
    models = provider.get_available_models()

    assert models == ["openrouter/auto"]


# --------------------------------------------------------------------------- #
# Structured question output and current-model response shapes
# --------------------------------------------------------------------------- #
from types import SimpleNamespace

from promptheus.exceptions import ProviderAPIError
from promptheus.providers import QUESTION_SCHEMA

_QUESTION_JSON = '{"task_type": "generation", "questions": []}'


class _BadRequest(Exception):
    """Stand-in for an SDK 400 error."""

    status_code = 400


def _anthropic_response(content, stop_reason="end_turn"):
    return SimpleNamespace(
        content=content,
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=1, output_tokens=1),
    )


def _mock_anthropic_stream(provider, *results):
    """Point provider.client.messages.stream at canned results (responses or exceptions)."""
    provider.client = Mock()
    outcomes = list(results)

    def fake_stream(**kwargs):
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        manager = MagicMock()
        manager.__enter__.return_value.get_final_message.return_value = outcome
        return manager

    provider.client.messages.stream.side_effect = fake_stream
    return provider.client.messages.stream


def test_anthropic_skips_thinking_blocks():
    """Text is collected from text blocks even when a thinking block comes first."""
    provider = AnthropicProvider(api_key="test-key")
    _mock_anthropic_stream(
        provider,
        _anthropic_response(
            [
                SimpleNamespace(type="thinking", thinking=""),
                SimpleNamespace(type="text", text="refined "),
                SimpleNamespace(type="text", text="prompt"),
            ]
        ),
    )

    assert provider._generate_text("prompt", "system") == "refined prompt"


def test_anthropic_refusal_raises_provider_error():
    provider = AnthropicProvider(api_key="test-key")
    _mock_anthropic_stream(provider, _anthropic_response([], stop_reason="refusal"))

    with pytest.raises(ProviderAPIError, match="refusal"):
        provider._generate_text("prompt", "system")


def test_anthropic_questions_use_output_config_schema():
    provider = AnthropicProvider(api_key="test-key")
    stream = _mock_anthropic_stream(provider, _anthropic_response([SimpleNamespace(type="text", text=_QUESTION_JSON)]))

    result = provider.generate_questions("Write a post", "system")

    assert result == {"task_type": "generation", "questions": []}
    kwargs = stream.call_args.kwargs
    assert kwargs["output_config"] == {"format": {"type": "json_schema", "schema": QUESTION_SCHEMA}}


def test_anthropic_questions_retry_without_schema_on_400():
    """Models or proxies that reject output_config fall back to prompt-only JSON."""
    provider = AnthropicProvider(api_key="test-key")
    stream = _mock_anthropic_stream(
        provider,
        _BadRequest("output_config not supported"),
        _anthropic_response([SimpleNamespace(type="text", text=f"```json\n{_QUESTION_JSON}\n```")]),
    )

    result = provider.generate_questions("Write a post", "system")

    assert result == {"task_type": "generation", "questions": []}
    second_call = stream.call_args_list[1].kwargs
    assert "output_config" not in second_call
    assert provider._question_schema_enabled is False


def test_anthropic_questions_do_not_retry_on_non_400():
    provider = AnthropicProvider(api_key="test-key")
    error = _BadRequest("schema server error")
    error.status_code = 500
    stream = _mock_anthropic_stream(provider, error)

    with pytest.raises(ProviderAPIError):
        provider.generate_questions("Write a post", "system")
    assert stream.call_count == 1


def test_anthropic_questions_do_not_retry_on_unrelated_400():
    """A 400 that is not about the schema (e.g. low credit balance) must not disable it."""
    provider = AnthropicProvider(api_key="test-key")
    stream = _mock_anthropic_stream(provider, _BadRequest("Your credit balance is too low"))

    with pytest.raises(ProviderAPIError):
        provider.generate_questions("Write a post", "system")
    assert stream.call_count == 1
    assert provider._question_schema_enabled is True


def test_anthropic_truncated_reply_raises():
    """Hitting max_tokens with partial text must not be returned as a finished prompt."""
    provider = AnthropicProvider(api_key="test-key")
    _mock_anthropic_stream(
        provider,
        _anthropic_response([SimpleNamespace(type="text", text="half a prom")], stop_reason="max_tokens"),
    )

    with pytest.raises(ProviderAPIError, match="truncated"):
        provider._generate_text("prompt", "system")


def test_anthropic_raises_low_max_tokens_to_floor():
    from promptheus.constants import ANTHROPIC_MIN_MAX_TOKENS

    provider = AnthropicProvider(api_key="test-key")
    stream = _mock_anthropic_stream(provider, _anthropic_response([SimpleNamespace(type="text", text="ok")]))

    provider._generate_text("prompt", "system", max_tokens=4000)
    assert stream.call_args.kwargs["max_tokens"] == ANTHROPIC_MIN_MAX_TOKENS


def _chat_provider(cls, tmp_path, **kwargs):
    provider = cls(api_key="test-key", **kwargs)
    provider._endpoint_cache_path = tmp_path / "endpoint_cache.json"
    provider._endpoint_cache = {provider.model_name: "chat"}
    provider.client = Mock()
    provider.client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=_QUESTION_JSON))],
        usage=None,
    )
    return provider


def test_openai_chat_questions_use_strict_json_schema(tmp_path):
    provider = _chat_provider(OpenAIProvider, tmp_path)

    assert provider.generate_questions("Write a post", "system") == {"task_type": "generation", "questions": []}
    response_format = provider.client.chat.completions.create.call_args.kwargs["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    assert response_format["json_schema"]["schema"] == QUESTION_SCHEMA


def test_openai_chat_questions_fall_back_to_json_object_on_400(tmp_path):
    provider = _chat_provider(QwenProvider, tmp_path)
    ok = provider.client.chat.completions.create.return_value
    provider.client.chat.completions.create.side_effect = [_BadRequest("schema not available for model"), ok]

    assert provider.generate_questions("Write a post", "system") == {"task_type": "generation", "questions": []}
    second_call = provider.client.chat.completions.create.call_args_list[1].kwargs
    assert second_call["response_format"] == {"type": "json_object"}


def test_openai_responses_questions_use_text_format_schema(tmp_path):
    provider = OpenAIProvider(api_key="test-key")
    provider._endpoint_cache_path = tmp_path / "endpoint_cache.json"
    provider._endpoint_cache = {provider.model_name: "responses"}
    provider.client = Mock()
    provider.client.responses.create.return_value = SimpleNamespace(output_text=_QUESTION_JSON, usage=None)

    assert provider.generate_questions("Write a post", "system") == {"task_type": "generation", "questions": []}
    text_format = provider.client.responses.create.call_args.kwargs["text"]["format"]
    assert text_format["type"] == "json_schema"
    assert text_format["schema"] == QUESTION_SCHEMA


def test_glm_questions_use_json_object(tmp_path):
    """Z.ai only documents json_object, so GLM never sends a schema."""
    provider = _chat_provider(GLMProvider, tmp_path)

    provider.generate_questions("Write a post", "system")
    response_format = provider.client.chat.completions.create.call_args.kwargs["response_format"]
    assert response_format == {"type": "json_object"}


def test_gemini_questions_use_response_json_schema():
    provider = GeminiProvider(api_key="AIza-test")
    provider.client = Mock()
    provider.client.models.generate_content.return_value = SimpleNamespace(text=_QUESTION_JSON, usage_metadata=None)

    assert provider.generate_questions("Write a post", "system") == {"task_type": "generation", "questions": []}
    config = provider.client.models.generate_content.call_args.kwargs["config"]
    assert config.response_mime_type == "application/json"
    assert config.response_json_schema == QUESTION_SCHEMA


def test_provider_defaults_match_providers_json():
    """Constructor defaults should not drift from the curated providers.json defaults."""
    from pathlib import Path
    import inspect

    data = json.loads((Path(__file__).parent.parent / "src" / "promptheus" / "providers.json").read_text())
    defaults = {name: info["default_model"] for name, info in data["providers"].items()}
    classes = {
        "anthropic": AnthropicProvider,
        "google": GeminiProvider,
        "openai": OpenAIProvider,
        "groq": GroqProvider,
        "qwen": QwenProvider,
        "glm": GLMProvider,
        "openrouter": OpenRouterProvider,
        "openai-compatible": CompatibleChatProvider,
    }
    for name, cls in classes.items():
        assert inspect.signature(cls.__init__).parameters["model_name"].default == defaults[name], name


def test_anthropic_gateway_keeps_caller_max_tokens():
    """Gateways may serve models with small output caps, so the 16k floor is first-party only."""
    provider = AnthropicProvider(api_key="test-key", base_url="https://api.z.ai/api/anthropic")
    stream = _mock_anthropic_stream(provider, _anthropic_response([SimpleNamespace(type="text", text="ok")]))

    provider._generate_text("prompt", "system", max_tokens=4000)
    assert stream.call_args.kwargs["max_tokens"] == 4000


def test_anthropic_gateway_from_env_keeps_caller_max_tokens(monkeypatch):
    """The SDK reads ANTHROPIC_BASE_URL itself, so the env var must also disable the floor."""
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://gateway.example.com")
    provider = AnthropicProvider(api_key="test-key")
    stream = _mock_anthropic_stream(provider, _anthropic_response([SimpleNamespace(type="text", text="ok")]))

    provider._generate_text("prompt", "system", max_tokens=4000)
    assert stream.call_args.kwargs["max_tokens"] == 4000


def test_schema_retry_survives_endpoint_switch(tmp_path):
    """A schema 400 on Chat makes the provider try Responses; a 404 there must not hide the 400."""

    class _NotFound(Exception):
        status_code = 404

    provider = _chat_provider(OpenAIProvider, tmp_path, base_url="https://llm.internal.example/v1")
    ok = provider.client.chat.completions.create.return_value
    provider.client.chat.completions.create.side_effect = [
        _BadRequest("Unsupported parameter: response_format.json_schema"),
        ok,
    ]
    provider.client.responses.create.side_effect = _NotFound("404 page not found")

    assert provider.generate_questions("Write a post", "system") == {"task_type": "generation", "questions": []}
    last_call = provider.client.chat.completions.create.call_args.kwargs
    assert last_call["response_format"] == {"type": "json_object"}


def test_anthropic_lookalike_gateway_host_is_not_first_party():
    """Only the exact api.anthropic.com host gets the 16k floor."""
    provider = AnthropicProvider(api_key="test-key", base_url="https://api.anthropic.com.gateway.example")
    assert provider._min_max_tokens == 0
    assert AnthropicProvider(api_key="test-key")._min_max_tokens == 16000


def _subscription_connection():
    settings = {
        "PROMPTHEUS_PROVIDER": "openai-compatible",
        "OPENAI_COMPATIBLE_PRESET": "tollfree",
        "TOLLFREE_API_KEY": "test-key",
        "TOLLFREE_MODEL": "claude/sonnet-5-5",
    }
    with patch.dict(os.environ, settings, clear=True):
        return get_provider("openai-compatible", Config())


def _tollfree_provider(tmp_path):
    provider = _subscription_connection()
    provider._endpoint_cache_path = tmp_path / "endpoint_cache.json"
    provider._endpoint_cache = {}
    provider.client = Mock()
    provider.client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=_QUESTION_JSON))],
        usage=None,
    )
    return provider


def test_tollfree_defaults_to_local_service():
    provider = _subscription_connection()
    assert str(provider.client.base_url).rstrip("/") == "http://127.0.0.1:8096/v1"
    assert provider.client.timeout == 390


def test_tollfree_uses_chat_only_with_json_schema_and_token_floor(tmp_path):
    """tollfree serves only Chat Completions and rejects json_object, so never try Responses."""
    from promptheus.constants import ANTHROPIC_MIN_MAX_TOKENS

    provider = _tollfree_provider(tmp_path)

    assert provider.generate_questions("Write a post", "system") == {"task_type": "generation", "questions": []}
    provider.client.responses.create.assert_not_called()
    kwargs = provider.client.chat.completions.create.call_args.kwargs
    assert kwargs["model"] == "claude/sonnet-5-5"
    assert kwargs["response_format"]["type"] == "json_schema"
    assert kwargs["max_tokens"] == ANTHROPIC_MIN_MAX_TOKENS


def test_tollfree_error_does_not_switch_to_responses(tmp_path):
    provider = _tollfree_provider(tmp_path)
    provider.client.chat.completions.create.side_effect = _BadRequest("max_tokens: must be a positive integer")

    with pytest.raises(ProviderAPIError):
        provider._generate_text("prompt", "system")
    provider.client.responses.create.assert_not_called()


def test_tollfree_rejects_truncated_completion(tmp_path):
    provider = _tollfree_provider(tmp_path)
    create = provider.client.chat.completions.create
    choice = create.return_value.choices[0]
    choice.finish_reason = "length"
    choice.message.content = "A plausible but incomplete prompt"

    with pytest.raises(ProviderAPIError, match="truncated"):
        provider.light_refine("Write a post", "system")
    create.assert_called_once()
    provider.client.responses.create.assert_not_called()


@pytest.mark.parametrize("preset", ["custom", "tollfree", "typo"])
def test_compatible_factory_never_borrows_another_key(monkeypatch, preset):
    monkeypatch.setenv("PROMPTHEUS_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    monkeypatch.setenv("OPENAI_COMPATIBLE_PRESET", preset)
    monkeypatch.setenv("TOLLFREE_API_KEY", "preset-test")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "custom-test")
    if preset != "typo":
        monkeypatch.delenv("TOLLFREE_API_KEY" if preset == "tollfree" else "OPENAI_COMPATIBLE_API_KEY")

    with patch("openai.OpenAI") as client:
        with pytest.raises(ValueError, match="No API key|OPENAI_COMPATIBLE_PRESET"):
            get_provider("openai-compatible", Config(), "codex/custom")
        client.assert_not_called()


def test_compatible_custom_chat_and_native_openai_are_separate(monkeypatch):
    monkeypatch.setenv("PROMPTHEUS_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "native-test")
    monkeypatch.setenv("OPENAI_ORG_ID", "native-org")
    monkeypatch.setenv("OPENAI_PROJECT_ID", "native-project")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://native.example/v1")
    monkeypatch.setenv("OPENAI_COMPATIBLE_PRESET", "custom")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "custom-test")
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "https://custom.example/v1")
    monkeypatch.setenv("OPENAI_COMPATIBLE_MODEL", "local/chat")
    config = Config()
    config.set_model("native-model")
    provider = get_provider("openai-compatible", config)
    assert type(provider) is CompatibleChatProvider
    assert provider.client.api_key == "custom-test"
    assert str(provider.client.base_url).rstrip("/") == "https://custom.example/v1"
    assert provider.client.organization is None and provider.client.project is None
    assert provider.client.timeout != 390
    assert provider.model_name == "local/chat"
    provider.client = Mock()
    provider.client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="result"))]
    )
    assert provider.light_refine("prompt", "system") == "result"
    provider.client.responses.create.assert_not_called()
    assert provider.client.chat.completions.create.call_args.kwargs["max_tokens"] < 16000
    native = get_provider("openai", config)
    assert native.client.api_key == "native-test"
    assert native.model_name == "native-model"
    assert str(native.client.base_url).rstrip("/") == "https://native.example/v1"


@pytest.mark.parametrize("url", ["", "   ", "file:///tmp/path", "https://user@example.test", "http://host:bad"])
def test_custom_endpoint_requires_its_own_valid_url(monkeypatch, url):
    monkeypatch.setenv("OPENAI_COMPATIBLE_PRESET", "custom")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "custom-test")
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", url)
    monkeypatch.setenv("OPENAI_BASE_URL", "https://native.example/v1")
    with patch("openai.OpenAI") as client:
        with pytest.raises(ValueError, match="OPENAI_COMPATIBLE_BASE_URL"):
            get_provider("openai-compatible", Config(), "local/chat")
        client.assert_not_called()


def test_provider_factory_tollfree(monkeypatch):
    monkeypatch.setenv("PROMPTHEUS_PROVIDER", "openai-compatible")
    monkeypatch.setenv("OPENAI_COMPATIBLE_PRESET", "tollfree")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "other-test")
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "https://custom.example/v1")
    monkeypatch.setenv("TOLLFREE_API_KEY", "preset-test")
    monkeypatch.delenv("TOLLFREE_BASE_URL", raising=False)
    monkeypatch.setenv("TOLLFREE_MODEL", "codex/gpt-5.6-luna")
    config = Config()
    config.set_provider("openai-compatible")
    provider = get_provider("openai-compatible", config)
    assert type(provider) is CompatibleChatProvider
    assert provider.model_name == "codex/gpt-5.6-luna"
    assert provider.client.api_key == "preset-test"
    assert str(provider.client.base_url).rstrip("/") == "http://127.0.0.1:8096/v1"
    with pytest.raises(ValueError, match="model ID"):
        get_provider("openai-compatible", config, "fast")


def test_tollfree_client_does_not_retry_and_outlasts_tollfree_deadline():
    """An SDK retry re-runs the whole generation on the subscription."""
    provider = _subscription_connection()
    assert provider.client.max_retries == 0
    assert provider.client.timeout > 360


def test_tollfree_schema_rejection_is_not_retried_as_json_object(tmp_path):
    """tollfree rejects json_object, so a schema 400 must surface instead of downgrading."""
    provider = _tollfree_provider(tmp_path)
    provider.client.chat.completions.create.side_effect = _BadRequest("response_format: invalid JSON schema")

    with pytest.raises(ProviderAPIError):
        provider.generate_questions("Write a post", "system")
    assert provider.client.chat.completions.create.call_count == 1
    assert provider._question_schema_enabled is True


def test_compatible_model_listing_uses_selected_profile(monkeypatch):
    from promptheus.commands.providers import get_models_data, get_validation_data

    monkeypatch.setenv("OPENAI_COMPATIBLE_PRESET", "custom")
    monkeypatch.setenv("OPENAI_COMPATIBLE_MODEL", "my-private-model")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "test-key")
    monkeypatch.delenv("OPENAI_COMPATIBLE_BASE_URL", raising=False)
    name = "openai-compatible"
    assert not get_validation_data(Config(), [name])[name]["configured"]
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "https://example.test/v1")
    assert get_validation_data(Config(), [name])[name]["configured"]
    assert [m["id"] for m in get_models_data(Config(), [name])[name]["models"]] == ["my-private-model"]

    monkeypatch.setenv("OPENAI_COMPATIBLE_PRESET", "tollfree")
    monkeypatch.setenv("TOLLFREE_MODEL", "codex/custom")
    models = [m["id"] for m in get_models_data(Config(), [name])[name]["models"]]
    assert models[0] == "codex/custom"
    assert "claude/sonnet-5-5" in models
    assert "my-private-model" not in models


def test_web_tollfree_models_keep_configured_model_and_tiers(monkeypatch):
    """Load All Models must not drop a TOLLFREE_MODEL outside the registry, or the UI switches model."""
    from fastapi.testclient import TestClient
    from promptheus.web.server import app

    monkeypatch.setenv("PROMPTHEUS_PROVIDER", "openai-compatible")
    monkeypatch.setenv("OPENAI_COMPATIBLE_PRESET", "tollfree")
    monkeypatch.setenv("TOLLFREE_API_KEY", "test-key")
    monkeypatch.setenv("TOLLFREE_MODEL", "claude/custom-model")

    body = TestClient(app).get("/api/providers/openai-compatible/models", params={"fetch_all": True}).json()
    assert body["current_model"] == "claude/custom-model"
    assert body["models"][0] == "claude/custom-model"
    assert body["tiers"]["balanced"] == "claude/sonnet-5-5"


@pytest.mark.parametrize(
    "model, expected",
    [
        ("codex/gpt-5.6-luna", "codex/gpt-5.6-luna"),
        (None, "codex/custom"),
        ("__load_all__", "codex/custom"),
    ],
)
def test_web_tollfree_tweak_preserves_subscription(monkeypatch, model, expected):
    from fastapi.testclient import TestClient
    from promptheus.web.server import app

    monkeypatch.setenv("OPENAI_COMPATIBLE_PRESET", "tollfree")
    monkeypatch.setenv("TOLLFREE_API_KEY", "test-key")
    monkeypatch.setenv("TOLLFREE_MODEL", "codex/custom")
    payload = {"provider": "openai-compatible", "current_prompt": "Draft a letter", "tweak_instruction": "Make it formal"}
    if model:
        payload["model"] = model
    with patch.object(CompatibleChatProvider, "tweak_prompt", autospec=True, return_value="Draft a formal letter") as tweak:
        result = TestClient(app).post("/api/prompt/tweak", json=payload)
    assert result.json()["success"]
    assert tweak.call_args.args[0].model_name == expected


def test_web_tollfree_switch_and_preflight_keep_subscription(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from promptheus.web.server import app

    env_path = tmp_path / ".env"
    env_path.write_text("TOLLFREE_MODEL=codex/custom\n")
    monkeypatch.setattr("promptheus.config.find_and_load_dotenv", lambda: env_path)
    client = TestClient(app)
    settings = {
        "PROMPTHEUS_PROVIDER": "openai",
        "OPENAI_COMPATIBLE_PRESET": "tollfree",
        "TOLLFREE_API_KEY": "test-key",
        "TOLLFREE_MODEL": "codex/custom",
    }
    with patch.dict(os.environ, settings, clear=True):
        with patch.object(CompatibleChatProvider, "light_refine", autospec=True, return_value="OK") as refine:
            results = client.get("/api/providers/preflight").json()
        assert next(r for r in results if r["provider_id"] == "openai-compatible")["model_used"] == "codex/custom"
        assert refine.call_args.args[0].model_name == "codex/custom"

        assert client.post("/api/providers/select", json={"provider_id": "openai-compatible"}).status_code == 200
        assert os.environ["TOLLFREE_MODEL"] == "codex/custom"
        assert "TOLLFREE_MODEL=codex/custom" in env_path.read_text()
        assert client.get("/api/providers/openai-compatible/models").json()["current_model"] == "codex/custom"


        response = client.post("/api/providers/select-model", json={
            "provider_id": "openai-compatible", "model": "codex/gpt-5.6-luna"
        })
        assert response.status_code == 200
        assert os.environ["TOLLFREE_MODEL"] == "codex/gpt-5.6-luna"
        assert "PROMPTHEUS_MODEL" not in os.environ
        assert "OPENAI_COMPATIBLE_MODEL" not in os.environ


@pytest.mark.parametrize("cls", [CompatibleChatProvider, GroqProvider])
def test_missing_key_is_rejected_instead_of_borrowing_openai_key(monkeypatch, cls):
    """The OpenAI SDK fills in OPENAI_API_KEY for api_key=None, which would send it to another service."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-key")

    with pytest.raises(ValueError, match="No API key"):
        cls(api_key=None, base_url="https://example.test/v1", model_name="test-model")


def test_preset_name_cannot_select_a_provider(monkeypatch):
    monkeypatch.setenv("PROMPTHEUS_PROVIDER", "tollfree")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-native-test")
    monkeypatch.setenv("TOLLFREE_API_KEY", "preset")
    monkeypatch.setenv("TOLLFREE_MODEL", "codex/test")
    config = Config()
    assert not config.validate()
    assert "OPENAI_COMPATIBLE_PRESET" in " ".join(config.consume_error_messages())
    with pytest.raises(ValueError, match="Unknown provider"):
        config.set_provider("tollfree")


def test_old_provider_cannot_override_custom_preset(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from promptheus.web.server import app

    path = tmp_path / ".env"
    path.write_text("PROMPTHEUS_PROVIDER=tollfree\nOPENAI_COMPATIBLE_PRESET=custom\n")
    monkeypatch.setattr("promptheus.config.find_and_load_dotenv", lambda: path)
    settings = {
        "PROMPTHEUS_PROVIDER": "tollfree",
        "OPENAI_COMPATIBLE_PRESET": "custom",
        "OPENAI_COMPATIBLE_MODEL": "local/chat",
        "OPENAI_COMPATIBLE_BASE_URL": "https://example.test/v1",
        "OPENAI_COMPATIBLE_API_KEY": "custom",
        "TOLLFREE_MODEL": "codex/custom",
        "TOLLFREE_API_KEY": "preset",
    }
    with patch.dict(os.environ, settings, clear=True):
        config = Config()
        config.set_provider("openai-compatible")
        provider = get_provider("openai-compatible", config)
        assert provider.model_name == "local/chat"
        assert provider.client.api_key == "custom"
        client = TestClient(app)
        for provider in ("openai", "openai-compatible"):
            assert client.post("/api/providers/select", json={"provider_id": provider}).status_code == 200
        assert Config().get_model() == "local/chat"
        assert Config().get_provider_config()["api_key"] == "custom"
        assert "OPENAI_COMPATIBLE_PRESET=custom" in path.read_text()


def test_web_compatible_blank_key_keeps_shell_credentials_out_of_dotenv(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from promptheus.web.server import app

    path = tmp_path / ".env"
    original = "OPENAI_COMPATIBLE_BASE_URL=https://saved.example/v1\nOPENAI_COMPATIBLE_API_KEY=${SAVED_KEY}\n"
    path.write_text(original)
    monkeypatch.setattr("promptheus.web.api.settings_router.find_and_load_dotenv", lambda: path)
    settings = {"OPENAI_COMPATIBLE_BASE_URL": "https://shell.example/v1", "OPENAI_COMPATIBLE_API_KEY": "shell-only"}
    with patch.dict(os.environ, settings, clear=True):
        result = TestClient(app).post("/api/settings/compatible", json={
            "preset": "custom", "base_url": "https://shell.example/v1", "api_key": "", "model": "my-model"
        })
        assert result.json()["persistent"] is False
        assert path.read_text() == original


def test_web_compatible_settings_keep_profiles_separate(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from promptheus.web.api import settings_router
    from promptheus.web.server import app

    path = tmp_path / ".env"
    path.write_text("OPENAI_MODEL=native\n")
    monkeypatch.setattr(settings_router, "find_and_load_dotenv", lambda: path)
    client = TestClient(app)
    custom = dict(preset="custom", base_url="https://example.test/v1", model="local/chat", api_key="custom-test")
    subscription = dict(preset="tollfree", model="codex/gpt-5.6-luna", api_key="subscription-test")

    with patch.dict(os.environ, {"OPENAI_API_KEY": "native-test"}, clear=True):
        settings = client.get("/api/settings").json()
        choices = next(s["options"] for s in settings["settings"] if s["key"] == "PROMPTHEUS_PROVIDER")
        assert "openai-compatible" in choices and "tollfree" not in choices
        assert client.post("/api/settings/compatible", json=custom).status_code == 200
        revision = client.get("/api/providers").json()["connection_revision"]
        assert client.post("/api/settings/compatible", json=subscription).status_code == 200
        # An older tab must not send its prompt to a newly selected endpoint.
        with patch("openai.OpenAI") as sdk:
            stale = client.post("/api/prompt/tweak", params={"connection_revision": revision}, json={
                "provider": "openai-compatible", "model": "local/chat",
                "current_prompt": "test", "tweak_instruction": "shorten",
            })
            assert stale.status_code == 409
            sdk.assert_not_called()
        assert os.environ["OPENAI_API_KEY"] == "native-test"
        assert os.environ["OPENAI_COMPATIBLE_API_KEY"] == "custom-test"
        assert os.environ["TOLLFREE_API_KEY"] == "subscription-test"
        assert "OPENAI_MODEL=native" in path.read_text()
        assert Config().get_model() == "codex/gpt-5.6-luna"
        settings = client.get("/api/settings").json()["compatible"]
        assert settings["preset"] == "tollfree"
        assert "subscription-test" not in str(settings) and "custom-test" not in str(settings)
        assert settings["profiles"]["custom"]["model"] == "local/chat"

        custom["api_key"] = ""
        changed = dict(custom, base_url="https://other.example/v1")
        assert client.post("/api/settings/compatible", json=changed).status_code == 400
        assert Config().get_model() == "codex/gpt-5.6-luna"
        assert client.post("/api/settings/compatible", json=custom).status_code == 200
        assert Config().get_model() == "local/chat"


def test_web_compatible_validation_does_not_change_active_settings(monkeypatch):
    from fastapi.testclient import TestClient
    from promptheus.web.server import app

    monkeypatch.setenv("PROMPTHEUS_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_COMPATIBLE_PRESET", "custom")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "current-test")
    client = TestClient(app)
    payload = dict(provider="openai-compatible", preset="tollfree", api_key="new-test", model="codex/custom")
    with patch.object(CompatibleChatProvider, "get_available_models", autospec=True, return_value=["codex/custom"]) as listing:
        result = client.post("/api/settings/validate", json=payload).json()
        assert result["valid"] and result["models_available"] == ["codex/custom"]
        listing.assert_called_once()
        assert listing.call_args.args[0].client.api_key == "new-test"
        listing.side_effect = RuntimeError("401 unauthorized")
        assert not client.post("/api/settings/validate", json=payload).json()["valid"]
        assert listing.call_count == 2

    payload.update(preset="custom", base_url="https://test.example/v1", model="my-model")
    with patch.object(CompatibleChatProvider, "light_refine", autospec=True, return_value="OK") as ping:
        assert client.post("/api/settings/validate", json=payload).json()["valid"]
        ping.assert_called_once()
        assert ping.call_args.args[0].model_name == "my-model"
        assert ping.call_args.args[0].client.api_key == "new-test"
    assert os.environ["OPENAI_COMPATIBLE_API_KEY"] == "current-test"
    assert Config().provider == "openai"


def test_custom_endpoint_drops_response_format_when_rejected(tmp_path):
    """Some Chat Completions servers reject response_format entirely; the prompt already asks for JSON."""
    provider = CompatibleChatProvider(api_key="test-key", model_name="m", base_url="https://example.test/v1")
    provider._endpoint_cache_path = tmp_path / "endpoint_cache.json"
    provider.client = Mock()
    ok = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=_QUESTION_JSON), finish_reason="stop")],
        usage=None,
    )
    rejected = _BadRequest("response_format is not supported")
    provider.client.chat.completions.create.side_effect = [rejected, rejected, ok]

    assert provider.generate_questions("Write a post", "system") == {"task_type": "generation", "questions": []}
    assert "response_format" not in provider.client.chat.completions.create.call_args_list[2].kwargs
