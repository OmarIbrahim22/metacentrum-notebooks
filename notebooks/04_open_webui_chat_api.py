# ---
# jupyter:
#   jupytext:
#     formats: ipynb,py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.5
#   kernelspec:
#     display_name: Python 3.11 (mcnb)
#     language: python
#     name: mcnb
# ---

# %% [markdown]
# # 04 - Open WebUI Chat API Integration
#
# ## Goal
#
# Demonstrate how to interact with the Open WebUI Chat API (e-INFRA CZ AI service) from a Jupyter notebook. This notebook shows authentication, listing available models, and performing chat completions using the OpenAI-compatible API.
#
# **Runtime**: ~1-2 minutes
#
# **Documentation**: https://docs.cerit.io/en/docs/ai-as-a-service/chat-ai

# %% [markdown]
# ## What You Will Learn
#
# - How to authenticate with Open WebUI Chat API
# - How to list available AI models
# - How to send chat completion requests
# - How to handle streaming and non-streaming responses
# - How to manage API errors and rate limits
# - How to get JSON output that follows a schema, and how to use embeddings for semantic search
# - Best practices for prompt engineering in notebooks

# %% [markdown]
# ## Prerequisites
#
# ### Access Requirements
#
# You need:
# - Access to e-INFRA CZ AI services
# - API token for Open WebUI

# %% [markdown]
# ### Where to Get Credentials
#
# 1. Visit the web interface at https://chat.ai.e-infra.cz
# 2. Log in with your e-INFRA credentials
# 3. Navigate to Settings → Account → API keys
# 4. Create (or display) your API key
# 5. Copy the key and store it securely
#
# The web interface lives at `chat.ai.e-infra.cz`; the API used by this notebook is at `llm.ai.e-infra.cz/v1`.

# %% [markdown]
# ### Required Environment Variables
#
# Add these to your `env` file:
#
# ```bash
# EINFRA_AI_BASE_URL=https://llm.ai.e-infra.cz/v1
# EINFRA_AI_TOKEN=your_api_token_here
# EINFRA_AI_MODEL=mini               # optional, see "List Available Models" below
# ```

# %% [markdown]
# ### Installation
#
# ```bash
# pip install -e ".[openwebui]"
# ```
#
# Run once from the repo root, from a terminal (not from inside a notebook cell). On MetaCentrum OnDemand with the standard image, plain `pip install` does not work: follow the README setup (How to Use, On MetaCentrum OnDemand) for each job and use the kernel "Python 3.11 (mcnb)".
#
# **Note**: We use the `openai` package because Open WebUI provides an OpenAI-compatible API.

# %% [markdown]
# ## Setup
#
# Run this cell once. It finds the helper code of this repository, checks that the needed packages are installed, and reads your e-INFRA CZ key from the `env` file. If something is missing, it tells you what to do.

# %%
import importlib.util as _importlib_util
import sys as _sys
from pathlib import Path as _Path

if _importlib_util.find_spec("mcnb") is None:
    # Not installed: add the repo's src/ to sys.path (no install, no restart).
    _start = _Path().resolve()
    _repo_root = next(
        (p for p in [_start, *_start.parents] if (p / "pyproject.toml").exists() or (p / ".git").exists()),
        None,
    )
    for _p in ([_repo_root / "src"] if _repo_root else []) + [_Path("src"), _Path("../src")]:
        if (_p / "mcnb").exists():
            _sys.path.insert(0, str(_p.resolve()))
            break
    if _importlib_util.find_spec("mcnb") is None:
        raise ImportError(
            "Cannot find mcnb, the helper package of this repository.\n"
            "This notebook does not work as a single downloaded file: it needs the whole repository.\n"
            "Download the repository and open the notebook from its notebooks/ folder:\n"
            "  git clone https://github.com/OmarIbrahim22/metacentrum-notebooks.git\n"
            "  (or on GitHub: Code -> Download ZIP)\n"
            "Setup instructions: https://github.com/OmarIbrahim22/metacentrum-notebooks#how-to-use"
        )
    print("✓ mcnb found via sys.path (no install needed)")
else:
    print("✓ mcnb installed")

from mcnb.util import require_deps

require_deps({"python-dotenv": "dotenv", "openai": "openai"}, extra="openwebui")
print("✓ Dependencies available")

from IPython import get_ipython as _get_ipython

_ip = _get_ipython()
if _ip is not None:
    _ip.run_line_magic("load_ext", "autoreload")
    _ip.run_line_magic("autoreload", "2")

import json

import openai
from openai import OpenAI

from mcnb.env import need, optional, mask
from mcnb.util import print_section, fmt_error
print("✓ mcnb imported")

# Your e-INFRA CZ key from the env file
EINFRA_AI_BASE_URL = optional("EINFRA_AI_BASE_URL", "https://llm.ai.e-infra.cz/v1")
EINFRA_AI_TOKEN = need("EINFRA_AI_TOKEN")
# Optional: which model to chat with. If unset, one is picked from the
# list the API returns (see "List Available Models").
EINFRA_AI_MODEL = optional("EINFRA_AI_MODEL")

print(f"✓ e-INFRA CZ key found ({mask(EINFRA_AI_TOKEN)}), model: {EINFRA_AI_MODEL or '(picked from the list below)'}")

# %% [markdown]
# ## Connect to e-INFRA CZ

# %%
print_section("Creating API Client")

try:
    client = OpenAI(
        base_url=EINFRA_AI_BASE_URL,
        api_key=EINFRA_AI_TOKEN,
    )
    
    print("✓ OpenAI client configured successfully")
    print("  (Using OpenAI-compatible API)")
    
except Exception as e:
    print(fmt_error(e, label="create OpenAI client"))
    raise

# %% [markdown]
# ### Answer Helper
#
# Some models are *reasoning* models: they write hidden reasoning before the
# answer, and those tokens count towards `max_tokens`. If the limit is reached
# first, the request succeeds but `message.content` is empty. The demo cells
# therefore use a generous `MAX_TOKENS` and read every answer through
# `get_answer()`, which fails clearly instead of printing an empty reply.

# %%
MAX_TOKENS = 1024  # room for hidden reasoning plus a short answer


def get_answer(response, label):
    """Return the reply text, or raise ValueError explaining why there is none."""
    if not response.choices:
        raise ValueError(f"{label}: the response contains no choices")
    choice = response.choices[0]
    text = choice.message.content
    if not text or not text.strip():
        message = f"{label}: the model returned no text (finish_reason={choice.finish_reason})"
        if choice.finish_reason == "length":
            message += (
                "\n  The token limit was reached before an answer was written. This usually"
                "\n  means a reasoning model spent the whole budget on hidden reasoning."
                "\n  Raise MAX_TOKENS in the Answer Helper cell (e.g. to 4096), re-run it,"
                "\n  then re-run this cell — or set EINFRA_AI_MODEL to a different model."
            )
        raise ValueError(message)
    return text


print(f"✓ get_answer() defined, MAX_TOKENS = {MAX_TOKENS}")

# %% [markdown]
# ## Minimal Working Demo
#
# ### 1. List Available Models

# %%
print_section("Listing Available Models")

try:
    models = client.models.list()
    model_list = list(models)
    
    if model_list:
        print(f"✓ Found {len(model_list)} model(s)\n")
        
        print("Available models:")
        for i, model in enumerate(model_list, 1):
            model_id = model.id
            print(f"  {i:2}. {model_id}")
        
        # Choose the model for the rest of the demo. The list also contains
        # models that cannot chat (embeddings, speech, ...), so the first
        # entry is not a safe default. Unless EINFRA_AI_MODEL is set, send a
        # one-word test message to a few candidates and keep the first that
        # answers.
        model_ids = [m.id for m in model_list]
        _NON_CHAT_HINTS = ("embed", "whisper", "tts", "rerank", "guard")
        chat_candidates = [
            m for m in model_ids if not any(h in m.lower() for h in _NON_CHAT_HINTS)
        ]

        DEFAULT_MODEL = None
        if EINFRA_AI_MODEL:
            DEFAULT_MODEL = EINFRA_AI_MODEL
            if EINFRA_AI_MODEL not in model_ids:
                print(f"\n⚠️  EINFRA_AI_MODEL='{EINFRA_AI_MODEL}' is not in the list above")
                print("   (it may be an alias — the request will show whether it works)")
        else:
            print("\nLooking for a model that answers chat requests...")
            for candidate in chat_candidates[:5]:
                try:
                    client.chat.completions.create(
                        model=candidate,
                        messages=[{"role": "user", "content": "Say OK."}],
                        max_tokens=5,
                    )
                    DEFAULT_MODEL = candidate
                    break
                except (openai.BadRequestError, openai.NotFoundError, openai.PermissionDeniedError) as e:
                    print(f"  - {candidate}: not usable for chat ({type(e).__name__})")

        if DEFAULT_MODEL:
            print(f"\nUsing '{DEFAULT_MODEL}' for this demo")
            print("  (set EINFRA_AI_MODEL in your env file to choose a different one)")
        else:
            print("\n⚠️  No chat-capable model found — set EINFRA_AI_MODEL explicitly")
    else:
        print("⚠️  No models found")
        print("  This may indicate an authentication or permission issue")
        DEFAULT_MODEL = None
        
except openai.AuthenticationError as e:
    print(fmt_error(e, label="list models — authentication"))
    print("  Your API token is invalid or expired. Generate a new one.")
    DEFAULT_MODEL = None
    raise
except openai.APIConnectionError as e:
    print(fmt_error(e, label="list models — connection"))
    print("  Cannot reach the API endpoint. Check EINFRA_AI_BASE_URL and network.")
    DEFAULT_MODEL = None
    raise
except openai.APIError as e:
    print(fmt_error(e, label="list models — API error"))
    DEFAULT_MODEL = None
    raise
except Exception as e:
    print(fmt_error(e, label="list models"))
    print("\nCommon causes:")
    print("  - Invalid API token")
    print("  - Token expired")
    print("  - Network connectivity issues")
    print("  - Wrong base URL")
    DEFAULT_MODEL = None
    raise

# %% [markdown]
# **Choose another model (optional).** Put a name from the list above into `MODEL` and run this cell; the steps below then use it. Run it again with another name to switch. Leave `None` to keep the model chosen above.

# %%
MODEL = None  # e.g. "mini"

if MODEL:
    if MODEL not in model_ids:
        print(f"⚠️  '{MODEL}' is not in the list above, trying it anyway")
    DEFAULT_MODEL = MODEL
print(f"✓ Model for the steps below: {DEFAULT_MODEL}")

# %% [markdown]
# ### 2. Simple Chat Completion

# %%
print_section("Simple Chat Completion")

if DEFAULT_MODEL is None:
    print("⚠️  Skipping - no model available")
else:
    try:
        # Simple test prompt
        messages = [
            {
                "role": "system",
                "content": "You are a helpful assistant running in a Jupyter notebook on MetaCentrum."
            },
            {
                "role": "user",
                "content": "Hello! Can you confirm you're working? Please respond in one short sentence."
            }
        ]
        
        print(f"Sending request to model: {DEFAULT_MODEL}")
        print(f"Prompt: {messages[-1]['content']}\n")
        
        response = client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=messages,
            max_tokens=MAX_TOKENS,
            temperature=0.7,
        )

        answer = get_answer(response, "chat completion")

        print("✓ Chat completion successful!\n")
        print("Response:")
        print("-" * 60)
        print(answer)
        print("-" * 60)

        # Show usage statistics
        if hasattr(response, 'usage') and response.usage:
            print(f"\nToken usage:")
            print(f"  Prompt tokens: {response.usage.prompt_tokens}")
            print(f"  Completion tokens: {response.usage.completion_tokens}")
            print(f"  Total tokens: {response.usage.total_tokens}")

    except ValueError as e:
        print(f"✗ {e}")
    except openai.AuthenticationError as e:
        print(fmt_error(e, label="chat completion — authentication"))
        print("  Your API token is invalid or expired.")
        raise
    except openai.RateLimitError as e:
        print(fmt_error(e, label="chat completion — rate limit"))
        print("  You have exceeded the API rate limit. Wait and retry.")
        raise
    except openai.APIConnectionError as e:
        print(fmt_error(e, label="chat completion — connection"))
        raise
    except openai.APIError as e:
        print(fmt_error(e, label="chat completion — API error"))
        raise
    except Exception as e:
        print(fmt_error(e, label="chat completion"))
        print("\nCommon causes:")
        print("  - Model not available")
        print("  - Rate limit exceeded")
        print("  - Invalid parameters")
        raise

# %% [markdown]
# ### 3. Multi-turn Conversation

# %%
print_section("Multi-turn Conversation")

if DEFAULT_MODEL is None:
    print("⚠️  Skipping - no model available")
else:
    try:
        # Conversation history
        conversation = [
            {
                "role": "system",
                "content": "You are a helpful data science assistant."
            },
            {
                "role": "user",
                "content": "What is the capital of France?"
            }
        ]
        
        # First exchange
        try:
            response1 = client.chat.completions.create(
                model=DEFAULT_MODEL,
                messages=conversation,
                max_tokens=MAX_TOKENS,
            )
        except (openai.APIError, openai.APIConnectionError, openai.RateLimitError) as e:
            print(fmt_error(e, label="multi-turn turn 1"))
            raise
        answer1 = get_answer(response1, "turn 1")

        conversation.append({"role": "assistant", "content": answer1})

        print("Turn 1:")
        print(f"  User: {conversation[1]['content']}")
        print(f"  Assistant: {answer1}\n")

        # Follow-up question
        conversation.append({
            "role": "user",
            "content": "What is its population?"
        })

        try:
            response2 = client.chat.completions.create(
                model=DEFAULT_MODEL,
                messages=conversation,
                max_tokens=MAX_TOKENS,
            )
        except (openai.APIError, openai.APIConnectionError, openai.RateLimitError) as e:
            print(fmt_error(e, label="multi-turn turn 2"))
            raise
        answer2 = get_answer(response2, "turn 2")

        print("Turn 2:")
        print(f"  User: {conversation[-1]['content']}")
        print(f"  Assistant: {answer2}")

        print("\n✓ Multi-turn conversation demonstrated successfully")

    except ValueError as e:
        print(f"✗ {e}")
    except openai.AuthenticationError as e:
        print(fmt_error(e, label="multi-turn conversation — authentication"))
    except openai.RateLimitError as e:
        print(fmt_error(e, label="multi-turn conversation — rate limit"))
    except openai.APIError as e:
        print(fmt_error(e, label="multi-turn conversation — API error"))
    except Exception as e:
        print(fmt_error(e, label="multi-turn conversation"))

# %% [markdown]
# ### 4. Code Generation Example

# %%
print_section("Code Generation Example")

if DEFAULT_MODEL is None:
    print("⚠️  Skipping - no model available")
else:
    try:
        messages = [
            {
                "role": "system",
                "content": "You are a Python programming assistant. Provide clean, commented code."
            },
            {
                "role": "user",
                "content": "Write a Python function to calculate the factorial of a number using recursion. Keep it simple."
            }
        ]
        
        response = client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=messages,
            max_tokens=MAX_TOKENS,
            temperature=0.3,  # Lower temperature for more deterministic code
        )

        code = get_answer(response, "code generation")

        print("✓ Code generated successfully\n")
        print("Generated code:")
        print("=" * 60)
        print(code)
        print("=" * 60)

    except ValueError as e:
        print(f"✗ {e}")
    except openai.APIConnectionError as e:
        print(fmt_error(e, label="code generation — connection"))
    except openai.APIError as e:
        print(fmt_error(e, label="code generation — API error"))
    except Exception as e:
        print(fmt_error(e, label="code generation"))

# %% [markdown]
# ### 5. Streaming Response (Optional)

# %%
print_section("Streaming Response Demo")

if DEFAULT_MODEL is None:
    print("⚠️  Skipping - no model available")
else:
    try:
        messages = [
            {
                "role": "user",
                "content": "Count from 1 to 5, one number per line."
            }
        ]
        
        print("Streaming response:\n")
        
        stream = client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=messages,
            max_tokens=MAX_TOKENS,
            stream=True,  # Enable streaming
        )

        full_response = ""
        finish_reason = None
        for chunk in stream:
            try:
                if not chunk.choices:
                    continue
                finish_reason = chunk.choices[0].finish_reason or finish_reason
                delta_content = chunk.choices[0].delta.content
                if delta_content is not None:
                    full_response += delta_content
                    print(delta_content, end='', flush=True)
            except (IndexError, AttributeError) as e:
                print(f"\n⚠️  Chunk parse error: {fmt_error(e)} — skipping chunk")
                continue

        if full_response.strip():
            print("\n\n✓ Streaming completed")
        else:
            print(f"\n✗ No text received in stream (finish_reason={finish_reason})")
            if finish_reason == "length":
                print("  The token limit was reached before an answer was written; see the")
                print("  Answer Helper section. Raise MAX_TOKENS or set EINFRA_AI_MODEL.")
            else:
                print("  The model may not support streaming.")

    except openai.APIConnectionError as e:
        print(fmt_error(e, label="streaming — connection"))
    except openai.APIError as e:
        print(fmt_error(e, label="streaming — API error"))
        print("  Note: Streaming may not be supported by all models")
    except Exception as e:
        print(fmt_error(e, label="streaming"))
        print("  Note: Streaming may not be supported by all models")

# %% [markdown]
# ### 6. Error Handling Example

# %%
print_section("Error Handling Demo")

print("Attempting to use a non-existent model...\n")

try:
    response = client.chat.completions.create(
        model="definitely-not-a-real-model-12345",
        messages=[{"role": "user", "content": "test"}],
    )
    print("Unexpected: Request succeeded")
    
except Exception as e:
    print(f"✓ Error caught successfully (as expected)\n")
    print(f"Error type: {type(e).__name__}")
    print(f"Error message: {str(e)}")
    print("\nThis demonstrates proper error handling in production code.")

# %% [markdown]
# ### 7. Structured Output (JSON)
#
# With `response_format` you give the model a JSON schema, and the service makes the reply follow it. The answer can then be read with `json.loads()` instead of parsing free text.

# %%
print_section("Structured Output (JSON)")

if DEFAULT_MODEL is None:
    print("⚠️  Skipping - no model available")
else:
    schema = {
        "type": "object",
        "properties": {
            "city": {"type": "string"},
            "country": {"type": "string"},
            "population_millions": {"type": "number"},
        },
        "required": ["city", "country", "population_millions"],
        "additionalProperties": False,
    }
    try:
        response = client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[{"role": "user", "content": "What is the capital of France and its population?"}],
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "city_info", "schema": schema, "strict": True},
            },
            max_tokens=MAX_TOKENS,
        )
        data = json.loads(get_answer(response, "structured output"))
        print("✓ Reply is valid JSON:")
        print(json.dumps(data, indent=2))
        print(f"\nRead one field: data['city'] = {data.get('city')!r}")
    except ValueError as e:  # also catches json.JSONDecodeError
        print(f"✗ {e}")
    except openai.APIError as e:
        print(fmt_error(e, label="structured output"))
        print("  The chosen model may not support response_format; try another EINFRA_AI_MODEL.")

# %% [markdown]
# ### 8. Embeddings (Semantic Search)
#
# An embedding model turns text into a list of numbers (a vector). Texts with similar meaning get similar vectors, so you can find the document that best matches a question even when they share no words. The cell uses `qwen3-embedding-4b` if the list in step 1 contains it, otherwise the first model whose name contains "embed".

# %%
print_section("Embeddings (Semantic Search)")

import math


def cosine(a, b):
    """Similarity of two vectors: higher = more similar meaning."""
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


EMBED_MODEL = None
if DEFAULT_MODEL is not None:
    if "qwen3-embedding-4b" in model_ids:
        EMBED_MODEL = "qwen3-embedding-4b"
    else:  # the service replaces models over time: fall back to any embedding model
        EMBED_MODEL = next((m for m in model_ids if "embed" in m.lower()), None)

if EMBED_MODEL is None:
    print("⚠️  Skipping - no embedding model in the list")
else:
    documents = [
        "To run a batch job on MetaCentrum, write a script and submit it with qsub.",
        "Large research data can be stored in S3 object storage.",
        "Apple pie needs apples, flour, butter and sugar.",
    ]
    question = "How do I start a computation on the cluster?"
    try:
        result = client.embeddings.create(model=EMBED_MODEL, input=[question] + documents)
        vectors = [item.embedding for item in result.data]
        print(f"✓ Embedded {len(vectors)} texts with '{EMBED_MODEL}' ({len(vectors[0])} numbers each)\n")

        print(f"Question: {question}\n")
        print("Documents, best match first:")
        scores = [(cosine(vectors[0], v), doc) for v, doc in zip(vectors[1:], documents)]
        for score, doc in sorted(scores, reverse=True):
            print(f"  {score:.2f}  {doc}")
    except openai.APIError as e:
        print(fmt_error(e, label="embeddings"))

# %% [markdown]
# ## Cleanup
#
# No cleanup needed - API calls are stateless and don't create persistent resources.
#
# Best practices:
# - Monitor your API usage and respect the service's fair-use limits
# - Use appropriate `max_tokens` to avoid waste
# - Implement rate limiting for production use
# - Cache responses when appropriate

# %% [markdown]
# ## Troubleshooting
#
# ### Common Errors
#
# **401 Unauthorized / Authentication Error**
# - Invalid API token
# - Token expired
# - Token not properly formatted in request
# - Generate a new token from the web interface
#
# **404 Model Not Found**
# - Model name misspelled
# - Model deprecated or removed (the service replaces models over time — prefer the documented aliases)
# - Use `client.models.list()` to see available models
#
# **429 Rate Limit Exceeded**
# - Too many requests in short time
# - Implement exponential backoff
# - Add delays between requests
# - Check your quota limits
#
# **400 Bad Request**
# - Invalid parameters (e.g., negative max_tokens)
# - Malformed message format
# - Prompt too long for model context
# - Check API documentation for parameter limits
#
# **Connection / Network Errors**
# - Cannot reach API endpoint
# - Firewall blocking requests
# - VPN required?
# - Check base URL is correct

# %% [markdown]
# ### Response Quality Issues
#
# **Model gives poor/wrong answers**
# - Try different model
# - Adjust temperature (lower = more deterministic)
# - Improve system prompt
# - Provide more context in user messages
#
# **Responses cut off mid-sentence**
# - Increase `max_tokens`
# - Model hit its output limit
# - Some models have hard token limits
#
# **Slow responses**
# - Large models are slower
# - High server load
# - Try smaller/faster model
# - Use streaming for better UX

# %% [markdown]
# ### Debugging Tips
#
# ```python
# # Check client configuration
# print(f"Base URL: {client.base_url}")
#
# # Enable verbose error messages
# import logging
# logging.basicConfig(level=logging.DEBUG)
#
# # Test with minimal request
# try:
#     response = client.chat.completions.create(
#         model=DEFAULT_MODEL,
#         messages=[{"role": "user", "content": "hi"}],
#         max_tokens=5,
#     )
#     print("Success!")
# except Exception as e:
#     print(f"Failed: {e}")
# ```

# %% [markdown]
# ## Next Steps
#
# Now that you understand the Chat API basics, you can:
#
# ### Advanced Usage
#
# - **Function calling** - Let models call your Python functions
# - **RAG (Retrieval Augmented Generation)** - Combine with document search
# - **Agents** - Build autonomous task executors
# - **Fine-tuning** - Customize models for your use case (if supported)

# %% [markdown]
# ### Integration Ideas
#
# - **Data analysis assistant** - Generate pandas/SQL code from natural language
# - **Report generation** - Automatically summarize computational results
# - **Code review** - Get AI feedback on generated code
# - **Documentation** - Auto-generate docstrings and README content
# - **Experiment planning** - Brainstorm research ideas

# %% [markdown]
# ### Best Practices
#
# **Prompt Engineering**
# - Use clear, specific instructions
# - Provide examples (few-shot learning)
# - Break complex tasks into steps
# - Iterate on prompts based on results
#
# **Resource Usage**
# - Set appropriate max_tokens limits
# - Use smaller models when sufficient
# - Cache common responses
# - Monitor usage regularly
#
# **Safety & Ethics**
# - Validate AI-generated code before execution
# - Don't send sensitive or personal data unless the service's terms allow it
# - Be aware of model biases
# - Follow usage policies

# %% [markdown]
# ### Related Notebooks
#
# - **05_gpu_container_ai_model.ipynb** - Run local models with GPU
# - **02_invenio_repository.ipynb** - Archive AI-generated results

# %% [markdown]
# ### Documentation
#
# - [CERIT-SC Chat AI Docs](https://docs.cerit.io/en/docs/ai-as-a-service/chat-ai)
# - [OpenAI Python SDK](https://github.com/openai/openai-python)
# - [OpenAI API Reference](https://platform.openai.com/docs/api-reference)
# - [Prompt Engineering Guide](https://www.promptingguide.ai/)
