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
# # 01 - S3 Object Storage Integration
#
# ## Goal
#
# Demonstrate authentication and basic operations with CESNET S3 Object Storage using the boto3 SDK. This notebook shows how to list buckets, upload/download objects, generate presigned URLs, and handle common errors.
#
# **Runtime**: ~2-3 minutes
#
# **Documentation**: https://docs.du.cesnet.cz/en/docs/object-storage-s3/s3-service

# %% [markdown]
# ## What You Will Learn
#
# - How to authenticate with S3-compatible object storage
# - How to list buckets and objects
# - How to upload and download files
# - How to generate presigned URLs for temporary access
# - How to handle common S3 errors
# - How to properly clean up test objects

# %% [markdown]
# ## Prerequisites
#
# ### Access Requirements
#
# You need:
# - Access to CESNET S3 Object Storage
# - S3 access key and secret key
# - Optionally, a bucket of your own. Without one, the notebook creates a
#   temporary bucket and deletes it again in the Cleanup section.

# %% [markdown]
# ### Where to Get Credentials
#
# 1. Register for the S3 service (join a Virtual Organisation or register for the personal S3 service) — see [Getting Access to CESNET S3](https://docs.du.cesnet.cz/en/docs/object-storage-s3/s3-getting-access)
# 2. Wait about 30 minutes for the registration to propagate
# 3. Log in to https://gatekeeper.du.cesnet.cz
# 4. Press **+ New key**, name the key pair, and save the access key and secret key (the secret key is shown only once)
# 5. Note the S3 endpoint address shown above the list of keys

# %% [markdown]
# ### Required Environment Variables
#
# Add these to your `env` file:
#
# ```bash
# S3_ENDPOINT=https://s3.cl4.du.cesnet.cz   # use the endpoint shown in Gatekeeper
# S3_ACCESS_KEY=your_access_key_here
# S3_SECRET_KEY=your_secret_key_here
# # Optional: an existing bucket to use. Leave it out to let the notebook
# # create a temporary bucket (and delete it in Cleanup).
# # S3_BUCKET=your-bucket-name
# ```

# %% [markdown]
# ### Installation
#
# ```bash
# pip install -e ".[s3]"
# ```
#
# Run once from the repo root, from a terminal (not from inside a notebook cell). On MetaCentrum OnDemand with the standard image, plain `pip install` does not work: follow the README setup (How to Use, On MetaCentrum OnDemand) for each job and use the kernel "Python 3.11 (mcnb)".

# %% [markdown]
# ## Setup
#
# Run this cell once. It finds the helper code of this repository, checks that the needed packages are installed, and reads your S3 credentials from the `env` file. If something is missing, it tells you what to do.
#
# Without `S3_BUCKET`, the notebook works in a temporary bucket of its own, which the Cleanup section deletes again.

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

require_deps({"python-dotenv": "dotenv", "boto3": "boto3"}, extra="s3")
print("✓ Dependencies available")

from IPython import get_ipython as _get_ipython

_ip = _get_ipython()
if _ip is not None:
    _ip.run_line_magic("load_ext", "autoreload")
    _ip.run_line_magic("autoreload", "2")

import uuid
from datetime import datetime

import boto3
from botocore.exceptions import ClientError

from mcnb.env import need, optional, mask
from mcnb.util import print_section, fmt_error, safe_get
print("✓ mcnb imported")

# Your S3 credentials from the env file
S3_ENDPOINT = need("S3_ENDPOINT")
S3_ACCESS_KEY = need("S3_ACCESS_KEY")
S3_SECRET_KEY = need("S3_SECRET_KEY")
S3_BUCKET = optional("S3_BUCKET") or None

# Without S3_BUCKET the notebook works in a temporary bucket of its own.
# Bucket names are global per endpoint, so the name gets a random suffix.
TEMP_BUCKET = S3_BUCKET is None
if TEMP_BUCKET:
    S3_BUCKET = f"mcnb-test-{datetime.now():%Y%m%dt%H%M%S}-{uuid.uuid4().hex[:6]}"

print(f"✓ S3 credentials found ({mask(S3_ACCESS_KEY)}): {S3_ENDPOINT}")
print(f"✓ Bucket: {S3_BUCKET}" + (" (temporary, S3_BUCKET not set)" if TEMP_BUCKET else ""))

# %% [markdown]
# ## Connect to S3

# %%
print_section("Creating S3 Client")

s3_client = boto3.client(
    "s3",
    endpoint_url=S3_ENDPOINT,
    aws_access_key_id=S3_ACCESS_KEY,
    aws_secret_access_key=S3_SECRET_KEY,
)

print("✓ S3 client created successfully")

# %% [markdown]
# ## Minimal Working Demo
#
# **If a step fails**: the notebook stops at that cell. Jump to the
# **Cleanup** section and run its cell so the test object in `mcnb-demo/`
# (and the temporary bucket, if the notebook created one) is not left behind.
#
# ### 1. List Buckets (Validate Access)

# %%
print_section("Listing Buckets")

try:
    response = s3_client.list_buckets()
    buckets = response.get("Buckets", [])
    
    if buckets:
        print(f"✓ Found {len(buckets)} bucket(s):\n")
        for bucket in buckets:
            print(f"  - {bucket['Name']} (created: {bucket['CreationDate']})")
    else:
        print("No buckets found.")

except ClientError as e:
    error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
    error_msg = safe_get(e.response, "Error", "Message", default=str(e))
    print(f"✗ Error listing buckets: {error_code}")
    print(f"  Message: {error_msg}")
    print("\n  Common causes:")
    print("    - Invalid credentials")
    print("    - Wrong endpoint URL")
    print("    - Network/firewall issues")
    raise

# %% [markdown]
# ### 2. Prepare the Target Bucket
#
# Without `S3_BUCKET`, the notebook creates a temporary bucket here and deletes
# it again in the Cleanup section. A bucket you name in `S3_BUCKET` is only
# checked: the notebook never creates or deletes it.

# %%
print_section("Preparing the Target Bucket")

if TEMP_BUCKET:
    try:
        s3_client.create_bucket(Bucket=S3_BUCKET)
        print(f"✓ Temporary bucket created: {S3_BUCKET}")
        print("  It is deleted again in the Cleanup section.")
    except ClientError as e:
        error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
        error_msg = safe_get(e.response, "Error", "Message", default=str(e))
        print(f"✗ Could not create a temporary bucket: {error_code}")
        print(f"  Message: {error_msg}")
        print("\n  Your key may not be allowed to create buckets (AccessDenied,")
        print("  TooManyBuckets). Set S3_BUCKET in your env file to an existing bucket.")
        raise
else:
    try:
        s3_client.head_bucket(Bucket=S3_BUCKET)
        print(f"✓ Bucket '{S3_BUCKET}' exists and is accessible")
    except ClientError as e:
        error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
        if error_code in ("404", "NoSuchBucket"):
            print(f"✗ Bucket '{S3_BUCKET}' does not exist")
            print("\n  Create it once, for example:")
            print(f"    s3_client.create_bucket(Bucket=\"{S3_BUCKET}\")   # in a notebook cell")
            print(f"    s3cmd mb s3://{S3_BUCKET}                          # in a terminal")
            print("  or remove S3_BUCKET from your env file to use a temporary bucket.")
        elif error_code in ("403", "AccessDenied"):
            print(f"✗ No access to bucket '{S3_BUCKET}' (403)")
            print("  The bucket belongs to another account, or your key lacks permission.")
        else:
            print(f"✗ Could not check bucket '{S3_BUCKET}': {error_code}")
        raise

# %% [markdown]
# ### 3. Upload a Test Object

# %%
print_section("Uploading Test Object")

# Create test content. The key is unique per run, so this demo can never
# overwrite or delete an object that already exists in your bucket.
_now = datetime.now()
test_key = f"mcnb-demo/hello-{_now.strftime('%Y%m%dT%H%M%S')}.txt"
test_content = "Hello from MetaCentrum Jupyter notebook!\n" + \
               f"Uploaded at: {_now}\n"

print(f"Uploading to: s3://{S3_BUCKET}/{test_key}")
print(f"Content size: {len(test_content)} bytes")

try:
    s3_client.put_object(
        Bucket=S3_BUCKET,
        Key=test_key,
        Body=test_content.encode("utf-8"),
        ContentType="text/plain",
    )
    print(f"\n✓ Upload successful!")
    
except ClientError as e:
    error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
    error_msg = safe_get(e.response, "Error", "Message", default=str(e))
    print(f"\n✗ Upload failed: {error_code}")
    print(f"  Message: {error_msg}")
    print("\n  Common causes:")
    print("    - Bucket does not exist (NoSuchBucket)")
    print("    - No write permission (AccessDenied)")
    print("    - Quota exceeded")
    raise

# %% [markdown]
# ### 4. List Objects in Bucket

# %%
print_section("Listing Objects in Bucket")

try:
    response = s3_client.list_objects_v2(
        Bucket=S3_BUCKET,
        Prefix="mcnb-demo/",  # Only list objects in mcnb-demo/ prefix
        MaxKeys=10,
    )

    if "Contents" in response:
        objects = response["Contents"]
        print(f"Found {len(objects)} object(s) with prefix 'mcnb-demo/':\n")
        
        for obj in objects:
            size_kb = obj["Size"] / 1024
            print(f"  - {obj['Key']}")
            print(f"    Size: {size_kb:.2f} KB")
            print(f"    Last modified: {obj['LastModified']}")
            print()
    else:
        print("No objects found with prefix 'mcnb-demo/'")
        
except ClientError as e:
    error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
    error_msg = safe_get(e.response, "Error", "Message", default=str(e))
    print(f"✗ Error listing objects: {error_code}")
    print(f"  Message: {error_msg}")
    raise

# %% [markdown]
# ### 5. Download and Verify Object

# %%
print_section("Downloading Test Object")

try:
    response = s3_client.get_object(
        Bucket=S3_BUCKET,
        Key=test_key,
    )
    
    downloaded_content = response["Body"].read().decode("utf-8")
    
    print(f"✓ Download successful!")
    print(f"\nContent type: {response['ContentType']}")
    print(f"Content length: {response['ContentLength']} bytes")
    print(f"\nDownloaded content:\n")
    print("-" * 60)
    print(downloaded_content)
    print("-" * 60)
    
    # Verify content matches
    if downloaded_content == test_content:
        print("\n✓ Content verification: PASSED")
    else:
        print("\n✗ Content verification: FAILED")
        
except ClientError as e:
    error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
    error_msg = safe_get(e.response, "Error", "Message", default=str(e))
    print(f"✗ Download failed: {error_code}")
    print(f"  Message: {error_msg}")
    if error_code == "NoSuchKey":
        print("  The object does not exist. Was the upload step skipped or did it fail?")
    raise

# %% [markdown]
# ### 6. Generate Presigned URL (Optional)

# %%
print_section("Generating Presigned URL")

try:
    # Generate URL valid for 1 hour
    presigned_url = s3_client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": S3_BUCKET,
            "Key": test_key,
        },
        ExpiresIn=3600,  # 1 hour
    )
    
    print("✓ Presigned URL generated successfully")
    print(f"\nURL (valid for 1 hour):\n")
    print(presigned_url)
    print("\nYou can access this URL in a browser without credentials.")
    
except ClientError as e:
    error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
    error_msg = safe_get(e.response, "Error", "Message", default=str(e))
    print(f"✗ Failed to generate presigned URL: {error_code}")
    print(f"  Message: {error_msg}")
except Exception as e:
    print(fmt_error(e, label="presigned URL"))

# %% [markdown]
# ### 7. Get Object Metadata

# %%
print_section("Getting Object Metadata")

try:
    response = s3_client.head_object(
        Bucket=S3_BUCKET,
        Key=test_key,
    )
    
    print(f"✓ Object metadata retrieved:\n")
    print(f"  Content Type: {response.get('ContentType', 'N/A')}")
    print(f"  Content Length: {response.get('ContentLength', 0)} bytes")
    print(f"  Last Modified: {response.get('LastModified', 'N/A')}")
    print(f"  ETag: {response.get('ETag', 'N/A')}")
    
    if "Metadata" in response and response["Metadata"]:
        print(f"\n  Custom Metadata:")
        for key, value in response["Metadata"].items():
            print(f"    {key}: {value}")
    
except ClientError as e:
    error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
    error_msg = safe_get(e.response, "Error", "Message", default=str(e))
    print(f"✗ Failed to get metadata: {error_code}")
    print(f"  Message: {error_msg}")

# %% [markdown]
# ### 8. Files on Disk and CSV Data in Memory
#
# `upload_file` and `download_file` copy whole files between your disk and the
# bucket; for large files boto3 splits the transfer into parts on its own. A CSV
# can also be read straight into memory, without saving it to disk first. The
# standard `csv` module is used here; with pandas installed,
# `pd.read_csv(io.BytesIO(body))` gives a DataFrame from the same bytes.

# %%
import csv
import io
import tempfile
from pathlib import Path

print_section("Files and CSV Data")

_stamp = datetime.now().strftime('%Y%m%dT%H%M%S')
file_key = f"mcnb-demo/file-{_stamp}.txt"
csv_key = f"mcnb-demo/data-{_stamp}.csv"

try:
    # A real file: upload it, download it under another name, compare
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "upload.txt", Path(tmp) / "download.txt"
        src.write_text("Hello from a file on disk!\n")
        s3_client.upload_file(str(src), S3_BUCKET, file_key)
        s3_client.download_file(S3_BUCKET, file_key, str(dst))
        same = dst.read_text() == src.read_text()
        print(f"{'✓' if same else '✗'} upload_file / download_file: s3://{S3_BUCKET}/{file_key}"
              f" ({'content matches' if same else 'content differs'})")

    # A CSV read straight into memory
    s3_client.put_object(Bucket=S3_BUCKET, Key=csv_key,
                         Body=b"day,temp_c\n1,21.5\n2,23.0\n3,19.8\n")
    body = s3_client.get_object(Bucket=S3_BUCKET, Key=csv_key)["Body"].read()
    rows = list(csv.DictReader(io.StringIO(body.decode("utf-8"))))
    print(f"✓ CSV read into memory: {len(rows)} rows, first row {rows[0]}")
except ClientError as e:
    error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
    print(f"✗ File / CSV demo failed: {error_code}")

# %% [markdown]
# ## Cleanup
#
# Delete the test objects we created (steps 3 and 8), and the temporary bucket if
# the notebook created one in step 2. A bucket named in `S3_BUCKET` is never deleted.

# %%
print_section("Cleanup")

# test_key does not exist yet if the notebook stopped before the upload step.
if "test_key" in globals():
    try:
        s3_client.delete_object(
            Bucket=S3_BUCKET,
            Key=test_key,
        )
        print(f"✓ Test object deleted: {test_key}")

        # Verify deletion
        try:
            s3_client.head_object(Bucket=S3_BUCKET, Key=test_key)
            print("⚠️  Object still exists (eventual consistency?)")
        except ClientError as e:
            if safe_get(e.response, "Error", "Code") in ("404", "NoSuchKey"):
                print("✓ Deletion verified")
            else:
                error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
                print(f"⚠️  Verification check returned unexpected error: {error_code}")
                raise

    except ClientError as e:
        error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
        error_msg = safe_get(e.response, "Error", "Message", default=str(e))
        print(f"✗ Cleanup failed: {error_code}")
        print(f"  Message: {error_msg}")
        print("  You may need to delete the object manually")
else:
    print("No test object was uploaded")

# The objects from step 8 (absent if that step did not run)
for _key in (globals().get("file_key"), globals().get("csv_key")):
    if _key:
        try:
            s3_client.delete_object(Bucket=S3_BUCKET, Key=_key)
            print(f"✓ Deleted: {_key}")
        except ClientError as e:
            print(f"✗ Could not delete {_key}: {safe_get(e.response, 'Error', 'Code', default='UNKNOWN')}")

if TEMP_BUCKET:
    try:
        s3_client.delete_bucket(Bucket=S3_BUCKET)
        print(f"✓ Temporary bucket deleted: {S3_BUCKET}")
    except ClientError as e:
        error_code = safe_get(e.response, "Error", "Code", default="UNKNOWN")
        if error_code == "NoSuchBucket":
            print("No temporary bucket to delete (it was never created)")
        else:
            print(f"✗ Could not delete temporary bucket {S3_BUCKET}: {error_code}")
            print("  Delete it manually once it is empty (e.g. s3cmd rb s3://<name>)")

# %% [markdown]
# ## Troubleshooting
#
# ### Common Errors
#
# **SignatureDoesNotMatch / InvalidAccessKeyId**
# - Wrong access key or secret key
# - Check your credentials in the `env` file
# - Verify endpoint URL is correct
#
# **NoSuchBucket**
# - Bucket doesn't exist
# - Typo in bucket name
# - Bucket belongs to a different account or Virtual Organisation
#
# **AccessDenied / 403**
# - Credentials don't have permission for this operation
# - Bucket policy may restrict access
# - Check that the key was generated for the Virtual Organisation that owns the bucket
#
# **EndpointConnectionError**
# - Wrong endpoint URL
# - Network connectivity issues
# - Firewall blocking connection
#
# **SlowDown / RequestLimitExceeded**
# - Too many requests too quickly
# - Add delays between operations
# - Implement exponential backoff

# %% [markdown]
# ### Debugging Tips
#
# ```python
# # Enable debug logging
# import logging
# logging.basicConfig(level=logging.DEBUG)
#
# # Check boto3 version
# import boto3
# print(f"boto3 version: {boto3.__version__}")
# ```

# %% [markdown]
# ## Next Steps
#
# Now that you understand S3 object storage basics, you can:
#
# ### Advanced Operations
#
# - **Multipart uploads** for large files
# - **Batch operations** for multiple objects
# - **Lifecycle policies** for automatic cleanup
# - **Versioning** to track object changes
# - **Server-side encryption** for sensitive data

# %% [markdown]
# ### Integration Ideas
#
# - Store model checkpoints during training
# - Archive processed datasets
# - Share results with presigned URLs
# - Build a simple data pipeline

# %% [markdown]
# ### Related Notebooks
#
# - **02_invenio_repository.ipynb** - Repository integration
# - **05_gpu_container_ai_model.ipynb** - Use S3 for model storage

# %% [markdown]
# ### Documentation
#
# - [CESNET S3 Service Docs](https://docs.du.cesnet.cz/en/docs/object-storage-s3/s3-service)
# - [boto3 Documentation](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html)
# - [AWS S3 API Reference](https://docs.aws.amazon.com/AmazonS3/latest/API/Welcome.html)
