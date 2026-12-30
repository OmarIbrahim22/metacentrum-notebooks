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
# # 03 - OpenStack API Integration
#
# ## Goal
#
# Demonstrate authentication and basic operations with OpenStack API using application credentials. This notebook shows how to connect to OpenStack, list compute resources (flavors, images), check how much of the project quota is in use, and understand the platform capabilities. An optional last step creates a small VM and deletes it again.
#
# **Runtime**: ~2-3 minutes
#
# **Documentation**: https://docs.platforms.cloud.e-infra.cz/en/docs/iaas-cloud/technical-reference/brno-g2-site

# %% [markdown]
# ## What You Will Learn
#
# - How to authenticate with OpenStack using application credentials
# - How to list available compute flavors (VM sizes)
# - How to list available images (OS templates)
# - How to check compute quotas and current usage
# - (Optional) The life of a VM: create, wait for `ACTIVE`, delete
# - How to handle common OpenStack API errors
# - Best practices for safe API exploration

# %% [markdown]
# ## Prerequisites
#
# ### Access Requirements
#
# You need:
# - Access to e-INFRA CZ OpenStack platform
# - OpenStack application credentials
# - Project membership

# %% [markdown]
# ### Where to Get Credentials
#
# 1. Visit the dashboard of your cloud site, e.g. https://brno.openstack.cloud.e-infra.cz/ (Brno G2)
# 2. Log in with your e-INFRA CZ credentials
# 3. Navigate to Identity → Application Credentials
# 4. Create a new application credential
# 5. Download the credentials (you can't view the secret again!)
# 6. Note the auth URL and region name from the downloaded `openrc`/`clouds.yaml` file (Brno G2: `Brno1`)

# %% [markdown]
# ### Required Environment Variables
#
# Add these to your `env` file:
#
# ```bash
# OS_AUTH_URL=https://identity.brno.openstack.cloud.e-infra.cz/v3
# OS_APPLICATION_CREDENTIAL_ID=your_credential_id
# OS_APPLICATION_CREDENTIAL_SECRET=your_credential_secret
# OS_REGION_NAME=Brno1
# ```

# %% [markdown]
# ### Installation
#
# ```bash
# pip install -e ".[openstack]"
# ```
#
# Run once from the repo root, from a terminal (not from inside a notebook cell). On MetaCentrum OnDemand with the standard image, plain `pip install` does not work: follow the README setup (How to Use, On MetaCentrum OnDemand) for each job and use the kernel "Python 3.11 (mcnb)".

# %% [markdown]
# ## Setup
#
# Run this cell once. It finds the helper code of this repository, checks that the needed packages are installed, and reads your OpenStack application credential from the `env` file. If something is missing, it tells you what to do.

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

require_deps({"python-dotenv": "dotenv", "openstacksdk": "openstack"}, extra="openstack")
print("✓ Dependencies available")

from IPython import get_ipython as _get_ipython

_ip = _get_ipython()
if _ip is not None:
    _ip.run_line_magic("load_ext", "autoreload")
    _ip.run_line_magic("autoreload", "2")

import openstack
from openstack.exceptions import OpenStackCloudException

from mcnb.env import need, optional, mask
from mcnb.util import print_section, fmt_error
print("✓ mcnb imported")

# Your OpenStack application credential from the env file
OS_AUTH_URL = need("OS_AUTH_URL")
OS_APPLICATION_CREDENTIAL_ID = need("OS_APPLICATION_CREDENTIAL_ID")
OS_APPLICATION_CREDENTIAL_SECRET = need("OS_APPLICATION_CREDENTIAL_SECRET")
OS_REGION_NAME = optional("OS_REGION_NAME", "Brno1")

print(f"✓ OpenStack credential found ({mask(OS_APPLICATION_CREDENTIAL_ID)}): {OS_AUTH_URL}, region: {OS_REGION_NAME}")

# %% [markdown]
# ## Connect to OpenStack

# %%
print_section("Creating OpenStack Connection")

try:
    conn = openstack.connect(
        auth_url=OS_AUTH_URL,
        application_credential_id=OS_APPLICATION_CREDENTIAL_ID,
        application_credential_secret=OS_APPLICATION_CREDENTIAL_SECRET,
        region_name=OS_REGION_NAME,
        auth_type="v3applicationcredential",
    )
    
    print("✓ OpenStack connection created successfully")
    
except OpenStackCloudException as e:
    print(fmt_error(e, label="create OpenStack connection"))
    print("\nCommon causes:")
    print("  - Invalid application credentials")
    print("  - Wrong auth URL")
    raise
except Exception as e:
    print(fmt_error(e, label="create OpenStack connection"))
    print("\nCommon causes:")
    print("  - Invalid credentials")
    print("  - Wrong auth URL")
    print("  - Network connectivity issues")
    raise

# %% [markdown]
# ## Minimal Working Demo
#
# ### 1. Verify Authentication

# %%
print_section("Verifying Authentication")

try:
    # Get current project info
    current_project = conn.current_project
    
    if current_project:
        print("✓ Authentication successful!")
        print(f"\nCurrent Project:")
        print(f"  Name: {current_project.get('name') or 'N/A'}")
        print(f"  ID: {current_project.get('id') or 'N/A'}")
        print(f"  Domain: {current_project.get('domain_id') or 'N/A'}")
    else:
        print("⚠️  Authentication succeeded but no project info available")
        
except OpenStackCloudException as e:
    print(fmt_error(e, label="authentication verification"))
    print("  Check your application credential ID/secret and auth URL.")
    raise
except Exception as e:
    print(fmt_error(e, label="authentication verification"))
    raise

# %% [markdown]
# ### 2. List Available Flavors (VM Sizes)

# %%
print_section("Listing Compute Flavors")

try:
    flavors = list(conn.compute.flavors())
    
    if flavors:
        print(f"✓ Found {len(flavors)} flavor(s)")
        print("\nSample flavors (first 10):\n")
        
        # Sort by RAM for better display
        sorted_flavors = sorted(flavors, key=lambda f: f.ram)[:10]
        
        print(f"{'Name':<30} {'VCPUs':>6} {'RAM (MB)':>10} {'Disk (GB)':>10}")
        print("-" * 60)
        
        for flavor in sorted_flavors:
            print(f"{flavor.name:<30} {flavor.vcpus:>6} {flavor.ram:>10} {flavor.disk:>10}")
    else:
        print("⚠️  No flavors found (may be a permission issue)")
        
except OpenStackCloudException as e:
    print(fmt_error(e, label="list flavors"))
    print("\nCommon causes:")
    print("  - No compute service access")
    print("  - Wrong region name")
    print("  - Insufficient permissions")
except Exception as e:
    print(fmt_error(e, label="list flavors — unexpected error"))

# %% [markdown]
# ### 3. List Available Images (OS Templates)

# %%
print_section("Listing Available Images")

try:
    # Images are served by the Image service (Glance)
    images = list(conn.image.images())
    
    if images:
        print(f"✓ Found {len(images)} image(s)")
        print("\nSample images (first 10):\n")
        
        for i, image in enumerate(images[:10], 1):
            name = image.name or "Unnamed"
            status = image.status or "Unknown"
            print(f"  {i:2}. {name:<50} [{status}]")
            
        # for full list comment

        if len(images) > 10:
            print(f"\n  ... and {len(images) - 10} more")

        # until here
    else:
        print("⚠️  No images found")
        
except OpenStackCloudException as e:
    print(fmt_error(e, label="list images"))
except Exception as e:
    print(fmt_error(e, label="list images — unexpected error"))

# %% [markdown]
# ### 4. Check Compute Quotas
#
# The quota is the limit of your project. `usage=True` also returns how much of it is in use now, so you can see what is still free.

# %%
print_section("Checking Compute Quotas")

QUOTA_OK = False
try:
    # Get current project ID
    project_id = conn.current_project_id
    
    # Get compute quotas, with current usage
    quotas = conn.compute.get_quota_set(project_id, usage=True)
    
    if quotas:
        QUOTA_OK = True
        print("✓ Quota information retrieved\n")

        important_quotas = [
            ("Instances", "instances"),
            ("VCPUs", "cores"),
            ("RAM (MB)", "ram"),
        ]
        
        print(f"{'Resource':<20} {'In use':>10} {'Limit':>10} {'Free':>10}")
        print("-" * 54)
        
        for label, key in important_quotas:
            limit = getattr(quotas, key)
            used = quotas.usage.get(key, 0)
            if limit == -1:  # -1 means no limit
                print(f"{label:<20} {used:>10} {'Unlimited':>10} {'Unlimited':>10}")
            else:
                print(f"{label:<20} {used:>10} {limit:>10} {limit - used:>10}")
    else:
        print("⚠️  No quota information available")
        
except OpenStackCloudException as e:
    QUOTA_OK = False
    print(fmt_error(e, label="quota check"))
    print("  This may be normal — quota API requires additional permissions.")
except Exception as e:
    QUOTA_OK = False
    print(fmt_error(e, label="quota check — unexpected error"))

# %% [markdown]
# ### 5. List Current Servers (if any)

# %%
print_section("Listing Current Servers")

try:
    servers = list(conn.compute.servers())
    
    if servers:
        print(f"✓ Found {len(servers)} server(s)\n")
        
        print(f"{'Name':<30} {'Status':<12} {'Flavor':<20}")
        print("-" * 65)
        
        for server in servers:
            name = server.name or "Unnamed"
            status = server.status or "Unknown"
            flavor_id = server.flavor.get('id', 'N/A') if server.flavor else 'N/A'
            
            print(f"{name:<30} {status:<12} {flavor_id:<20}")
    else:
        print("✓ No servers currently running in this project")
        print("  (This is normal for a fresh project)")
        
except OpenStackCloudException as e:
    print(fmt_error(e, label="list servers"))
except Exception as e:
    print(fmt_error(e, label="list servers — unexpected error"))

# %% [markdown]
# ### 6. Network Information

# %%
print_section("Network Information")

try:
    networks = list(conn.network.networks())
    
    if networks:
        print(f"✓ Found {len(networks)} network(s)\n")
        
        for net in networks:
            name = net.name or "Unnamed"
            is_external = "External" if net.is_router_external else "Internal"
            status = net.status or "Unknown"
            
            print(f"  - {name}")
            print(f"    Type: {is_external}, Status: {status}")
            print(f"    ID: {net.id}")
            print()
    else:
        print("⚠️  No networks found")
        
except OpenStackCloudException as e:
    print(fmt_error(e, label="network info"))
    print("  Network service may not be accessible with these credentials.")
except Exception as e:
    print(fmt_error(e, label="network info — unexpected error"))

# %% [markdown]
# ### 7. Optional: VM Lifecycle (off by default)
#
# Everything above only reads. This step shows the full life of a virtual machine: create a small VM, wait until it is `ACTIVE`, delete it again. It uses your project's quota while it runs (about 1-2 minutes), so it is off by default.
#
# To run it, set `RUN_VM_DEMO = True`. The image, flavor and network names are those of Brno G2 (see steps 2, 3 and 6). The VM gets no public IP or SSH key.
#
# Several VMs can have the same name. Save the ID returned by OpenStack before waiting for `ACTIVE` so that `finally` can remove this VM even if the wait is interrupted.

# %%
print_section("Optional: VM Lifecycle")

RUN_VM_DEMO = False  # set to True to create a small VM and delete it again

VM_NAME = "mcnb-demo-vm"
VM_IMAGE = "ubuntu-noble-x86_64"
VM_FLAVOR = "e1.1core-2ram"  # smallest flavor: 1 VCPU, 2 GB RAM
VM_NETWORK = "internal-ipv4-general-private"


def delete_demo_vm(vm_id):
    print(f"Deleting VM {vm_id} ...")
    if conn.delete_server(vm_id, wait=True):
        print("✓ VM deleted")
    else:
        print(f"VM {vm_id} not found")


if not RUN_VM_DEMO:
    print("Skipped: RUN_VM_DEMO = False (the notebook stays read-only)")
elif globals().get("demo_vm_id"):
    print(f"Run Cleanup for VM {demo_vm_id} before starting another demo.")
else:
    demo_vm_id = None
    try:
        print(f"Creating VM '{VM_NAME}' ({VM_FLAVOR}, {VM_IMAGE}) ...")
        server = conn.create_server(
            VM_NAME,
            image=VM_IMAGE,
            flavor=VM_FLAVOR,
            network=VM_NETWORK,
            auto_ip=False,  # no public (floating) IP
            wait=False,
        )
        demo_vm_id = server.id
        print(f"Waiting for VM {demo_vm_id} to become ACTIVE ...")
        server = conn.wait_for_server(server, auto_ip=False, timeout=600)
        print(f"✓ VM is {server.status} (ID: {demo_vm_id})")
    except OpenStackCloudException as e:
        print(fmt_error(e, label="create or start VM"))
    finally:
        if demo_vm_id:
            delete_demo_vm(demo_vm_id)
            demo_vm_id = None
        else:
            print("No VM ID received. Check the OpenStack dashboard before retrying.")

# %% [markdown]
# ## Cleanup
#
# The default run is read-only. If deletion was interrupted, run this cell to retry using the saved VM ID.
#
# If the kernel stopped or the creation request timed out before returning an ID, check **Project → Compute → Instances** in the OpenStack dashboard. Verify which VM you created before deleting anything.

# %%
print_section("Cleanup")

if not globals().get("RUN_VM_DEMO"):
    print("Read-only mode: no deletion requested.")
elif globals().get("demo_vm_id"):
    delete_demo_vm(demo_vm_id)
    demo_vm_id = None
else:
    print("No pending VM ID to clean up.")

# %% [markdown]
# ## Troubleshooting
#
# ### Common Errors
#
# **401 Unauthorized**
# - Invalid application credentials
# - Credentials expired
# - Wrong auth URL
# - Check your credential ID and secret
#
# **403 Forbidden**
# - Application credential doesn't have required permissions
# - Project access revoked
# - Recreate credentials with appropriate roles
#
# **404 Not Found - Endpoint not found**
# - Wrong region name
# - Service not available in this region
# - Check `OS_REGION_NAME` value
#
# **Connection timeout / Network errors**
# - Cannot reach OpenStack endpoints
# - Firewall blocking access
# - VPN required?
#
# **Empty lists (no flavors/images)**
# - May be normal in some projects
# - Check if you're in the right region
# - Verify project membership

# %% [markdown]
# ### Region Issues
#
# e-INFRA CZ runs several OpenStack sites, each with its own auth URL and region name:
#
# | Site | `OS_AUTH_URL` | `OS_REGION_NAME` |
# |------|---------------|------------------|
# | Brno G2 | `https://identity.brno.openstack.cloud.e-infra.cz/v3` | `Brno1` |
# | Ostrava G2 | `https://identity.ostrava.openstack.cloud.e-infra.cz/v3` | see your `openrc` file |
#
# Application credentials are valid only on the site where they were created.
# The auth URL and region are both in the `openrc`/`clouds.yaml` file you download with the credential.

# %% [markdown]
# ### Debugging Tips
#
# ```python
# # Enable debug logging
# import logging
# openstack.enable_logging(debug=True)
#
# # Check SDK version
# import openstack.version
# print(f"OpenStack SDK version: {openstack.version.__version__}")
#
# # List all available services
# for service in conn.service_catalog:
#     print(f"{service.type}: {service.name}")
# ```

# %% [markdown]
# ## Next Steps
#
# Now that you understand OpenStack API basics, you can:
#
# ### Advanced Operations
#
# - **Create instances** - Launch VMs programmatically
# - **Manage volumes** - Create and attach block storage
# - **Network management** - Set up networks, subnets, routers
# - **Security groups** - Configure firewall rules
# - **Floating IPs** - Assign public IPs to instances
# - **Snapshots** - Backup instances and volumes

# %% [markdown]
# ### Integration Ideas
#
# - Auto-scale compute based on workload
# - Create temporary VMs for batch processing
# - Provision GPU instances for ML training
# - Build infrastructure-as-code workflows
# - Integrate with container orchestration

# %% [markdown]
# ### Safety Tips
#
# When creating resources:
# - Always use try/finally for cleanup
# - Set resource tags for tracking
# - Monitor quota usage
# - Delete resources when done
# - Use smallest flavors for testing

# %% [markdown]
# ### Related Notebooks
#
# - **05_gpu_container_ai_model.ipynb** - Launch GPU instances for AI
# - **01_s3_object_storage.ipynb** - Combine with object storage

# %% [markdown]
# ### Documentation
#
# - [e-INFRA CZ Cloud Docs](https://docs.platforms.cloud.e-infra.cz/)
# - [OpenStack SDK Documentation](https://docs.openstack.org/openstacksdk/)
# - [OpenStack API Reference](https://docs.openstack.org/api-ref/)
# - [Brno G2 Site Guide](https://docs.platforms.cloud.e-infra.cz/en/docs/iaas-cloud/technical-reference/brno-g2-site)
