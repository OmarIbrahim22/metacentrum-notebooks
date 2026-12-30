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
# # 02 - Invenio Repository Integration (EOSC CZ / NRP)
#
# ## Goal
#
# Demonstrate authentication and basic operations with the National Repository Platform (NRP) using the Invenio REST API. This notebook shows how to authenticate, validate access, create draft records, upload files, and handle common API errors.
#
# The default target is the NRP **Data Catch-all Repository** at https://datarepo.eosc.cz. Other NRP repositories use the same API with a different base URL and model name.
#
# **Runtime**: ~2-3 minutes
#
# **Documentation**: https://docs.nrp.eosc.cz/en/docs/end_users/catch-all-data-repository/catch-all-repository-introduction

# %% [markdown]
# ## What You Will Learn
#
# - How to search existing public records
# - How to authenticate with Invenio REST API using personal access tokens
# - How to validate API access and check permissions
# - How to create draft records programmatically
# - How to upload files to draft records
# - How to handle common API errors and permission issues
# - How to clean up draft records

# %% [markdown]
# ## Prerequisites
#
# ### Access Requirements
#
# You need:
# - An account on https://datarepo.eosc.cz (login with e-INFRA CZ AAI)
# - A personal access token

# %% [markdown]
# ### Where to Get Credentials
#
# 1. Visit https://datarepo.eosc.cz
# 2. Log in with your e-INFRA CZ credentials
# 3. Open your profile settings and go to **Applications**
# 4. Create a new personal access token
# 5. Copy the generated token (it is shown only once)
#
# The repository's own API page does not yet document token creation; if the
# **Applications** section is missing, ask support@eosc.cz.

# %% [markdown]
# ### Required Environment Variables
#
# Add these to your `env` file:
#
# ```bash
# NRP_BASE=https://datarepo.eosc.cz
# NRP_MODEL=datasets                 # optional, record model to create drafts in
# NRP_TOKEN=your_personal_access_token_here
# ```

# %% [markdown]
# ### Installation
#
# ```bash
# pip install -e ".[invenio]"
# ```
#
# Run once from the repo root, from a terminal (not from inside a notebook cell). On MetaCentrum OnDemand with the standard image, plain `pip install` does not work: follow the README setup (How to Use, On MetaCentrum OnDemand) for each job and use the kernel "Python 3.11 (mcnb)".

# %% [markdown]
# ## Setup
#
# Run this cell once. It finds the helper code of this repository, checks that the needed packages are installed, and reads your repository token from the `env` file. If something is missing, it tells you what to do.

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

require_deps({"python-dotenv": "dotenv", "requests": "requests"}, extra="invenio")
print("✓ Dependencies available")

from IPython import get_ipython as _get_ipython

_ip = _get_ipython()
if _ip is not None:
    _ip.run_line_magic("load_ext", "autoreload")
    _ip.run_line_magic("autoreload", "2")

import json
from datetime import datetime

import requests

from mcnb.env import need, optional, mask
from mcnb.util import print_section, fmt_error, safe_get
print("✓ mcnb imported")

# Your repository token from the env file
NRP_BASE = optional("NRP_BASE", "https://datarepo.eosc.cz").rstrip("/")
# NRP repositories create drafts under a model-specific endpoint
# (POST /api/<model>). "datasets" is the Catch-all Repository's default
# model; plain InvenioRDM instances use "records".
NRP_MODEL = optional("NRP_MODEL", "datasets")
NRP_TOKEN = need("NRP_TOKEN")

print(f"✓ Repository token found ({mask(NRP_TOKEN)}): {NRP_BASE}, model: {NRP_MODEL}")

# %% [markdown]
# ## Search Public Records
#
# Reading goes the other way from uploading: search the repository for existing public records. Public records can be read without a token, so this cell uses plain `requests.get` instead of the authenticated session. Change `SEARCH_QUERY` to search for something else.

# %%
print_section("Searching Public Records")

SEARCH_QUERY = "climate"

response = requests.get(
    f"{NRP_BASE}/api/{NRP_MODEL}",
    params={"q": SEARCH_QUERY, "size": 3},
    timeout=30,
)
response.raise_for_status()
results = response.json()["hits"]

print(f"✓ {results['total']} public record(s) match '{SEARCH_QUERY}'. First {len(results['hits'])}:")
for record in results["hits"]:
    print(f"  - [{record['id']}] {record.get('metadata', {}).get('title', 'Untitled')}")
    print(f"    {record.get('links', {}).get('self_html', '')}")

# %% [markdown]
# ## Connect to the Repository

# %%
print_section("Setting Up API Client")

# Create session with authentication
session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {NRP_TOKEN}",
    "Content-Type": "application/json",
})

print("✓ API client configured successfully")

# %% [markdown]
# ## Minimal Working Demo
#
# **If a step fails**: a problem with the token or the connection in steps 1
# and 2 stops the notebook at that cell. From step 3 on, the notebook prints
# the error and goes on. Once step 2 has created the draft, always run the
# **Cleanup** cell, also after an error, so the draft record is not left in
# the repository.
#
# ### 1. Validate API Access

# %%
print_section("Validating API Access")

try:
    # Try to list user's records (requires authentication)
    response = session.get(f"{NRP_BASE}/api/user/records", timeout=30)

    if response.status_code == 200:
        print("✓ Authentication successful!")
        try:
            data = response.json()
        except requests.exceptions.JSONDecodeError as e:
            print(fmt_error(e, label="parse JSON response"))
            print(f"  Raw response (first 500 chars): {response.text[:500]}")
            raise

        hits = data.get("hits", {})
        total = hits.get("total", 0)

        print(f"\nYou have {total} record(s) in the repository")

        if total > 0:
            print("\nRecent records:")
            for record in hits.get("hits", [])[:3]:
                metadata = record.get("metadata", {})
                title = metadata.get("title", "Untitled")
                record_id = record.get("id", "N/A")
                print(f"  - [{record_id}] {title}")
    else:
        print(f"✗ Authentication failed (HTTP {response.status_code})")
        print(f"  Response: {response.text}")
        raise RuntimeError(f"Authentication check failed (HTTP {response.status_code})")

except requests.exceptions.ConnectionError as e:
    print(fmt_error(e, label="API connection"))
    print("  Could not reach the server. Check network connectivity and NRP_BASE URL.")
    raise
except requests.exceptions.Timeout as e:
    print(fmt_error(e, label="API timeout"))
    print("  Request timed out after 30s. The server may be unreachable or slow.")
    raise
except requests.exceptions.RequestException as e:
    print(fmt_error(e, label="API request"))
    print("\nCommon causes:")
    print("  - Invalid token")
    print("  - Token expired")
    print("  - Network connectivity issues")
    print("  - Wrong base URL")
    raise

# %% [markdown]
# ### 2. Create a Draft Record
#
# **Note**: The Data Catch-all Repository is a production system, and its provider [advises against using it for testing](https://docs.nrp.eosc.cz/en/docs/end_users/catch-all-data-repository/catch-all-repository-introduction). Create one draft to learn the workflow and delete it in Cleanup. For repeated practice, set `NRP_BASE` and `NRP_MODEL` to an InvenioRDM test instance.

# %%
print_section("Creating Draft Record")

# Minimal metadata for a draft record
draft_metadata = {
    "metadata": {
        "title": f"Test Record from Jupyter Notebook - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "resource_type": {"id": "dataset"},
        "creators": [
            {
                "person_or_org": {
                    "type": "personal",
                    "name": "Jupyter User",
                    "family_name": "User",
                    "given_name": "Jupyter"
                }
            }
        ],
        "publisher": "MetaCentrum Testing",
        "publication_date": datetime.now().strftime("%Y-%m-%d"),
    }
}

try:
    response = session.post(
        f"{NRP_BASE}/api/{NRP_MODEL}",
        json=draft_metadata,
        timeout=30,
    )

    if response.status_code in [201, 200]:
        try:
            draft = response.json()
        except requests.exceptions.JSONDecodeError as e:
            print(fmt_error(e, label="parse create-draft response"))
            print(f"  Raw response: {response.text}")
            DRAFT_ID = None
            DRAFT_DATA = None
            raise

        draft_id = draft.get("id")
        draft_link = draft.get("links", {}).get("self", "N/A")

        print("✓ Draft record created successfully!")
        print(f"\nDraft ID: {draft_id}")
        print(f"Draft URL: {draft_link}")

        # Store for later use. DRAFT_URL is the API address of this draft,
        # taken from the response rather than constructed by hand.
        DRAFT_ID = draft_id
        DRAFT_DATA = draft
        DRAFT_URL = draft.get("links", {}).get("self") or f"{NRP_BASE}/api/{NRP_MODEL}/{draft_id}/draft"

    else:
        print(f"✗ Failed to create draft (HTTP {response.status_code})")
        print(f"  Response: {response.text}")

        # Set to None so cleanup doesn't fail
        DRAFT_ID = None
        DRAFT_DATA = None

        if response.status_code == 403:
            print("\n⚠️  Permission denied. Your account may not be allowed to create records")
            print("   in this repository (some require membership in a community).")
        elif response.status_code == 404:
            print(f"\n⚠️  Endpoint not found. Check NRP_MODEL ('{NRP_MODEL}') — the repository lists")
            print(f"   its models at {NRP_BASE}/.well-known/repository/")
        elif response.status_code == 422:
            print("\n⚠️  Validation error. Check the metadata fields.")

except requests.exceptions.ConnectionError as e:
    print(fmt_error(e, label="create draft — connection"))
    DRAFT_ID = None
    DRAFT_DATA = None
    raise
except requests.exceptions.Timeout as e:
    print(fmt_error(e, label="create draft — timeout"))
    DRAFT_ID = None
    DRAFT_DATA = None
    raise
except requests.exceptions.RequestException as e:
    print(fmt_error(e, label="create draft"))
    DRAFT_ID = None
    DRAFT_DATA = None
    raise

# %% [markdown]
# ### 3. Upload a File to Draft Record

# %%
print_section("Uploading File to Draft")

if DRAFT_ID is None:
    print("⚠️  Skipping file upload - no draft record available")
else:
    file_name = "test_file.txt"
    file_content = f"""Test file from MetaCentrum Jupyter Notebook
Generated at: {datetime.now()}
Draft ID: {DRAFT_ID}

This is a minimal working demo of the Invenio repository API.
"""

    # Uploading a file takes three requests: init -> PUT content -> commit.
    # Each one follows the links the API returns instead of building URLs
    # by hand, because the paths differ between repositories.
    step = "init"
    try:
        files_link = DRAFT_DATA.get("links", {}).get("files", f"{DRAFT_URL}/files")
        response = session.post(files_link, json=[{"key": file_name}], timeout=30)
        response.raise_for_status()
        file_links = response.json()["entries"][0]["links"]
        print(f"✓ File upload initialized: {file_name}")

        step = "content upload"
        response = session.put(
            file_links["content"],
            data=file_content.encode("utf-8"),
            headers={"Content-Type": "application/octet-stream"},
            timeout=30,
        )
        response.raise_for_status()
        print(f"✓ File content uploaded ({len(file_content)} bytes)")

        step = "commit"
        response = session.post(file_links["commit"], timeout=30)
        response.raise_for_status()
        print("✓ File committed to draft")

    except requests.exceptions.RequestException as e:
        # Print the error and go on, so the Cleanup cell still deletes the draft.
        print(fmt_error(e, label=f"file upload, step '{step}'"))
        if e.response is not None:
            print(f"  Response: {e.response.text}")

# %% [markdown]
# ### 4. Retrieve Draft Record Details

# %%
print_section("Retrieving Draft Details")

if DRAFT_ID is None:
    print("⚠️  Skipping - no draft record available")
else:
    try:
        response = session.get(DRAFT_URL, timeout=30)

        if response.status_code == 200:
            try:
                draft = response.json()
            except requests.exceptions.JSONDecodeError as e:
                print(fmt_error(e, label="parse draft details response"))
                print(f"  Raw response: {response.text}")
                raise

            DRAFT_DATA = draft  # keep the freshest copy for the next section
            metadata = draft.get("metadata", {})

            print("✓ Draft record retrieved successfully")
            print(f"\nMetadata:")
            print(f"  Title: {metadata.get('title', 'N/A')}")
            print(f"  Resource Type: {metadata.get('resource_type', {}).get('id', 'N/A')}")
            print(f"  Publication Date: {metadata.get('publication_date', 'N/A')}")

            # List files. InvenioRDM returns entries as a dict keyed by filename.
            entries = draft.get("files", {}).get("entries", {})
            if entries:
                print(f"\n  Files ({len(entries)}):")
                for name, f in entries.items():
                    print(f"    - {name} ({f.get('size', 0)} bytes)")
                    print(f"      status: {f.get('status', 'N/A')}, checksum: {f.get('checksum', 'N/A')}")
            else:
                print("\n  No files attached")
        else:
            print(f"✗ Failed to retrieve draft (HTTP {response.status_code})")
            print(f"  Response: {response.text}")

    except requests.exceptions.ConnectionError as e:
        print(fmt_error(e, label="retrieve draft — connection"))
    except requests.exceptions.Timeout as e:
        print(fmt_error(e, label="retrieve draft — timeout"))
    except requests.exceptions.RequestException as e:
        print(fmt_error(e, label="retrieve draft"))
    except Exception as e:
        print(fmt_error(e, label="retrieve draft — unexpected"))

# %% [markdown]
# ### 5. Check Available Actions

# %%
print_section("Available Actions")

if DRAFT_DATA is None:
    print("⚠️  Skipping - no draft record available")
else:
    links = DRAFT_DATA.get("links", {})

    print("API endpoints the server offers for this draft:\n")

    important_links = ["self", "files", "publish", "versions"]

    for key in important_links:
        if key in links:
            print(f"  ✓ {key:12} : {links[key]}")
        else:
            print(f"  – {key:12} : not offered for this draft/token")

    print("\nℹ  Drafts have no `edit` link; that applies to published records.")
    print("   Whether a draft can be published directly depends on the repository's")
    print("   workflow and your token's permissions. This demo never publishes.")

# %% [markdown]
# ## Cleanup
#
# Delete the draft record we created:

# %%
print_section("Cleanup: Deleting Draft Record")

if DRAFT_ID is None:
    print("⚠️  No draft to clean up")
else:
    try:
        response = session.delete(DRAFT_URL, timeout=30)

        if response.status_code in [204, 200]:
            print(f"✓ Draft record deleted: {DRAFT_ID}")

            # Verify deletion
            try:
                verify = session.get(DRAFT_URL, timeout=30)
                if verify.status_code == 404:
                    print("✓ Deletion verified")
                else:
                    print(f"⚠️  Draft might still exist (HTTP {verify.status_code})")
            except requests.exceptions.RequestException as e:
                print(f"⚠️  Could not verify deletion: {fmt_error(e)}")
        else:
            print(f"✗ Failed to delete draft (HTTP {response.status_code})")
            print(f"  Response: {response.text}")
            print("\n  You may need to delete it manually from the web interface.")

    except requests.exceptions.ConnectionError as e:
        print(fmt_error(e, label="cleanup — connection"))
        print("  You may need to delete the draft manually.")
    except requests.exceptions.Timeout as e:
        print(fmt_error(e, label="cleanup — timeout"))
        print("  You may need to delete the draft manually.")
    except requests.exceptions.RequestException as e:
        print(fmt_error(e, label="cleanup"))
        print("  You may need to delete the draft manually.")
    except Exception as e:
        print(fmt_error(e, label="cleanup — unexpected"))
        print("  You may need to delete the draft manually.")

# %% [markdown]
# ## Troubleshooting
#
# ### Common Errors
#
# **401 Unauthorized**
# - Token is invalid or expired
# - Token not included in request headers
# - Generate a new token from your account settings
#
# **403 Forbidden**
# - Your account is not allowed to perform this action in the repository
# - Creating records may require membership in a community
# - Contact the repository support (support@eosc.cz)
#
# **400 Bad Request**
# - Invalid metadata format
# - Missing required fields
# - Check error message for specific validation issues
#
# **404 Not Found**
# - Draft ID doesn't exist
# - Draft was already deleted or published
# - Wrong base URL or wrong `NRP_MODEL`
#
# **422 Unprocessable Entity**
# - Metadata validation failed
# - Required fields missing or invalid format
# - Check Invenio schema requirements

# %% [markdown]
# ### Permission Issues
#
# If you can't create drafts:
# - Verify your account is activated
# - Check if you have deposit permissions
# - Contact repository administrators
#
# If you can't publish:
# - Publishing may require additional review/approval
# - Some repositories restrict publishing to specific users
# - Use the web interface to understand requirements

# %% [markdown]
# ### Debugging Tips
#
# ```python
# # Enable verbose logging
# import logging
# logging.basicConfig(level=logging.DEBUG)
#
# # Check API response in detail
# response = session.get(f"{NRP_BASE}/api/user/records")
# print(f"Status: {response.status_code}")
# print(f"Headers: {response.headers}")
# print(f"Body: {response.text}")
# ```

# %% [markdown]
# ## Next Steps
#
# Now that you understand Invenio repository basics, you can:
#
# ### Advanced Operations
#
# - **Complete metadata** - Add descriptions, keywords, licenses
# - **Multiple files** - Upload datasets with many files
# - **Versioning** - Create new versions of published records
# - **Communities** - Submit to specific communities
# - **Access control** - Set embargo dates or restricted access

# %% [markdown]
# ### Integration Ideas
#
# - Automatically deposit research outputs
# - Archive computation results from notebooks
# - Create datasets from analysis workflows
# - Link with S3 storage for large files

# %% [markdown]
# ### Related Notebooks
#
# - **01_s3_object_storage.ipynb** - Store large files, then link in Invenio
# - **05_gpu_container_ai_model.ipynb** - Archive model outputs

# %% [markdown]
# ### Documentation
#
# - [National Repository Platform documentation](https://docs.nrp.eosc.cz/)
# - [Data Catch-all Repository](https://datarepo.eosc.cz)
# - [NRP repository REST API guide](https://nrp-cz.github.io/docs/userguide/api_docs)
# - [Invenio RDM Documentation](https://inveniordm.docs.cern.ch/)
# - [InvenioRDM REST API](https://inveniordm.docs.cern.ch/reference/rest_api_index/)
