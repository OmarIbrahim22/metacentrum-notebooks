# MetaCentrum Jupyter Notebooks

Sample Jupyter notebooks demonstrating integration with [MetaCentrum](https://metavo.metacentrum.cz/) and [e-INFRA CZ](https://www.e-infra.cz/) services. Each notebook covers one service, includes step-by-step documentation, and is designed to run on [ondemand.metacentrum.cz](https://ondemand.metacentrum.cz/) and [jupyter.e-infra.cz](https://jupyter.e-infra.cz/).

[Browse saved outputs](https://omaribrahim22.github.io/metacentrum-notebooks-site/) without an account or [choose a setup guide](https://omaribrahim22.github.io/metacentrum-notebooks-site/setup.html) to run the notebooks yourself.

---

## Notebooks

| # | Notebook | Service | Credentials |
|---|----------|---------|-------------|
| 00 | [Environment Check](notebooks/00_environment_check.ipynb) | Diagnostics & credential setup wizard | None |
| 01 | [S3 Object Storage](notebooks/01_s3_object_storage.ipynb) | [CESNET S3 storage](https://docs.du.cesnet.cz/en/docs/object-storage-s3/s3-service) | S3 endpoint, access key, secret key (bucket optional) |
| 02 | [Invenio Repository](notebooks/02_invenio_repository.ipynb) | [NRP Data Catch-all Repository](https://datarepo.eosc.cz) | NRP API token |
| 03 | [OpenStack API](notebooks/03_openstack_api.ipynb) | [e-INFRA Cloud](https://docs.platforms.cloud.e-infra.cz/en/docs/iaas-cloud/technical-reference/brno-g2-site) | OpenStack application credentials |
| 04 | [Open WebUI Chat API](notebooks/04_open_webui_chat_api.ipynb) | [e-INFRA AI Chat](https://docs.cerit.io/en/docs/ai-as-a-service/chat-ai) | AI API token |
| 05 | [GPU + Local AI Model](notebooks/05_gpu_container_ai_model.ipynb) | Session GPU, PyTorch, [Ollama](https://ollama.com) | None (Ollama install, optional config) |
| 06 | [R Kernel Demo](notebooks/06_r_kernel_demo.ipynb) | R language kernel | None (R kernel required) |
| 07 | [MATLAB Kernel Demo](notebooks/07_matlab_kernel_demo.ipynb) | MATLAB kernel | None (MATLAB kernel required) |
| 08 | [Jupyter AI Assistant](notebooks/08_jupyter_ai_assistant.ipynb) | [Jupyter AI](https://jupyter-ai.readthedocs.io/en/v3/) with [e-INFRA AI](https://docs.cerit.io/en/docs/ai-as-a-service/ai-api) | AI API token (same as 04) |

---

## For Reviewers

You can run one notebook independently. Keep the whole repository together so it can find `src/mcnb`.

1. Clone the repository and install the dependencies for your notebook (see [How to Use](#how-to-use)).
2. For 01–04 and 08, copy `env.example` to `env` and fill in the credentials for your service.
3. Open the notebook with the kernel listed below and work through its cells in order.

Notebooks are committed without outputs. Finish Cleanup in 01 and 02 to remove the test objects and draft record. Notebook 03 is read-only with `RUN_VM_DEMO = False`. Notebook 05 downloads a model (about 1 GB) if Ollama is available and stops its server in Cleanup. Work through 08 cell by cell: one example deliberately raises an error.

---

## How to Use

### On MetaCentrum OnDemand

At [MetaCentrum OnDemand](https://ondemand.metacentrum.cz/) choose **Interactive Apps → Jupyter** and a persistent work directory. For the full GPU example in 05, request a GPU and about 20 GB of scratch space. After the job starts, connect to JupyterLab.

For the [standard image](https://omaribrahim22.github.io/metacentrum-notebooks-site/setup.html), the system Python is protected. Install the libraries in the job's scratch directory instead:

1. Open a terminal in JupyterLab and clone the repository into your home directory, then copy `env.example` to `env` (no leading dot -- OnDemand blocks dotfiles) and fill in your credentials (see [Credential Setup](#credential-setup)):
   ```bash
   git clone https://github.com/OmarIbrahim22/metacentrum-notebooks.git
   cd metacentrum-notebooks
   cp -n env.example env
   ```
2. Set up the environment, from the repository folder:
   ```bash
    python3 -m venv --without-pip --system-site-packages "${SCRATCHDIR:?}/mcnb-venv"
    source "$SCRATCHDIR/mcnb-venv/bin/activate"
    TMPDIR="$SCRATCHDIR" python -m pip install --no-cache-dir --upgrade --ignore-installed pip
    TMPDIR="$SCRATCHDIR" python -m pip install --no-cache-dir -e ".[all]" ipykernel
    python -m ipykernel install --user --name mcnb --display-name "Python 3.11 (mcnb)"
   ```
   For 08, replace `.[all]` with `.[all,jupyterai]`. Repeat step 2 for each new job. Keep the clone and `env` in a persistent work directory.
3. Reload the JupyterLab browser tab, open **`00_environment_check.ipynb`** and run all cells -- it verifies your environment. The notebooks open in the "Python 3.11 (mcnb)" kernel; if JupyterLab asks for a kernel, choose that one.
4. For 05, set `INSTALL_OLLAMA = True` in the notebook if Ollama is missing. On Linux x86-64 this installs it into the job's scratch directory, so repeat it in each new job.
5. For 06 or 07, check the launcher for the R or MATLAB kernel. The Python environment does not provide either runtime. If the kernel is missing, use the [custom image](#custom-ondemand-image).

#### Custom OnDemand image

A ready image with Python, R, the MATLAB kernel and Ollama is on MetaCentrum storage. In the Jupyter form, set **Jupyter Image** to **custom image** and enter this path in the field **Full path of custom singularity image with Jupyter notebook**:

```text
/storage/brno2/home/omar-ibrahim/mcnb.sif
```

In the job, follow step 1 above and skip the Python installation. Choose **Python 3** for 00–05 and 08, **R** for 06, or **MATLAB Kernel** for 07. The image includes Ollama. MATLAB requires access to the licensed host installation at `/software/matlab-25.3`. If MATLAB startup times out and its toolbox cache is missing, shut down the kernel and run `/software/matlab-25.3/bin/matlab -nosplash -nodesktop -batch "rehash toolboxcache"` in the job terminal before retrying.

To build your own copy instead, use Linux x86-64 with Docker and Apptainer. Run these commands from the repository root, copy `mcnb.sif` to your MetaCentrum storage and enter its absolute path in the form:

```bash
docker build -t mcnb:local .
apptainer build mcnb.sif docker-daemon://mcnb:local
```

### On the two e-INFRA CZ hubs

- [jupyter.e-infra.cz](https://jupyter.e-infra.cz/): [join the Notebooks group](https://signup.e-infra.cz/registrar/?vo=e-infra.cz&group=projects%3Aeinfra-notebooks) if needed, sign in through **CESiD** and choose **Default environment** for Python and R. The evaluated profile had no GPU or MATLAB kernel.
- [hub.cloud.e-infra.cz](https://hub.cloud.e-infra.cz/): choose **Python and R kernels** for 00–04 and 06, a GPU-enabled image with a GPU for accelerated 05, a licensed **MATLAB** image for 07, or **DataScience NB (AI)** for 08. Alternatively, select **Custom Image** and enter `ghcr.io/omaribrahim22/metacentrum-notebooks:main` for Python and R without the MetaCentrum MATLAB installation.

Clone the repository in a JupyterLab terminal as in step 1 above. For R or MATLAB, open 06 or 07 with the matching kernel. For the custom image, choose **Python 3** without installing packages. For Python on a standard profile, use Python 3.11+ and run these commands from the clone:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[all]" ipykernel
python -m ipykernel install --user --name mcnb --display-name "Python (mcnb)"
```

For 08, add `python -m pip install -e ".[jupyterai]"` in the same terminal. Reload JupyterLab, choose **Python (mcnb)** and run `00_environment_check.ipynb` first.

### Locally

```bash
git clone https://github.com/OmarIbrahim22/metacentrum-notebooks.git
cd metacentrum-notebooks
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[all]" ipykernel "jupyterlab>=4.5"
python -m ipykernel install --user --name mcnb --display-name "Python (mcnb)"
jupyter lab
```

Use Python 3.11 or newer. Start with `00_environment_check.ipynb`. For the following notebooks, complete the relevant setup in the activated environment before `jupyter lab`:

- **05:** Install [Ollama](https://ollama.com/download) and put it on `PATH` or set `OLLAMA_BIN` in `env`. On Linux x86-64 you can also set `INSTALL_OLLAMA = True` in the notebook. The PyTorch calculation is optional.
- **06:** Install R, then run `R -e 'install.packages("IRkernel", repos="https://cloud.r-project.org")'` and `R -e 'IRkernel::installspec(user = TRUE)'`. Choose **R** in JupyterLab.
- **07:** Install licensed MATLAB and, on Linux, Xvfb. With `matlab` on `PATH`, run `python -m pip install -e ".[matlab]"` and `install-matlab-kernelspec`. Choose **MATLAB Kernel**.
- **08:** Run `python -m pip install -e ".[jupyterai]"` and select **Python (mcnb)**.

### Locally with Docker

From the repository root on an x86-64 computer with Docker, build the image and start JupyterLab. This replaces the local Python setup above.

```bash
docker build --platform linux/amd64 -t mcnb:local .
docker run --rm -it -p 127.0.0.1:8888:8888 -v "$PWD":/home/jovyan/work mcnb:local
```

Open the `http://127.0.0.1:8888/lab?token=…` URL printed in your terminal. Open `work/notebooks/` and select **Python 3 (ipykernel)** or **R**. The image includes Jupyter AI and Ollama. It does not include licensed MATLAB. Edits under `work/` persist in your clone. Stop with `Ctrl+C` and confirm; repeat only `docker run` next time. See the [Docker guide](https://omaribrahim22.github.io/metacentrum-notebooks-site/setup-docker.html) for the prebuilt option.

### Publishing the image for Cloud JupyterHub

The [image workflow](.github/workflows/image.yml) publishes to GitHub Container Registry with the repository's `GITHUB_TOKEN`. It runs when image inputs change on `main`, on `v*` tags, or manually via **Actions → image → Run workflow → main**.

1. After the first successful build, the repository owner opens **GitHub profile → Packages → metacentrum-notebooks → Package settings** and sets the package visibility to **Public**. A public repository alone does not grant anonymous image pulls.
2. Check anonymous access with `docker manifest inspect ghcr.io/omaribrahim22/metacentrum-notebooks:main` on a machine signed out of GHCR.
3. In [Cloud JupyterHub](https://hub.cloud.e-infra.cz/), select **Custom Image** and paste `ghcr.io/omaribrahim22/metacentrum-notebooks:main`. For a particular revision, copy the `sha-…` tag from the workflow summary. Clone the matching notebooks in the server's persistent home.

### Python dependencies by notebook

| Extra | Installs | Needed by |
|-------|----------|-----------|
| `.[s3]` | `boto3` | 01 - S3 Object Storage |
| `.[invenio]` | `requests` | 02 - Invenio Repository |
| `.[openstack]` | `openstacksdk` | 03 - OpenStack API |
| `.[openwebui]` | `openai` | 04 - Open WebUI Chat API, 05 - local model chat |
| `.[all]` | all of the above | 01–04 and the chat client in 05 |
| `.[jupyterai]` | `jupyter-ai[magics]` | 08 - Jupyter AI commands in notebook cells |
| `.[matlab]` | `jupyter-matlab-proxy` | 07 - MathWorks kernel for a local, licensed installation of MATLAB |

Notebook 00 needs no extras beyond the base `pip install -e .`. Notebook 05 runs with the base install too; it uses `openai` (`.[openwebui]`), PyTorch (`pip install torch`) and Ollama when they are present and skips those steps otherwise.

---

## Credential Setup

Credentials are **never stored in the repository**. Options:

1. **Manual file (recommended)** -- Copy `env.example` to `env` in the repo root and fill in your values. Use `env` rather than `.env` on OnDemand, whose file browser blocks dotfiles; locally either name works. Both are gitignored.

2. **Home directory config** -- Create `~/.config/mcnb/env` manually. This file has the highest priority and is shared by every checkout of the repository.

3. **Interactive wizard (optional)** -- `00_environment_check.ipynb` contains a commented-out call to `setup_env()`. Uncomment it to be prompted for each value; it writes `~/.config/mcnb/env` (option 2).

The file `env.example` lists all variables with links to documentation for obtaining each credential.

---

## What Each Notebook Demonstrates

**00 -- Environment Check**: Detects runtime (local vs MetaCentrum vs e-INFRA), Python version, GPU availability, free space in home, `$SCRATCHDIR` and `/tmp`. Explains credential setup and contains the optional credential wizard.

**01 -- S3 Object Storage**: Full CRUD cycle using `boto3` -- list buckets, use your bucket or create a temporary one, upload a uniquely named test object, download and verify, generate a presigned URL, retrieve metadata, copy a real file with `upload_file` / `download_file`, read a CSV straight into memory, clean up (including the temporary bucket).

**02 -- Invenio Repository**: Invenio REST API for the National Repository Platform (default: Data Catch-all Repository) -- create a draft record, upload a file (three-step process), retrieve draft details, delete the draft. Nothing is published.

**03 -- OpenStack API**: Authenticate, list flavors, images, servers and networks, and check quota usage. The optional `RUN_VM_DEMO` step creates a small VM, waits for `ACTIVE` and deletes it using the ID returned by OpenStack.

**04 -- Open WebUI Chat API**: OpenAI-compatible API for e-INFRA AI chat -- list models and pick a chat-capable one, simple chat completion, multi-turn conversation, code generation, streaming responses.

**05 -- GPU + Local AI Model**: Check the session's GPU, compare a PyTorch matrix multiplication on CPU and GPU, start an Ollama server and run a small language model on the GPU, chat with it through the same OpenAI client as notebook 04. Optional: test whether containers start from the session, with a PBS job script for running Apptainer with `--nv` on a GPU node.

**08 -- Jupyter AI Assistant**: Use Jupyter AI 3 commands in notebook cells to ask questions about session data, generate code, request formulas, HTML or JSON, and refer to earlier cells (`In`, `Out`). Use `%ai fix` to explain an error. The examples use e-INFRA CZ, with an optional local Ollama model.

**06 -- R Kernel Demo**: Basic R usage in Jupyter -- vectors and data frames, base R graphics, correlation and linear regression, the built-in `iris` dataset, checking for installed packages.

**07 -- MATLAB Kernel Demo**: MATLAB in Jupyter -- arrays and matrices, plotting, solving a linear system, basic statistics, numerical integration, symbolic math (if the toolbox is available).

---

## Shared Helper Package (`mcnb`)

All Python notebooks import from `src/mcnb/` to keep credential handling and utilities consistent:

| Function | Purpose |
|----------|---------|
| `env.need("VAR")` | Return a required env var or raise a clear error |
| `env.optional("VAR")` | Return an env var or `None` if not set |
| `env.mask(value)` | Mask credentials for safe printing (`****abcd`) |
| `env.setup_env()` | Interactive credential configuration wizard |
| `util.detect_environment()` | Detect platform, Jupyter, MetaCentrum, e-INFRA |
| `util.check_gpu_available()` | Check GPU availability via nvidia-smi |
| `util.fmt_error(e, label)` | Format exceptions consistently |
| `util.check_deps(deps)` | Return the pip names of any missing dependencies |
| `util.require_deps(deps, extra)` | Raise `ImportError` with the install command if anything is missing (never installs) |

---

## Requirements

- Python 3.11+ (the Jupyter kernel must run Python 3.11 or newer; check with `python3 -V` in a terminal)
- Jupyter environment (JupyterLab, JupyterHub, or local)
- Service-specific credentials (see table above)
- For notebook 06: R kernel ([IRkernel](https://irkernel.github.io/))
- For notebook 07: MATLAB kernel

---

*Bachelor thesis project -- Faculty of Informatics, Masaryk University*

---

## License

The code in this repository is released under the MIT License; see [LICENSE](LICENSE).
