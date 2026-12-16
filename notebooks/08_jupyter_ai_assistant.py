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
# # 08 - Jupyter AI Assistant
#
# ## Goal
#
# Turn on an AI assistant inside JupyterLab and connect it to the e-INFRA CZ AI service. Jupyter AI gives you two ways to use it: `%%ai` commands that you write into notebook cells, and a chat panel in the JupyterLab sidebar. This notebook runs the `%%ai` commands and walks you through the chat panel.
#
# Notebook 04 calls a language model from your own Python code, and notebook 05 runs a model on your own GPU. Here the model works as an assistant while you write code, analyse data and debug.
#
# **Runtime**: ~2-3 minutes
#
# **Documentation**: https://jupyter-ai.readthedocs.io/en/v3/ and https://docs.cerit.io/en/docs/ai-as-a-service/ai-api

# %% [markdown]
# ## What You Will Learn
#
# - How to connect Jupyter AI's `%%ai` commands to the e-INFRA CZ AI service
# - How to ask questions and send data from your session to the model
# - How to generate code into a new cell, and how to get answers as formulas, tables or JSON
# - How follow-up questions work, and how to refer to earlier cells and their results
# - How to get an explanation and a fix for an error
# - How to set up the chat panel with the Jupyternaut assistant

# %% [markdown]
# ## Prerequisites
#
# ### Access Requirements
#
# You need:
# - Access to e-INFRA CZ AI services
# - An API key for them (the same one as in notebook 04)

# %% [markdown]
# ### Where to Get Credentials
#
# 1. Visit the web interface at https://chat.ai.e-infra.cz
# 2. Log in with your e-INFRA credentials
# 3. Navigate to Settings → Account → API keys
# 4. Create (or display) your API key
# 5. Copy the key and store it securely

# %% [markdown]
# ### Required Environment Variables
#
# The same variables as notebook 04. Add them to your `env` (or `.env`) file:
#
# ```bash
# EINFRA_AI_BASE_URL=https://llm.ai.e-infra.cz/v1
# EINFRA_AI_TOKEN=your_api_token_here
# EINFRA_AI_MODEL=mini               # optional, default: mini
# ```

# %% [markdown]
# ### Installation
#
# ```bash
# pip install -e ".[jupyterai]"
# ```
#
# Run once from the repo root, from a terminal (not from inside a notebook cell). This installs both parts of Jupyter AI: the `%%ai` commands and the chat panel with Jupyternaut. The chat panel is a JupyterLab extension, so it appears only after you restart JupyterLab; the `%%ai` commands work right away. On MetaCentrum OnDemand, plain `pip install` does not work: use the one-time setup from the README (How to Use, On MetaCentrum OnDemand) and the kernel "Python 3.11 (mcnb)".
#
# On the e-INFRA CZ JupyterHub, the *DataScience* image with the *AI* badge already has Jupyter AI installed.

# %% [markdown]
# ## Setup
#
# Run this cell once. It finds the helper code of this repository, checks that the `%%ai` commands are installed, and reads your e-INFRA CZ key from the `env` file. If something is missing, it tells you what to do.
#
# Jupyter AI looks for the key under the name `OPENAI_API_KEY`, so the cell copies your e-INFRA key there. The copy exists only in the memory of this kernel; nothing is written to disk.
#
# It also hides one known, harmless warning. The e-INFRA CZ server sends an extra `metadata` field in its answers that LiteLLM (the library Jupyter AI uses for model requests) does not expect. Pydantic then prints a red `UserWarning: Pydantic serializer warnings` under every `%%ai` answer, although the answer itself is complete. Only that message is hidden; all other warnings still show.

# %%
import importlib.util as _importlib_util
import os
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

require_deps(
    {"python-dotenv": "dotenv", "jupyter-ai-magic-commands": "jupyter_ai_magic_commands"},
    extra="jupyterai",
)
print("✓ Dependencies available")

import warnings as _warnings

# The e-INFRA CZ server adds a `metadata` field that LiteLLM does not expect. Pydantic warns
# about it, but the answer arrives intact, so this notebook hides that one warning.
_warnings.filterwarnings("ignore", message="Pydantic serializer warnings", category=UserWarning)

from IPython import get_ipython as _get_ipython

_ip = _get_ipython()
if _ip is not None:
    _ip.run_line_magic("load_ext", "autoreload")
    _ip.run_line_magic("autoreload", "2")

from mcnb.env import need, optional, mask
from mcnb.util import print_section
print("✓ mcnb imported")

# Your e-INFRA CZ key from the env file. Jupyter AI reads it from OPENAI_API_KEY.
EINFRA_AI_BASE_URL = optional("EINFRA_AI_BASE_URL", "https://llm.ai.e-infra.cz/v1")
EINFRA_AI_TOKEN = need("EINFRA_AI_TOKEN")
EINFRA_AI_MODEL = optional("EINFRA_AI_MODEL", "mini")
os.environ["OPENAI_API_KEY"] = EINFRA_AI_TOKEN
print(f"✓ e-INFRA CZ key found ({mask(EINFRA_AI_TOKEN)}), model: {EINFRA_AI_MODEL}")

# %% [markdown]
# ## Connect to e-INFRA CZ
#
# ### Load the `%%ai` Commands
#
# `%load_ext` adds the `%%ai` commands to this notebook. While loading, Jupyter AI prints two harmless notes in red: that no `.env` file was found (not needed, the Setup cell already set the key) and a warning about how one of its packages was built. `%%capture` on the first line hides them. Real errors still show.

# %%
# %%capture
# %load_ext jupyter_ai_magic_commands

# %%
print("✓ Jupyter AI loaded: the %%ai commands are ready")

# %% [markdown]
# ### Give the Model a Short Name
#
# `%%ai` needs to know which model to use and where it runs. Jupyter AI accepts only the models it knows by name, or an *alias*: a short name that you define yourself. The alias below is called `einfra`:
#
# - `openai/` means "a service with an OpenAI-compatible API", followed by the model name (`mini` by default)
# - `--api-base` sends the requests to e-INFRA CZ instead of OpenAI
#
# This is the same idea as in notebook 04, where only `base_url` changes. Values in `{}` on this line are filled in from your Python variables.

# %%
# %ai alias einfra openai/{EINFRA_AI_MODEL} --api-base {EINFRA_AI_BASE_URL}

# %% [markdown]
# ### Test the Connection
#
# A one-word answer shows that the key, the address and the model work. If something is wrong, an error message appears here instead (see Troubleshooting).

# %%
# %%ai einfra
Reply with the single word OK.

# %% [markdown]
# ## Minimal Working Demo
#
# Every `%%ai` cell starts with `%%ai einfra`. The rest of the cell is the prompt, sent to the model as text. The answer replaces the cell's output and is shown as Markdown unless you ask for another format.
#
# ### 1. Ask a Question

# %%
# %%ai einfra
Explain in three short bullet points what a Jupyter kernel is.

# %% [markdown]
# ### 2. Send Data From Your Session
#
# Anything in `{}` in the prompt is replaced by its value from your session before the prompt is sent: a variable, or any Python expression. This is how you ask about your own data.
#
# Whatever you put in `{}` is sent to the AI service. Do not send personal or confidential data unless the service's terms allow it.

# %%
import statistics

temperatures = [21.4, 22.1, 23.8, 25.0, 24.2, 19.7, 18.9, 20.3, 26.1, 27.4]
summary = {
    "count": len(temperatures),
    "mean": round(statistics.mean(temperatures), 2),
    "min": min(temperatures),
    "max": max(temperatures),
}
summary

# %%
# %%ai einfra
These are daily temperatures in °C: {temperatures}
Summary statistics: {summary}
Describe the trend in two sentences and suggest one plot that would show it well.

# %% [markdown]
# ### 3. Generate Code
#
# With `-f code`, the answer is not shown as text: JupyterLab inserts it as a **new code cell** below this one. The new cell is not run. Read it before you run it, as you would read code from any other source. Each time you run this cell, another new cell is added.
#
# The new cell appears only in JupyterLab. In other editors (VS Code, classic Notebook) or in automatic runs, you see only the message "AI generated code inserted below".
#
# The prompt asks for the Python standard library only. Without that, models tend to reach for packages such as pandas or matplotlib, and the new cell fails with `ModuleNotFoundError` wherever they are not installed. Naming the allowed modules in the prompt is the simplest way to get code that runs in your environment.

# %%
# %%ai einfra -f code
Write Python code that uses only the Python standard library, no third-party
packages such as numpy, pandas or matplotlib. Generate 30 days of synthetic
daily temperatures with the random module (seed 42), print the mean, minimum
and maximum with the statistics module, and draw a text bar chart with one
line per day. Return only the code.

# %% [markdown]
# ### 4. Other Answer Formats
#
# `-f` chooses how the answer is shown:
#
# | Format | Shown as |
# |---|---|
# | `markdown` (default) | formatted text |
# | `code` | a new code cell below |
# | `math` | a LaTeX formula |
# | `html` | HTML, e.g. a table |
# | `json` | a JSON tree you can expand |
# | `text` | plain text |
#
# A formula:

# %%
# %%ai einfra -f math
Write the formula for the sample standard deviation of n values x_i. Return only the LaTeX formula, without $ signs.

# %% [markdown]
# A table:

# %%
# %%ai einfra -f html
Return an HTML table with three Python libraries for data analysis and one short sentence about each.
Return only the HTML, without code fences.

# %% [markdown]
# Structured data. `-f json` needs an answer that is valid JSON and nothing else, so the prompt says so:

# %%
# %%ai einfra -f json
Return a JSON object with the keys "mean", "min" and "max" for these values: {temperatures}.
Return only raw JSON, without code fences or explanations.

# %% [markdown]
# ### 5. Follow-up Questions
#
# Jupyter AI sends your last two exchanges along with each new prompt, so the model can refer to them. The second cell below works only because of that.

# %%
# %%ai einfra
Name one Python library for plotting. Answer with the name only.

# %%
# %%ai einfra
Show a two-line example that uses it.

# %% [markdown]
# `%ai reset` clears this history, so the next prompt starts fresh. To keep more than two exchanges, run `%config AiMagics.max_history = 4`.

# %%
# %ai reset

# %% [markdown]
# ### 6. Refer to Earlier Cells
#
# IPython keeps everything you ran: `In[n]` is the code of cell `[n]` (the number left of the cell) and `Out[n]` is its result. In a prompt you can write, for example:
#
# ```
# %%ai einfra
# Explain this code: {In[12]}
# ```
#
# The numbers change whenever you run a cell again, so the cells below first store the previous cell's code and result in variables.

# %%
def moving_average(values, window=3):
    return [round(sum(values[i:i + window]) / window, 2) for i in range(len(values) - window + 1)]


moving_average(temperatures)

# %%
_previous = len(In) - 2  # number of the cell above
code_above = In[_previous]
result_above = Out.get(_previous)
print(code_above)

# %%
# %%ai einfra
Explain what this Python code does and suggest one improvement:
{code_above}
It returned: {result_above}

# %% [markdown]
# ### 7. Explain and Fix an Error
#
# Jupyter AI records every error in the variable `Err`, by cell number. The next cell **fails on purpose**.

# %% tags=["raises-exception"]
# EXPECTED ERROR: this cell fails on purpose; the next cells explain and fix it.
def average(values):
    return sum(values) / len(values)


average([])

# %% [markdown]
# > ⚠️ **Expected error.** The red `ZeroDivisionError` above is on purpose. Nothing is broken: the next cells need this error to show how Jupyter AI explains and fixes it.
#
# `%ai fix` sends the most recent error to the model and asks for an explanation and a fix. It does not change your code.

# %%
# %ai fix einfra

# %% [markdown]
# To get corrected code as a new cell, send both the failed code and its error with `-f code`:

# %%
_failed = max(Err)  # number of the most recent cell that failed
failed_code = In[_failed]
failed_error = Err[_failed]
print(f"Cell [{_failed}] failed with:\n{failed_error.strip().splitlines()[-1]}")

# %%
# %%ai einfra -f code
This Python code:
{failed_code}
raised this error:
{failed_error}
Write a corrected version that handles an empty list. Return only the code.

# %% [markdown]
# ### 8. Run Code First, Then Ask
#
# With `--eval`, the cell is first run as Python code, and what it prints becomes the prompt. This builds a prompt from live values.
#
# Do not use curly braces `{}` in an `--eval` cell, so no f-strings. Before the code runs, `%%ai` reads `{name}` as its own placeholder for a variable (section 2) and fills it in, which breaks the f-string with an error such as `'str' object has no attribute ...`. Join the text with `+` instead.

# %%
# %%ai einfra --eval
import platform
print("In one sentence, what is Python " + platform.python_version() + " on " + platform.system() + " good for in data analysis?")

# %% [markdown]
# ### 9. Optional: A Local Model Instead of e-INFRA CZ
#
# The same commands work with a model running on your own GPU through Ollama (notebook 05). Set `USE_OLLAMA = True` and `OLLAMA_HOST` to the address of a running Ollama server (for example `127.0.0.1:11434`), with the model already downloaded.

# %%
# Optional. Everything in this cell is commented out, so running it does nothing.
# To use a local model: select the lines below, press Ctrl+/ to uncomment them,
# set USE_OLLAMA = True, then run the cell.
# USE_OLLAMA = False
# OLLAMA_HOST = optional("OLLAMA_HOST", "127.0.0.1:11434")
# LOCAL_LLM_MODEL = optional("LOCAL_LLM_MODEL", "qwen2.5:1.5b")
#
# if USE_OLLAMA:
#     _ip.run_line_magic("ai", f"alias local ollama/{LOCAL_LLM_MODEL} --api-base http://{OLLAMA_HOST}")
#     display(_ip.run_cell_magic("ai", "local", "Explain in one sentence what a GPU is."))
# else:
#     print("Skipped: set USE_OLLAMA = True to use a local Ollama model")

# %% [markdown]
# ## The Chat Panel with Jupyternaut
#
# The `%%ai` commands live in one notebook. The **chat panel** is a sidebar in JupyterLab where you talk to an assistant across all your files: each chat is saved as a `.chat` file, and you can have several. **Jupyternaut** is the assistant built into Jupyter AI that answers there, with a model you choose. Here it uses the same e-INFRA CZ model.
#
# | | `%%ai` commands | Chat panel |
# |---|---|---|
# | Where | in a notebook cell | sidebar of JupyterLab |
# | Runs in | the notebook's kernel | the Jupyter server |
# | Sees | what you put in the prompt | files and cells you attach; with permission, any notebook |
# | Setup | the cells above | once, in the settings (below) |
#
# These steps happen in the JupyterLab window, not in code cells.

# %% [markdown]
# ### 1. Open the Chat
#
# After installing with `pip install -e ".[jupyterai]"`, restart JupyterLab (on MetaCentrum OnDemand: end the session and start a new one). On the e-INFRA CZ JupyterHub *AI* image, it is already there.
#
# Click the chat icon in the left sidebar and create a new chat.
#
# ![The chat icon in the JupyterLab sidebar](img/08_chat_open.png)

# %% [markdown]
# ### 2. Connect Jupyternaut to e-INFRA CZ
#
# The chat does not see the key from the Setup cell: that copy lives only in the notebook's kernel, and the chat runs in the Jupyter server. The chat gets the key and the model from its own settings page.
#
# Open **Jupyternaut settings**: click the settings button next to Jupyternaut in the chat, or open the Command Palette (`Ctrl+Shift+C`) and type `Jupyternaut settings`.
#
# **Your key**, under *Secrets and API keys* (click **Add secret** if the empty row is not there):
#
# 1. Secret name: `OPENAI_API_KEY`
# 2. Secret value: your e-INFRA CZ key (the `EINFRA_AI_TOKEN` from your `env` file)
# 3. Click the green check mark on the right
#
# **The model**, under *Custom models*:
#
# 1. Click **Add A Custom Model**
# 2. Model name: `e-INFRA CZ` (any name; it appears in the chat's model list)
# 3. Model ID (LiteLLM): `openai/mini` (or `openai/` followed by the model from `EINFRA_AI_MODEL`)
# 4. Click **Add parameter**: Parameter `api_base`, Value `https://llm.ai.e-infra.cz/v1`
# 5. Click **Save Custom Models**
#
# Back in the chat, choose **e-INFRA CZ** in the model list; your own models are at the top.
#
# Jupyter AI saves the key as plain text in a file named `.env` in the top folder of the file browser (hidden there, because the name starts with a dot). To remove the key, delete the secret on the same settings page.
#
# ![Jupyternaut settings with the e-INFRA CZ endpoint](img/08_chat_settings.png)

# %% [markdown]
# ### 3. Ask About Your Notebook
#
# - Type a question and send it; Jupyternaut answers in the chat.
# - To ask about your own code, attach it: drag a cell into the chat, use the paperclip button, or write `@file:` followed by a file name.
# - Code in an answer has buttons to copy it, insert it as a new cell above or below, or replace the selected cell.
#
# ![An answer with code and the insert buttons](img/08_chat_answer.png)

# %% [markdown]
# ### 4. Let It Work in Your Notebooks
#
# Jupyternaut can also act: read and edit notebooks, run cells and run shell commands. It asks for your permission before each action. Read what it wants to do before you allow it: it works with your files and your account.

# %% [markdown]
# ### 5. Other Assistants
#
# The chat panel can also host other AI agents, such as Claude Code or Codex, and extra tools through MCP servers. Each needs its own installation and usually its own paid account, so this notebook does not set them up. See the [Jupyter AI user guide](https://jupyter-ai.readthedocs.io/en/v3/users/index.html).

# %% [markdown]
# ## Cleanup
#
# Nothing was created on the server. The cell below clears the conversation history and removes the key from this kernel's memory. The chat panel keeps its chats as `.chat` files; delete a file to delete that chat. The key for the chat stays in the `.env` file until you delete the secret in Jupyternaut settings.

# %%
print_section("Cleanup")

_ip.run_line_magic("ai", "reset")
os.environ.pop("OPENAI_API_KEY", None)

print("✓ Conversation history cleared")
print("✓ OPENAI_API_KEY removed from this kernel")
print("\nRun the Setup cell again to continue using %%ai.")

# %% [markdown]
# ## Troubleshooting
#
# ### Common Errors
#
# Errors from the model appear as the cell's output, starting with "Error calling language model".
#
# **`UsageError: Cell magic %%ai not found`**
# - The commands are not loaded: run the "Load the `%%ai` Commands" cell
# - Not installed: `pip install -e ".[jupyterai]"`
# - Older tutorials use `%load_ext jupyter_ai_magics`: that is Jupyter AI version 2, which this notebook does not use
#
# **`Model ID 'openai/mini' is not a known model or alias`**
# - Use the alias (`%%ai einfra`) instead of the model name, and run the alias cell first
#
# **401 Unauthorized / AuthenticationError**
# - Invalid or expired API token; generate a new one
# - `OPENAI_API_KEY` not set: run the Setup cell again (Cleanup removes it)
#
# **404 / model not found**
# - The model name in `EINFRA_AI_MODEL` does not exist; notebook 04 lists the available models
#
# **429 Rate Limit Exceeded**
# - e-INFRA CZ allows 4 parallel requests per key; wait and run the cell again
#
# **Empty answer**
# - Some models are *reasoning* models that spend their whole token budget on hidden reasoning (see notebook 04, "Answer Helper"); set `EINFRA_AI_MODEL` to another model and run the alias cell again
#
# **`-f json` fails with a JSON error**
# - The model added text or code fences around the JSON; ask again, or use the default format
#
# **No new cell appears with `-f code`**
# - Only JupyterLab inserts the cell; in other editors copy the code from the answer instead
#
# **The chat icon is missing**
# - Restart JupyterLab after installing; installing from inside a notebook cell does not add the chat panel

# %% [markdown]
# ## Next Steps
#
# ### Which Approach When
#
# | Notebook | Who calls the model | Use it when |
# |---|---|---|
# | 04 | your own Python code, through the API | you build the model into your analysis or program |
# | 05 | your code, with the model on your own GPU | data must not leave the machine, or you need a model of your own |
# | 08 | an assistant inside JupyterLab | you want help while writing code, analysing data or debugging |

# %% [markdown]
# ### Best Practices
#
# - Read generated code before you run it
# - Send only the data the question needs; never send keys or personal data
# - Ask for one thing at a time, and give the model the code or error it needs
# - The same prompt can give different answers; the model can be confidently wrong

# %% [markdown]
# ### Related Notebooks
#
# - **04_open_webui_chat_api.ipynb** - Call the same models from your own code
# - **05_gpu_container_ai_model.ipynb** - Run a model on your own GPU

# %% [markdown]
# ### Documentation
#
# - [Jupyter AI documentation](https://jupyter-ai.readthedocs.io/en/v3/)
# - [Jupyter AI magic commands](https://jupyter-ai.readthedocs.io/en/v3/users/magic_commands/index.html)
# - [CERIT-SC AI API](https://docs.cerit.io/en/docs/ai-as-a-service/ai-api)
# - [AI assistants on the e-INFRA CZ JupyterHub](https://docs.cerit-sc.cz/en/docs/web-apps/jupyterhub/ai-assistants)
