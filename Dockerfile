# One fixed environment for the notebooks: e-INFRA CZ JupyterHub (Custom Image),
# MetaCentrum OnDemand (custom Singularity image), PBS jobs and local Docker/Apptainer.
#
# The image holds the libraries, not the mcnb package itself: each notebook loads
# mcnb from the src/ folder of the repository it sits in, together with that
# repository's env file. Mount or clone the repository you want to test.

# Python 3.13, JupyterLab, R with IRkernel and tidyverse (Jupyter Docker Stacks)
FROM quay.io/jupyter/r-notebook:2026-11-30

# Ollama for notebook 05 (program only; models download when you use them)
USER root
ARG OLLAMA_VERSION=0.40.20
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl zstd \
 && rm -rf /var/lib/apt/lists/* \
 && curl -fsSL "https://github.com/ollama/ollama/releases/download/v${OLLAMA_VERSION}/ollama-linux-amd64.tar.zst" \
    | tar --zstd -x -C /usr/local

# System libraries that MATLAB needs (notebook 07), from MathWorks' list for this
# Ubuntu version, pinned to one commit; MathWorks publishes an Ubuntu 26.04 list only
# for R2026b, so that one is used. Xvfb is a virtual screen for MATLAB's figures.
# GTK 2 (libgtk2.0-0t64) is not on that list, but MetaCentrum's MATLAB (R2025b) needs
# it: without it, MATLABWindow cannot start, MATLAB never finishes starting the
# connector that the kernel talks to, and the kernel gives up after 10 minutes.
# MATLAB itself is not in the image (see the end of this file).
ARG MATLAB_DEPS_URL=https://raw.githubusercontent.com/mathworks-ref-arch/container-images/dcffd650353bdc68e602bc676640644dc1d0eea1/matlab-deps/r2026b/ubuntu26.04/base-dependencies-amd64.txt
RUN curl -fsSL "${MATLAB_DEPS_URL}" | grep -v '^\s*#' > /tmp/matlab-deps.txt \
 && apt-get update \
 && xargs -a /tmp/matlab-deps.txt apt-get install -y --no-install-recommends \
        xvfb libgtk2.0-0t64 \
 && rm -rf /var/lib/apt/lists/* /tmp/matlab-deps.txt
USER ${NB_UID}

# Same JupyterHub line as hub.cloud.e-infra.cz (5.5.5; conda-forge has up to 5.5.2)
RUN mamba install --yes 'jupyterhub-singleuser=5.5.2' \
 && mamba clean --all -f -y \
 && fix-permissions "${CONDA_DIR}"

# The repository's libraries, at the versions in requirements-lock.txt
COPY --chown=${NB_UID}:${NB_GID} pyproject.toml requirements-lock.txt /opt/mcnb/
COPY --chown=${NB_UID}:${NB_GID} src /opt/mcnb/src
RUN pip install --no-cache-dir -c /opt/mcnb/requirements-lock.txt \
        "/opt/mcnb[all,jupyterai,matlab]" "jupyterlab>=4.5" \
 && pip uninstall -y mcnb \
 && rm -rf /opt/mcnb/build /opt/mcnb/src/*.egg-info \
 && fix-permissions "${CONDA_DIR}"

# MATLAB for notebook 07 is not in the image: the kernel (jupyter-matlab-proxy) runs
# the `matlab` it finds on PATH. On MetaCentrum (OnDemand, PBS jobs) that is the
# shared install under /software, which is bound into the container and already
# licensed; elsewhere the folder does not exist and this line changes nothing.
ARG MATLAB_ROOT=/software/matlab-25.3
ENV PATH="${PATH}:${MATLAB_ROOT}/bin" \
    MWI_USE_EXISTING_LICENSE=True

# A copy of the repository (notebooks, env.example); your home stays yours
COPY --chown=${NB_UID}:${NB_GID} . /opt/mcnb
